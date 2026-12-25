import asyncio
import json
import logging
import sys
from contextlib import AsyncExitStack

from croniter import croniter
from langgraph.graph import START, StateGraph
from AI_Nodes.nodes import (
    is_tool_required,
    llm_with_tools,
    llm_is_task_complete,
    route_after_completion_check,
    seed_standing_todos,
)
from AI_State.state import State
from langgraph.prebuilt.tool_node import (
    ToolNode
)
from AI_Tools.tools import MyTools
from langchain_core.messages.utils import count_tokens_approximately
from langchain_core.messages import ToolMessage
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.postgres import PostgresSaver
import os
from dotenv import load_dotenv
import asyncpg
from langgraph.types import Command, RetryPolicy
from datetime import datetime, timezone

load_dotenv()

logger = logging.getLogger(__name__)


def _tool_error_message(error: Exception) -> str:
    """Turn a tool failure into a ToolMessage the model can recover from.

    Without this, ``ToolNode`` re-raises and a single transient MCP timeout
    (e.g. ``httpcore.ReadTimeout`` from a streamable-HTTP server) aborts the
    whole agent run instead of letting the model try another approach.
    """
    detail = str(error).strip() or type(error).__name__
    return (
        f"Tool call failed: {detail}\n"
        "This may be a temporary network or service problem. "
        "Retry the call, or continue with a different approach."
    )
    
# Hard cap on one tool result. `count_tokens_approximately` charges a flat
# ~85 tokens per image, so a screenshot does not trip this; runaway *text* does.
MAX_TOOL_OUTPUT_TOKENS = 250000

# Name of the MCP tool whose JSON result carries a base64 screenshot.
SCREENSHOT_TOOL = "screenshot"

# Replaces a tool result that carries no usable output. An empty result is a
# dead end for the model: it cannot tell whether the call failed, returned
# nothing, or was truncated, so it is nudged to verify and retry instead.
EMPTY_TOOL_OUTPUT_TEMPLATE = (
    "Error: the '{name}' tool returned no output. This usually means the call "
    "failed or produced nothing. Check the arguments and try again, or use a "
    "different approach."
)


def _screenshot_payload(block):
    """Parse the screenshot payload held in a text content block.

    The MCP tool returns its result as one text block whose ``text`` is a JSON
    string, so that is the only shape inspected here.

    Args:
        block: One item from a `ToolMessage.content` list.

    Returns:
        dict | None: The payload holding a non-empty `screenshot` string.
    """
    text = block.get("text") if isinstance(block, dict) else None
    if not isinstance(text, str):
        return None

    try:
        payload = json.loads(text)
    except (TypeError, ValueError):
        return None
    if isinstance(payload, str):  # JSON-encoded twice
        try:
            payload = json.loads(payload)
        except (TypeError, ValueError):
            return None

    if (
        isinstance(payload, dict)
        and isinstance(payload.get("screenshot"), str)
        and payload["screenshot"]
    ):
        return payload
    return None


def _attach_screenshot(message: ToolMessage) -> None:
    """Move an embedded screenshot payload into an image block.

    The tool returns content blocks, one of which holds JSON such as::

        {"success": true, "screenshot": "<base64>", "artifact_id": "...",
         "url": "/artifacts/...", "mime": "image/png", "size": 60724}

    As text that base64 is unusable by the model and expensive to tokenise, so
    it is swapped for an `image_url` block. The rest of the payload (success
    flag, artifact URL, mime) stays in the text part.

    Args:
        message: The screenshot tool's `ToolMessage`, rewritten in place.
    """
    if not isinstance(message.content, list):
        return

    parts = []
    attached = False
    for block in message.content:
        payload = _screenshot_payload(block)
        if payload is None:
            parts.append(block)
            continue

        data = payload["screenshot"]
        mime_type = payload.get("mime") or "image/png"
        payload = {
            **payload,
            "screenshot": "<image data omitted; attached as an image block>",
        }
        parts.append({"type": "text", "text": json.dumps(payload, ensure_ascii=False)})
        parts.append(
            {"type": "image_url", "image_url": f"data:{mime_type};base64,{data}"}
        )
        attached = True

    if attached:
        message.content = parts


def _is_empty_content(content) -> bool:
    """Return True when a tool result has nothing the model can read.

    Handles ``None``, a blank string, an empty dict/list, and a list of blocks
    that are all blank. Image blocks count as real content.
    """
    print(content)
    if content is None:
        return True
    if isinstance(content, str):
        return not content.strip()
    if "text" in content:
        return _is_empty_content(content["text"])
    if isinstance(content, (list, tuple)):
        return not content or all(_is_empty_content(item) for item in content)
    return False


