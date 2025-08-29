from __future__ import annotations

from typing import Any, Dict, List

from langgraph.graph import END, StateGraph

from .config import load_agent_config
from .gemini_client import GeminiClient
from .logger import log_stage
from .mcp_clients import MCPRouter
from .types import AgentState, DEFAULT_STATE


class LangieAgent:
    def __init__(self, config_path: str = "config/agent_config.yaml") -> None:
        self.cfg = load_agent_config(config_path)
        self.gemini = GeminiClient()  # Will use env vars for model and API key
        self.router = MCPRouter(self.gemini)
        self.graph = self._build_graph()

    # --- Stage execution helpers ---
    def _run_stage(self, state: AgentState, stage_name: str, stage_cfg: Dict[str, Any]) -> AgentState:
        mode = stage_cfg.get("mode", "deterministic")
        abilities: List[Dict[str, Any]] = stage_cfg.get("abilities", [])

        if mode == "deterministic":
            for ability in abilities:
                state = self._execute_ability(state, stage_name, ability)
            return state

        # Non-deterministic orchestration: pick abilities dynamically
        # For demo, always run solution_evaluation; then conditionally run escalation_decision if score < 90
        chosen: List[Dict[str, Any]] = []
        # Always include solution_evaluation if present
        se = next((a for a in abilities if a.get("name") == "solution_evaluation"), None)
        if se:
            chosen.append(se)
            state = self._execute_ability(state, stage_name, se)
        # Inspect decision score and decide
        score = 0
        decisions = state.get("decisions") or {}
        if isinstance(decisions, dict):
            score = int(decisions.get("score", 0))

        if score < 90:
            esc = next((a for a in abilities if a.get("name") == "escalation_decision"), None)
            if esc:
                chosen.append(esc)
                state = self._execute_ability(state, stage_name, esc)
        upd = next((a for a in abilities if a.get("name") == "update_payload"), None)
        if upd:
            chosen.append(upd)
            state = self._execute_ability(state, stage_name, upd)
        return state

    def _execute_ability(self, state: AgentState, stage_name: str, ability_cfg: Dict[str, Any]) -> AgentState:
        ability = ability_cfg.get("name")
        server = ability_cfg.get("server")
        prompt = ability_cfg.get("prompt", "")
        client = self.router.for_server(server)
        result = client.execute_ability(ability, state, prompt)
        # Merge state updates
        updates = result.get("state_updates") or {}
        if not isinstance(updates, dict):
            updates = {}
        # Keep a shallow merge for demo
        merged: AgentState = {**state, **updates}
        log_msg = result.get("log") or f"Executed {ability}"
        merged.setdefault("logs", []).append(f"{stage_name}:{ability}:{server} - {log_msg}")
        log_stage(stage_name, ability, server, log_msg)
        return merged

    # --- Graph construction ---
    def _build_graph(self):
        builder = StateGraph(dict)

        cfg_stages: Dict[str, Any] = self.cfg.get("stages", {})
        stage_names = [
            "INTAKE",
            "UNDERSTAND",
            "PREPARE",
            "ASK",
            "WAIT",
            "RETRIEVE",
            "DECIDE",
            "UPDATE",
            "CREATE",
            "DO",
            "COMPLETE",
        ]

        def make_node(stage_key: str):
            def _node(state: AgentState) -> AgentState:
                stage_cfg = cfg_stages.get(stage_key, {})
                return self._run_stage(state, stage_key, stage_cfg)
            return _node

        # Add nodes
        for name in stage_names:
            builder.add_node(name, make_node(name))

        # Deterministic linear flow for simplicity; DECIDE node does internal orchestration
        for i in range(len(stage_names) - 1):
            builder.add_edge(stage_names[i], stage_names[i + 1])

        builder.set_entry_point("INTAKE")
        builder.add_edge(stage_names[-1], END)
        return builder

    # --- Public API ---
    def run(self, initial_state: AgentState) -> AgentState:
        state: AgentState = {**DEFAULT_STATE, **initial_state}
        # Manual deterministic traversal to ensure state persistence, while graph is built for structure/visualization
        stage_order = [
            "INTAKE",
            "UNDERSTAND",
            "PREPARE",
            "ASK",
            "WAIT",
            "RETRIEVE",
            "DECIDE",
            "UPDATE",
            "CREATE",
            "DO",
            "COMPLETE",
        ]
        for stage in stage_order:
            stage_cfg = self.cfg.get("stages", {}).get(stage, {})
            state = self._run_stage(state, stage, stage_cfg)
        return state


