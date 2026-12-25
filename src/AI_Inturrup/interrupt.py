"""Human-in-the-loop interrupt schemas for LangGraph.

These mirror the Agent Inbox ``HumanInterrupt`` / ``HumanResponse`` contract so
the graph can pause with ``interrupt(...)`` and a UI/API can render the request
and resume with a structured response.
"""

from typing import Literal, Optional, TypedDict, Union


class HumanInterruptConfig(TypedDict):
    """Which actions a reviewer may take for one interrupt."""

    allow_ignore: bool
    allow_respond: bool
    allow_edit: bool
    allow_accept: bool


class ActionRequest(TypedDict):
    """The action (e.g. a tool call) and its arguments under review."""

    action: str
    args: dict


class HumanInterrupt(TypedDict):
    """Payload passed to ``interrupt()`` to ask a human to review an action."""

    action_request: ActionRequest
    config: HumanInterruptConfig
    description: Optional[str]


class HumanResponse(TypedDict):
    """Resume value returned by ``interrupt()`` once the human responds."""

    type: Literal["accept", "ignore", "response", "edit"]
    args: Union[None, str, ActionRequest]