def _guard_tool_output(result):
    """Attach screenshot images, replace empty output, cap runaway text.

    Args:
        result: A tool result: `ToolMessage`, a list of them, or a `Command`.

    Returns:
        The same object. `Command` results pass through untouched because they
        carry their own state updates.
    """
    if isinstance(result, ToolMessage):
        if _is_empty_content(result.content):
            result.content = EMPTY_TOOL_OUTPUT_TEMPLATE.format(
                name=result.name or "unknown"
            )
            # Mark it as an error so providers that support tool-message status
            # surface the retry hint to the model instead of an empty success.
            result.status = "error"
            return result
        elif result.name == SCREENSHOT_TOOL:
            _attach_screenshot(result)
            
        token_count = count_tokens_approximately([result])
        if token_count > MAX_TOOL_OUTPUT_TOKENS:
            result.content = (
                f"Error: Output exceeded {MAX_TOOL_OUTPUT_TOKENS} tokens "
                f"({token_count} tokens). Please narrow your query."
            )
        return result

    if isinstance(result, list):
        for item in result:
            _guard_tool_output(item)
    return result


def tool_wrapper(request, handler):
    """Wrap a synchronous tool call with the screenshot and token handling."""
    return _guard_tool_output(handler(request))


async def async_tool_wrapper(request, handler):
    """Async twin of `tool_wrapper`, for `ToolNode(awrap_tool_call=...)`.

    `ToolNode` awaits the async wrapper, so a sync function registered there
    would raise "object ToolMessage can't be used in 'await' expression".
    """
    return _guard_tool_output(await handler(request))


async def create_workflow(checkpointer=None):
    """Create the workflow graph for the agent.

    Args:
        checkpointer: Optional LangGraph checkpointer to compile with. When
            omitted the graph runs without persistence.

    Returns:
        The compiled LangGraph workflow graph.
    """
    all_tools = await MyTools().getAllTools()

    workflow = StateGraph(state_schema=State)
    # Add nodes
    workflow.add_node("llm_with_tools", llm_with_tools,retry_policy=RetryPolicy(max_attempts=3))
    workflow.add_node(
        "tool_node",
        ToolNode(all_tools, handle_tool_errors=_tool_error_message, awrap_tool_call=async_tool_wrapper),
        retry_policy=RetryPolicy(max_attempts=3),
    )
    workflow.add_node("llm_is_task_complete", llm_is_task_complete)
    workflow.add_node("seed_todos", seed_standing_todos)

    # Add edges
    workflow.add_edge(START, "seed_todos")
    workflow.add_edge("seed_todos", "llm_with_tools")
    workflow.add_conditional_edges("llm_with_tools", is_tool_required)
    workflow.add_edge("tool_node", "llm_with_tools")
    workflow.add_conditional_edges("llm_is_task_complete", route_after_completion_check)

    return workflow.compile(checkpointer=checkpointer)

async def invoke_workflow_stream(
    thread_id,
    message,
    owner: str | None = None,
    user_email: str | None = None,
    graph=None,
):
    """
    Async generator that yields chunks from the workflow

    Args:
        thread_id: Conversation thread to run on.
        message: Initial messages for this turn.
        owner: Username owning the thread. Claims an unowned thread row on first
            use; a different existing owner is rejected inside `create_thread`.
        user_email: Signed-in user's email, forwarded to tools (calendar).
        graph: Optional pre-compiled (checkpointer-bound) graph to reuse, e.g.
            the server's shared ``app.state.agent_graph``. When omitted a
            per-call checkpointer + graph is created and closed when the
            stream ends.
    """
    stack = AsyncExitStack() if graph is None else None
    checkpointer = None
    try:
        if graph is None:
            connection_string = os.getenv("POSTGRES_CONNECTION_STRING")
            checkpointer = await stack.enter_async_context(
                AsyncPostgresSaver.from_conn_string(connection_string)
            )

            try:
                await checkpointer.setup()
            except Exception as e:
                print(f"Error setting up checkpointer: {e}")
                return

        try:
            await create_thread(thread_id, owner=owner)
        except ThreadOwnershipError as e:
            print(f"Thread ownership rejected: {e}")
            raise
        except Exception as e:
            print(f"Error creating thread: {e}")
            # Checkpointer might have done its job, so clean it up
            if checkpointer is not None:
                await asyncio.to_thread(checkpointer.delete_thread, thread_id)
            return

        if graph is None:
            graph = await create_workflow(checkpointer=checkpointer)
        skills = await get_skills_description()
        soul = await get_thread_soul(thread_id)

        config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 10000}

        async for chunk in graph.astream({"messages": message,"current_date": get_current_date(), "skills_description": skills, "soul": soul, "user_email": user_email},stream_mode="updates", config=config ):
            yield chunk
    finally:
        if stack is not None:
            await stack.aclose()


