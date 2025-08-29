from __future__ import annotations

import json
from typing import Any, Dict, Optional

from dotenv import load_dotenv
from .gemini_client import GeminiClient
from .types import AgentState
from .db import (
    init_db,
    seed_if_empty,
    find_order_by_number,
    find_customer_by_email,
    count_tickets_for_customer,
    upsert_ticket,
    close_ticket,
    create_notification,
)

# Load environment variables
load_dotenv()

# Ensure DB exists and seeded
init_db()
seed_if_empty()


class MCPClientBase:
    name: str

    def __init__(self, gemini: GeminiClient) -> None:
        self.gemini = gemini

    def execute_ability(self, ability: str, state: AgentState, instruction: str, output_schema_hint: Optional[str] = None) -> Dict[str, Any]:
        schema_hint = output_schema_hint or (
            "Return JSON with keys: state_updates (object), log (string)."
        )
        
        # Truncate state to avoid token limits - keep only essential fields
        essential_state = {
            "customer_name": state.get("customer_name"),
            "email": state.get("email"),
            "query": state.get("query"),
            "priority": state.get("priority"),
            "ticket_id": state.get("ticket_id"),
            # Keep recent logs but limit them
            "logs": (state.get("logs") or [])[-3:] if state.get("logs") else [],
        }
        
        # ATLAS overrides: perform real DB work for specific abilities
        if self.name == "ATLAS":
            return self._execute_atlas(ability, state, instruction)

        # COMMON route via Gemini
        prompt = (
            f"[MCP Server: {self.name}] Execute ability '{ability}'.\n"
            f"Instruction: {instruction}\n\n"
            f"Current state (JSON):\n{json.dumps(essential_state, ensure_ascii=False)}\n\n"
            f"{schema_hint}"
        )
        try:
            return self.gemini.generate_json(prompt)
        except Exception as exc:
            raise RuntimeError(f"Failed to execute ability '{ability}' via {self.name}: {exc}")

    def _execute_atlas(self, ability: str, state: AgentState, instruction: str) -> Dict[str, Any]:
        # UNDERSTAND: extract_entities → read order number from query
        if ability == "extract_entities":
            import re
            m = re.search(r"#?(\d{4,})", (state.get("query") or ""))
            order_id = m.group(1) if m else None
            updates: Dict[str, Any] = {}
            if order_id:
                updates["order_id"] = order_id
                order = find_order_by_number(order_id)
                if order:
                    updates["product"] = order.get("item")
                    updates["account_id"] = order.get("customer_id")
                    updates.setdefault("account_hints", {})
                    updates["account_hints"] = {"order_id": order_id}
            return {"state_updates": updates, "log": f"ATLAS: Entities extracted order_id={order_id}"}

        # PREPARE: enrich_records → add SLA / ticket counts
        if ability == "enrich_records":
            updates: Dict[str, Any] = {}
            email = state.get("email")
            customer = find_customer_by_email(email) if email else None
            if customer:
                num_tickets = count_tickets_for_customer(customer["id"])
                updates.update({
                    "account_name": customer["name"],
                    "account_email": customer["email"],
                    "previous_tickets": num_tickets,
                })
            return {"state_updates": updates, "log": "ATLAS: Records enriched from DB"}

        # ASK / WAIT not persisted in DB in this demo

        # RETRIEVE: knowledge_base_search → emulate via orders and item heuristics
        if ability == "knowledge_base_search":
            # Simple heuristic results
            results = [
                {"title": "Damaged Item Policy", "summary": "Replacement policy and steps."},
                {"title": "Order Tracking and Status", "summary": "Track and check status."},
                {"title": "Replacement Process Guide", "summary": "How to request replacement."},
            ]
            return {"state_updates": {"kb_results": results}, "log": "ATLAS: KB heuristic results"}

        # DECIDE: escalation_decision → no DB write, but could tag
        if ability == "escalation_decision":
            return {"state_updates": {"decision": "escalate", "escalation_details": {"suggested_assignee": "Tier 1 Support", "suggested_queue": "Customer Support Queue"}}, "log": "ATLAS: Escalation decided"}

        # UPDATE: update_ticket / close_ticket → persist to DB
        if ability == "update_ticket":
            ticket_id = state.get("ticket_id") or "TCK-AUTO"
            order_number = state.get("order_id")
            # Use high priority if provided
            priority = (state.get("priority") or "medium").upper()
            upsert_ticket(ticket_id=ticket_id, order_number=order_number, customer_id=state.get("account_id"), status="ESCALATED" if state.get("decision") == "escalate" else "IN_PROGRESS", priority=priority, remarks="Auto-updated by agent")
            return {"state_updates": {"status": "ESCALATED" if state.get("decision") == "escalate" else "IN_PROGRESS"}, "log": f"ATLAS: Ticket {ticket_id} updated"}

        if ability == "close_ticket":
            ticket_id = state.get("ticket_id") or "TCK-AUTO"
            if state.get("decision") != "escalate":
                close_ticket(ticket_id)
                return {"state_updates": {"status": "CLOSED"}, "log": f"ATLAS: Ticket {ticket_id} closed"}
            return {"state_updates": {"status": state.get("status", "ESCALATED")}, "log": f"ATLAS: Ticket {ticket_id} not closed (escalated)"}

        # DO: execute_api_calls / trigger_notifications → create notification
        if ability == "execute_api_calls":
            # No-op: pretend actions executed
            return {"state_updates": {}, "log": "ATLAS: API actions executed"}

        if ability == "trigger_notifications":
            ticket_id = state.get("ticket_id") or "TCK-AUTO"
            message = f"Update for ticket {ticket_id}: status {state.get('status','ESCALATED')}"
            create_notification(ticket_id, channel="email", message=message)
            return {"state_updates": {}, "log": "ATLAS: Notification recorded in DB"}

        # Default to Gemini if not overridden
        essential_state = {
            "customer_name": state.get("customer_name"),
            "email": state.get("email"),
            "query": state.get("query"),
            "priority": state.get("priority"),
            "ticket_id": state.get("ticket_id"),
        }
        prompt = (
            f"[MCP Server: {self.name}] Execute ability '{ability}'.\n"
            f"Instruction: {instruction}\n\n"
            f"Current state (JSON):\n{json.dumps(essential_state, ensure_ascii=False)}\n\n"
            "Return JSON with keys: state_updates (object), log (string)."
        )
        return self.gemini.generate_json(prompt)


class CommonClient(MCPClientBase):
    name = "COMMON"


class AtlasClient(MCPClientBase):
    name = "ATLAS"


class MCPRouter:
    def __init__(self, gemini: GeminiClient) -> None:
        self.common = CommonClient(gemini)
        self.atlas = AtlasClient(gemini)

    def for_server(self, server: str) -> MCPClientBase:
        server_upper = (server or "").upper()
        if server_upper == "COMMON":
            return self.common
        if server_upper == "ATLAS":
            return self.atlas
        # Default to COMMON
        return self.common
