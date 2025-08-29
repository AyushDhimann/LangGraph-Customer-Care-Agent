from __future__ import annotations

from typing import Any, Dict, List, Optional, TypedDict


class AgentState(TypedDict, total=False):
    # Input schema
    customer_name: str
    email: str
    query: str
    priority: str
    ticket_id: str

    # Derived / working fields
    parsed: Dict[str, Any]
    entities: Dict[str, Any]
    normalized: Dict[str, Any]
    enriched: Dict[str, Any]
    flags: Dict[str, Any]

    clarification: Optional[str]
    answers: List[str]

    kb_results: List[Dict[str, Any]]

    decisions: Dict[str, Any]
    ticket_updates: Dict[str, Any]

    response: Optional[str]
    actions: List[Dict[str, Any]]
    notifications: List[Dict[str, Any]]

    logs: List[str]


DEFAULT_STATE: AgentState = {
    "answers": [],
    "kb_results": [],
    "actions": [],
    "notifications": [],
    "logs": [],
}