async def resume_workflow_stream(
    thread_id,
    resume_value,
    owner: str | None = None,
    graph=None,
):
    """Resume a paused (interrupted) thread with a human response.

    Sends ``Command(resume=resume_value)`` to the same checkpointer-bound graph
    the thread ran on; LangGraph reloads the saved conversation state and
    re-executes the interrupted node. Initial inputs (messages, current_date,
    skills, soul, user_email) are NOT re-sent: they already live in the
    checkpoint.

    Args:
        thread_id: Thread that is paused at a pending interrupt.
        resume_value: The value the ``interrupt()`` call should return, e.g. a
            ``HumanResponse`` dict ({"type": "accept"|"edit"|"response"|"ignore",
            "args": ...}).
        owner: Optional username; when supplied the thread must belong to it.
        graph: Optional pre-compiled checkpointer-bound graph (the server's
            shared ``app.state.agent_graph``). When omitted a per-call
            checkpointer + graph is created and closed when the stream ends.
    """
    stack = AsyncExitStack() if graph is None else None
    checkpointer = None
    try:
        if owner is not None and not await assert_thread_owner(thread_id, owner):
            raise ThreadOwnershipError(
                f"Thread {thread_id} is not owned by {owner}"
            )

        if graph is None:
            connection_string = os.getenv("POSTGRES_CONNECTION_STRING")
            checkpointer = await stack.enter_async_context(
                AsyncPostgresSaver.from_conn_string(connection_string)
            )
            try:
                await checkpointer.setup()
            except Exception as e:
                print(f"Error setting up checkpointer: {e}")
                return
            graph = await create_workflow(checkpointer=checkpointer)

        config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 10000}

        async for chunk in graph.astream(
            Command(resume=resume_value),
            config=config,
            stream_mode="updates",
        ):
            yield chunk
    finally:
        if stack is not None:
            await stack.aclose()

def get_current_date() -> str:
    """Get current date"""
    return datetime.now().strftime("%a %b %d, %Y")


async def get_skills_description() -> str:
    """Fetch all skills from the database and format them as a readable string."""
    connection_string = os.getenv("POSTGRES_CONNECTION_STRING")
    if not connection_string:
        return "Skills: none (database not configured)"

    try:
        conn = await asyncpg.connect(connection_string)
        try:
            rows = await conn.fetch("SELECT skill_name, skill_description FROM skills")
            if not rows:
                return "Skills: none"
            lines = ["Skills:"]
            for row in rows:
                lines.append(f"  - {row['skill_name']}: {row['skill_description']}")
            return "\n".join(lines)
        finally:
            await conn.close()
    except Exception:
        return "Skills: unable to fetch"

            
THREAD_TABLE = "threads"


class ThreadOwnershipError(Exception):
    """Raised when a thread belongs to a different user than the caller."""


async def ensure_threads_table() -> None:
    """Create the threads table and apply the ownership migration in place.

    Runs at server startup so a reboot needs no manual migration. Legacy rows
    created before ownership existed are assigned to `bkbest21` (overridable
    through the `THREAD_OWNER_BACKFILL` env var), which is the single account
    that existed before user segregation.
    """
    connection_string = os.getenv("POSTGRES_CONNECTION_STRING")
    if not connection_string:
        raise ValueError("POSTGRES_CONNECTION_STRING environment variable not set")

    backfill_owner = os.getenv("THREAD_OWNER_BACKFILL", "bkbest21")

    conn = await asyncpg.connect(connection_string)
    try:
        await conn.execute(f'''
            CREATE TABLE IF NOT EXISTS {THREAD_TABLE} (
                thread_id VARCHAR(255) PRIMARY KEY,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                soul TEXT,
                owner VARCHAR(255)
            )
        ''')
        await conn.execute(
            f'ALTER TABLE {THREAD_TABLE} ADD COLUMN IF NOT EXISTS soul TEXT'
        )
        await conn.execute(
            f'ALTER TABLE {THREAD_TABLE} ADD COLUMN IF NOT EXISTS owner VARCHAR(255)'
        )
        await conn.execute(
            f'UPDATE {THREAD_TABLE} SET owner = $1 WHERE owner IS NULL',
            backfill_owner,
        )
    finally:
        await conn.close()


async def get_user_email(username: str) -> str | None:
    """Return the email stored for `username`, or None when unknown."""
    connection_string = os.getenv("POSTGRES_CONNECTION_STRING")
    if not connection_string or not username:
        return None

    conn = await asyncpg.connect(connection_string)
    try:
        row = await conn.fetchrow(
            "SELECT email FROM users WHERE username = $1",
            username,
        )
        return row["email"] if row else None
    finally:
        await conn.close()


