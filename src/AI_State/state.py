"""
This module defines the state structure for the weather agent application.

The State class uses TypedDict to define a strongly-typed state structure,
with each field annotated with its corresponding reducer function.
This approach helps maintain type safety and ensures that state updates
are handled through the appropriate reducer functions.
"""

from typing_extensions import Annotated
from AI_Reducers.reducers import file_reducer
from langchain.agents.middleware.types import AgentState
from typing import TypedDict, Literal, Optional
from langmem.short_term import RunningSummary


class Todo(TypedDict):
    content: str
    status: Literal["pending", "completed","in_progress"]


class State(AgentState):
    """
    Defines the state structure for the weather agent.
    
    Fields:
        messages: List of messages in the conversation
            - Uses message_reducer to manage message state
        isToolNeeded: Boolean indicating whether a tool is needed
            - Uses tool_reducer to manage tool state
    """
    # messages: Annotated[list, message_reducer]
    todos: list[Todo]
    files: Annotated[dict[str, str], file_reducer]
    summary: RunningSummary | None
    current_date: str
    skills_description: str
    soul: str | None
    # Email of the signed-in user whose session this thread belongs to. Used by
    # tools (e.g. calendar) that need the caller's identity.
    user_email: Optional[str] = None
    # Set by the `llm_is_task_complete` node so the router can decide whether
    # to continue another loop or finish.
    is_task_complete: Optional[bool] = None
    task_completion_reasoning: Optional[str] = None
    # Note describing outstanding work, shown to the agent in its system prompt.
    # Kept out of `messages` so the completion check does not read its own note
    # back and keep verdicting "incomplete".
    pending_tasks_note: Optional[str] = None
    # Number of consecutive "not complete" verdicts, used to cap the loop.
    incomplete_attempts: int = 0