async def get_thread_owner(thread_id: str) -> str | None:
    """Return the username owning `thread_id`, or None when the thread is unknown."""
    connection_string = os.getenv("POSTGRES_CONNECTION_STRING")
    if not connection_string:
        raise ValueError("POSTGRES_CONNECTION_STRING environment variable not set")

    conn = await asyncpg.connect(connection_string)
    try:
        row = await conn.fetchrow(
            f'SELECT owner FROM {THREAD_TABLE} WHERE thread_id = $1',
            thread_id,
        )
        return row["owner"] if row else None
    finally:
        await conn.close()


async def assert_thread_owner(thread_id: str, username: str) -> bool:
    """Return True when `username` owns `thread_id`, False otherwise.

    A missing thread row also returns False: callers should treat unknown and
    foreign threads identically (404) so they do not leak existence.
    """
    owner = await get_thread_owner(thread_id)
    return owner == username


async def delete_thread(thread_id, owner: str | None = None):
    """
    delete all checkpoints for a thread and remove from threads table

    When `owner` is supplied the thread must belong to that user; the delete is
    skipped otherwise. Internal callers (cron cleanup) pass no owner.
    """

    connection_string = os.getenv("POSTGRES_CONNECTION_STRING")
    
    if not connection_string:
        raise ValueError("POSTGRES_CONNECTION_STRING environment variable not set")

    if owner is not None and not await assert_thread_owner(thread_id, owner):
        raise ThreadOwnershipError(
            f"Thread {thread_id} is not owned by {owner}"
        )
    
    try:
        with PostgresSaver.from_conn_string(connection_string) as checkpointer:  
            try:
                checkpointer.delete_thread(thread_id)
            except Exception as e:
                print(f"Error deleting checkpointer thread: {e}")
                return
        
        # Also delete from threads table
        try:
            conn = await asyncpg.connect(connection_string)
            try:
                await conn.execute(
                    f'DELETE FROM {THREAD_TABLE} WHERE thread_id = $1', thread_id
                )
            finally:
                await conn.close()
        except Exception as e:
            print(f"Error deleting thread from threads table: {e}")
            
    except Exception as e:
        print(f"Error in delete_thread: {e}")


def clear_thread_checkpoints(thread_id: str) -> None:
    """Delete checkpoint state for a thread but keep its `threads` row.

    Used by cron resets so owner/soul metadata survives every occurrence.
    """
    connection_string = os.getenv("POSTGRES_CONNECTION_STRING")
    if not connection_string:
        raise ValueError("POSTGRES_CONNECTION_STRING environment variable not set")

    with PostgresSaver.from_conn_string(connection_string) as checkpointer:
        try:
            checkpointer.delete_thread(thread_id)
        except Exception as e:
            print(f"Error clearing checkpointer thread {thread_id}: {e}")
        
        
async def create_thread(thread_id, soul: str = None, owner: str | None = None):
    """
    create a new thread by inserting thread_id into threads table

    `owner` is the username that owns the thread. When the row already exists
    the owner is set only if it was previously NULL; a conflicting non-NULL
    owner raises `ThreadOwnershipError` so one user cannot claim another's
    thread.
    """
    connection_string = os.getenv("POSTGRES_CONNECTION_STRING")
    
    if not connection_string:
        raise ValueError("POSTGRES_CONNECTION_STRING environment variable not set")
    
    try:
        # Connect to PostgreSQL
        conn = await asyncpg.connect(connection_string)
        
        try:
            # Create threads table if it doesn't exist (with soul + owner)
            await conn.execute(f'''
                CREATE TABLE IF NOT EXISTS {THREAD_TABLE} (
                    thread_id VARCHAR(255) PRIMARY KEY,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    soul TEXT,
                    owner VARCHAR(255)
                )
            ''')
            
            # Add columns if they don't exist (for existing tables)
            try:
                await conn.execute(f'''
                    ALTER TABLE {THREAD_TABLE} ADD COLUMN IF NOT EXISTS soul TEXT
                ''')
                await conn.execute(f'''
                    ALTER TABLE {THREAD_TABLE} ADD COLUMN IF NOT EXISTS owner VARCHAR(255)
                ''')
            except Exception:
                pass  # Columns might already exist

            existing = await conn.fetchrow(
                f'SELECT owner FROM {THREAD_TABLE} WHERE thread_id = $1',
                thread_id,
            )
            if existing is not None and owner is not None:
                stored_owner = existing["owner"]
                if stored_owner is not None and stored_owner != owner:
                    raise ThreadOwnershipError(
                        f"Thread {thread_id} belongs to {stored_owner}"
                    )
            
            # Insert the thread_id with soul/owner.
            # On conflict: update soul when provided, and set owner only when
            # the stored owner is still NULL.
            if soul is not None:
                await conn.execute(
                    f'''INSERT INTO {THREAD_TABLE} (thread_id, soul, owner)
                        VALUES ($1, $2, $3)
                        ON CONFLICT (thread_id) DO UPDATE SET
                            soul = $2,
                            owner = COALESCE({THREAD_TABLE}.owner, EXCLUDED.owner)''',
                    thread_id, soul, owner
                )
            else:
                await conn.execute(
                    f'''INSERT INTO {THREAD_TABLE} (thread_id, soul, owner)
                        VALUES ($1, $2, $3)
                        ON CONFLICT (thread_id) DO UPDATE SET
                            owner = COALESCE({THREAD_TABLE}.owner, EXCLUDED.owner)''',
                    thread_id, soul, owner
                )
            
        finally:
            await conn.close()
            
    except ThreadOwnershipError:
        raise
    except Exception as e:
        raise Exception(f"Failed to create thread: {str(e)}")

async def get_threads(owner: str | None = None):
    """
    Get thread IDs, optionally restricted to a single owning user.
    """
    connection_string = os.getenv("POSTGRES_CONNECTION_STRING")
    
    if not connection_string:
        raise ValueError("POSTGRES_CONNECTION_STRING environment variable not set")
    
    try:
        conn = await asyncpg.connect(connection_string)
        try:
            if owner is not None:
                rows = await conn.fetch(
                    f'SELECT thread_id, created_at, soul, owner FROM {THREAD_TABLE} '
                    'WHERE owner = $1 ORDER BY created_at DESC',
                    owner,
                )
            else:
                # Query distinct thread_ids from the threads table (including soul)
                rows = await conn.fetch(
                    f'SELECT thread_id, created_at, soul, owner FROM {THREAD_TABLE} '
                    'ORDER BY created_at DESC'
                )
            
            threads = []
            for row in rows:
                threads.append({
                    "thread_id": row['thread_id'],
                    "created_at": row['created_at'].isoformat() if row['created_at'] else None,
                    "soul": row['soul'],
                    "owner": row['owner'],
                })
            
            return {"threads": threads, "count": len(threads)}
            
        finally:
            await conn.close()
            
    except Exception as e:
        raise Exception(f"Failed to fetch threads: {str(e)}")


async def get_thread_soul(thread_id: str) -> str:
    """
    Get the soul for a specific thread from the database.
    
    Args:
        thread_id: The thread ID to look up
        
    Returns:
        The soul string for the thread, or None if not found
    """
    connection_string = os.getenv("POSTGRES_CONNECTION_STRING")
    
    if not connection_string:
        return None
    
    try:
        conn = await asyncpg.connect(connection_string)
        try:
            row = await conn.fetchrow(
                'SELECT soul FROM threads WHERE thread_id = $1',
                thread_id
            )
            return row['soul'] if row else None
        finally:
            await conn.close()
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Cron job persistence
# ---------------------------------------------------------------------------

CRON_TABLE = "crons"


def _to_iso_z(value) -> str:
    """Return a UTC ISO-8601 string with a `Z` suffix (or None)."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _cron_row_to_dict(row) -> dict:
    """Map a crons table row to the public cron payload."""
    try:
        owner = row["owner"]
    except (KeyError, IndexError):
        # Rows returned by older query paths / test stubs may omit `owner`.
        owner = None
    return {
        "cron_id": row["cron_id"],
        "name": row["name"],
        "thread_id": row["thread_id"],
        "prompt": row["prompt"],
        "schedule": row["schedule"],
        "is_active": row["is_active"],
        "owner": owner,
        "created_at": _to_iso_z(row["created_at"]),
        "next_run_at": _to_iso_z(row["next_run_at"]),
        "last_run_at": _to_iso_z(row["last_run_at"]),
    }


async def ensure_crons_table(conn) -> None:
    """Create the crons table and apply in-place migrations."""
    await conn.execute(
        f'''
        CREATE TABLE IF NOT EXISTS {CRON_TABLE} (
            cron_id     VARCHAR(255) PRIMARY KEY,
            name        VARCHAR(255) NOT NULL UNIQUE,
            thread_id   VARCHAR(255) NOT NULL,
            prompt      TEXT NOT NULL,
            schedule    VARCHAR(255) NOT NULL,
            is_active   BOOLEAN NOT NULL DEFAULT TRUE,
            created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
            next_run_at TIMESTAMPTZ,
            last_run_at TIMESTAMPTZ,
            owner       VARCHAR(255)
        )
        '''
    )
    # Upgrade older databases in place so a reboot needs no manual migration.
    await conn.execute(
        f'ALTER TABLE {CRON_TABLE} ADD COLUMN IF NOT EXISTS last_run_at TIMESTAMPTZ'
    )
    await conn.execute(
        f'ALTER TABLE {CRON_TABLE} ADD COLUMN IF NOT EXISTS owner VARCHAR(255)'
    )
    backfill_owner = os.getenv("THREAD_OWNER_BACKFILL", "bkbest21")
    await conn.execute(
        f'UPDATE {CRON_TABLE} SET owner = $1 WHERE owner IS NULL',
        backfill_owner,
    )


async def save_cron(
    name: str,
    prompt: str,
    schedule: str,
    thread_id: str,
    is_active: bool = True,
    owner: str | None = None,
) -> dict:
    """
    Create (or update) a cron job and return the stored record.

    Args:
        name: Human readable cron name, e.g. "Daily Tech Digest".
        prompt: Prompt sent to the agent on every run.
        schedule: Standard 5-field cron expression, e.g. "0 9 * * *".
        thread_id: Thread supplied by the UI (required). It is also used as the
            cron_id, so the cron and its thread always stay aligned.
        is_active: Whether the cron should be scheduled.
        owner: Username that owns the cron. When the name already belongs to a
            different owner, `ThreadOwnershipError` is raised.

    Returns:
        dict: The saved cron, including cron_id, thread_id and next_run_at.
    """
    connection_string = os.getenv("POSTGRES_CONNECTION_STRING")
    if not connection_string:
        raise ValueError("POSTGRES_CONNECTION_STRING environment variable not set")

    if not name or not str(name).strip():
        raise ValueError("name is required")
    if not prompt or not str(prompt).strip():
        raise ValueError("prompt is required")
    if not schedule or not croniter.is_valid(str(schedule).strip()):
        raise ValueError(f"invalid cron schedule: {schedule!r}")
    if not thread_id or not str(thread_id).strip():
        raise ValueError("thread_id is required")

    name = str(name).strip()
    prompt = str(prompt)
    schedule = str(schedule).strip()
    thread_id = str(thread_id).strip()

    # Compute the next run time in UTC
    now = datetime.now(timezone.utc)
    next_run_at = croniter(schedule, now).get_next(datetime) if is_active else None

    conn = await asyncpg.connect(connection_string)
    try:
        await ensure_crons_table(conn)

        # Upsert on name so re-saving a cron keeps its cron_id stable.
        existing = await conn.fetchrow(
            f'SELECT cron_id, owner FROM {CRON_TABLE} WHERE name = $1',
            name
        )
        if existing is not None and owner is not None:
            stored_owner = existing["owner"]
            if stored_owner is not None and stored_owner != owner:
                raise ThreadOwnershipError(
                    f"Cron {name!r} belongs to {stored_owner}"
                )
        cron_id = existing["cron_id"] if existing else thread_id

        row = await conn.fetchrow(
            f'''
            INSERT INTO {CRON_TABLE}
                (cron_id, name, thread_id, prompt, schedule, is_active, next_run_at, owner)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            ON CONFLICT (name) DO UPDATE SET
                thread_id   = EXCLUDED.thread_id,
                prompt      = EXCLUDED.prompt,
                schedule    = EXCLUDED.schedule,
                is_active   = EXCLUDED.is_active,
                next_run_at = EXCLUDED.next_run_at,
                owner       = COALESCE({CRON_TABLE}.owner, EXCLUDED.owner)
            RETURNING *
            ''',
            cron_id, name, thread_id, prompt, schedule, is_active, next_run_at, owner
        )

        # Ensure the thread used for checkpoints exists and is owned the same way
        try:
            await create_thread(row["thread_id"], owner=owner)
        except Exception as e:
            print(f"Warning: could not create thread for cron {row['thread_id']}: {e}")

        return _cron_row_to_dict(row)
    finally:
        await conn.close()


async def get_crons(active_only: bool = False, owner: str | None = None) -> list:
    """
    Fetch cron jobs, optionally restricted to a single owning user.

    Args:
        active_only: When True, only active crons are returned.
        owner: When supplied, only crons owned by this username are returned.

    Returns:
        list: Cron payloads ordered by creation time (newest first).
    """
    connection_string = os.getenv("POSTGRES_CONNECTION_STRING")
    if not connection_string:
        raise ValueError("POSTGRES_CONNECTION_STRING environment variable not set")

    conn = await asyncpg.connect(connection_string)
    try:
        await ensure_crons_table(conn)

        query = f'SELECT * FROM {CRON_TABLE}'
        params = []
        clauses = []
        if active_only:
            clauses.append('is_active = TRUE')
        if owner is not None:
            params.append(owner)
            clauses.append(f'owner = ${len(params)}')
        if clauses:
            query += ' WHERE ' + ' AND '.join(clauses)
        query += ' ORDER BY created_at DESC'

        rows = await conn.fetch(query, *params)
        return [_cron_row_to_dict(row) for row in rows]
    finally:
        await conn.close()


async def get_cron(cron_id: str, owner: str | None = None) -> dict:
    """Fetch a single cron by cron_id (or thread_id), or None if not found.

    When `owner` is supplied, a cron belonging to someone else is treated as
    not found.
    """
    connection_string = os.getenv("POSTGRES_CONNECTION_STRING")
    if not connection_string:
        raise ValueError("POSTGRES_CONNECTION_STRING environment variable not set")

    conn = await asyncpg.connect(connection_string)
    try:
        await ensure_crons_table(conn)
        row = await conn.fetchrow(
            f'SELECT * FROM {CRON_TABLE} WHERE cron_id = $1 OR thread_id = $1',
            cron_id
        )
        if row is None:
            return None
        if owner is not None and row["owner"] is not None and row["owner"] != owner:
            return None
        return _cron_row_to_dict(row)
    finally:
        await conn.close()


async def delete_cron(cron_id: str, owner: str | None = None) -> bool:
    """Delete a cron and the thread it runs on.

    The cron's thread is created for it alone (`save_cron` creates it and cron
    runs are checkpointed there), so deleting only the cron row would leave an
    orphaned thread plus its checkpoints behind.

    The row is read before deleting so the thread id is known: callers may pass
    either a cron_id or a thread_id, and the two can differ when a cron was
    renamed.

    Args:
        cron_id: The cron's cron_id or its thread_id.
        owner: When supplied, the cron must belong to this username.

    Returns:
        bool: True if a cron row was removed.
    """
    connection_string = os.getenv("POSTGRES_CONNECTION_STRING")
    if not connection_string:
        raise ValueError("POSTGRES_CONNECTION_STRING environment variable not set")

    conn = await asyncpg.connect(connection_string)
    try:
        await ensure_crons_table(conn)
        row = await conn.fetchrow(
            f'SELECT thread_id, owner FROM {CRON_TABLE} WHERE cron_id = $1 OR thread_id = $1',
            cron_id
        )
        if row is not None and owner is not None and row["owner"] is not None and row["owner"] != owner:
            return False
        if row is None:
            return False
        result = await conn.execute(
            f'DELETE FROM {CRON_TABLE} WHERE cron_id = $1 OR thread_id = $1',
            cron_id
        )
        deleted = result.endswith(" 1")
    finally:
        await conn.close()

    if deleted and row is not None and row["thread_id"]:
        try:
            await delete_thread(row["thread_id"])
        except Exception as e:
            # The cron is already gone; a thread cleanup failure must not make
            # the delete look unsuccessful.
            logger.warning(
                "Could not delete thread %s for cron %s: %s",
                row["thread_id"],
                cron_id,
                e,
            )

    return deleted


async def set_cron_active(
    cron_id: str, is_active: bool, owner: str | None = None
) -> dict:
    """Enable or disable a cron and recompute next_run_at. Returns the updated cron."""
    connection_string = os.getenv("POSTGRES_CONNECTION_STRING")
    if not connection_string:
        raise ValueError("POSTGRES_CONNECTION_STRING environment variable not set")

    conn = await asyncpg.connect(connection_string)
    try:
        await ensure_crons_table(conn)

        row = await conn.fetchrow(
            f'SELECT * FROM {CRON_TABLE} WHERE cron_id = $1 OR thread_id = $1',
            cron_id
        )
        if not row:
            return None
        if owner is not None and row["owner"] is not None and row["owner"] != owner:
            return None

        next_run_at = None
        if is_active:
            now = datetime.now(timezone.utc)
            next_run_at = croniter(row["schedule"], now).get_next(datetime)

        updated = await conn.fetchrow(
            f'''
            UPDATE {CRON_TABLE}
               SET is_active = $2, next_run_at = $3
             WHERE cron_id = $1
            RETURNING *
            ''',
            row["cron_id"], is_active, next_run_at
        )
        return _cron_row_to_dict(updated)
    finally:
        await conn.close()


async def ensure_crons_table_exists() -> None:
    """Create the crons table (standalone connection, for app startup)."""
    connection_string = os.getenv("POSTGRES_CONNECTION_STRING")
    if not connection_string:
        raise ValueError("POSTGRES_CONNECTION_STRING environment variable not set")

    conn = await asyncpg.connect(connection_string)
    try:
        await ensure_crons_table(conn)
    finally:
        await conn.close()


def _next_occurrence(schedule: str, after: datetime) -> datetime:
    """Return the next UTC run time strictly after `after`."""
    return croniter(schedule, after).get_next(datetime)


async def claim_due_crons(limit: int = 50) -> list:
    """
    Atomically claim crons that are due and advance their schedule.

    Claiming happens *before* the workflow runs and is committed immediately.
    That gives at-most-once semantics: if the server dies mid-run, the claimed
    occurrence is never re-fired on restart (missed runs are skipped).

    Args:
        limit: Maximum number of crons to claim in one tick.

    Returns:
        list: Claimed cron payloads, including the advanced `next_run_at`.
    """
    connection_string = os.getenv("POSTGRES_CONNECTION_STRING")
    if not connection_string:
        raise ValueError("POSTGRES_CONNECTION_STRING environment variable not set")

    conn = await asyncpg.connect(connection_string)
    try:
        await ensure_crons_table(conn)

        async with conn.transaction():
            rows = await conn.fetch(
                f'''
                SELECT * FROM {CRON_TABLE}
                 WHERE is_active = TRUE
                   AND next_run_at IS NOT NULL
                   AND next_run_at <= $1
                 ORDER BY next_run_at
                 LIMIT $2
                 FOR UPDATE SKIP LOCKED
                ''',
                datetime.now(timezone.utc), limit
            )

            claimed = []
            for row in rows:
                try:
                    next_run_at = _next_occurrence(row["schedule"], datetime.now(timezone.utc))
                except Exception as e:
                    print(f"⚠️  Cron {row['cron_id']} has an invalid schedule {row['schedule']!r}: {e}")
                    continue

                updated = await conn.fetchrow(
                    f'''
                    UPDATE {CRON_TABLE}
                       SET last_run_at = $2, next_run_at = $3
                     WHERE cron_id = $1
                    RETURNING *
                    ''',
                    row["cron_id"], datetime.now(timezone.utc), next_run_at
                )
                claimed.append(_cron_row_to_dict(updated))

            return claimed
    finally:
        await conn.close()


async def recompute_cron_next_runs() -> int:
    """
    Reconcile `next_run_at` with the stored schedules (called on startup).

    Missed runs are intentionally skipped: any cron whose `next_run_at` is
    NULL or in the past is moved forward to its next future occurrence instead
    of being fired. Inactive crons have `next_run_at` cleared.

    Returns:
        int: Number of rows adjusted.
    """
    connection_string = os.getenv("POSTGRES_CONNECTION_STRING")
    if not connection_string:
        raise ValueError("POSTGRES_CONNECTION_STRING environment variable not set")

    conn = await asyncpg.connect(connection_string)
    try:
        await ensure_crons_table(conn)
        now = datetime.now(timezone.utc)

        rows = await conn.fetch(f'SELECT cron_id, schedule, is_active, next_run_at FROM {CRON_TABLE}')
        adjusted = 0

        for row in rows:
            if not row["is_active"]:
                if row["next_run_at"] is not None:
                    await conn.execute(
                        f'UPDATE {CRON_TABLE} SET next_run_at = NULL WHERE cron_id = $1',
                        row["cron_id"]
                    )
                    adjusted += 1
                continue

            if row["next_run_at"] is not None and row["next_run_at"] > now:
                continue

            try:
                next_run_at = _next_occurrence(row["schedule"], now)
            except Exception as e:
                print(f"⚠️  Cron {row['cron_id']} has an invalid schedule {row['schedule']!r}: {e}")
                continue

            await conn.execute(
                f'UPDATE {CRON_TABLE} SET next_run_at = $2 WHERE cron_id = $1',
                row["cron_id"], next_run_at
            )
            adjusted += 1

        return adjusted
    finally:
        await conn.close()


def get_thread(thread_id):
    """
    Get a specific thread by thread_id
    """
    connection_string = os.getenv("POSTGRES_CONNECTION_STRING")
    
    if not connection_string:
        raise ValueError("POSTGRES_CONNECTION_STRING environment variable not set")
    try:
        with PostgresSaver.from_conn_string(connection_string) as checkpointer:  
            try:
                config = {"configurable": {"thread_id": thread_id}}
                result = checkpointer.get_tuple(config)
                return result
            except Exception as e:
                print(f"Error getting checkpointer thread: {e}")
                return
            
    except Exception as e:
        print(f"Error in get_thread: {e}")

graph = asyncio.run(create_workflow())

if __name__ == "__main__":
    # Example usage
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
            
    async def main():
        
        # Then invoke the workflow stream
        # async for chunk in invoke_workflow_stream("17", [HumanMessage("do you know any skills, don't access any tools.")]):
        #     print(chunk)
        
        # Finally, clean up by deleting the thread
        print(await get_threads())
        # await print(get_thread("thread_2e61jwp1a_1774693865061"))
    
    asyncio.run(main())
