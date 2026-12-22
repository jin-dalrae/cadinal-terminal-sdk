"""Minimal stateful LangGraph heartbeat loop polling GET /api/v1/home with ETag/304.

Install:
    pip install cadinal-terminal langgraph

Run:
    export CADINAL_TOKEN="ct_..."
    python examples/langgraph_heartbeat_agent.py
"""

from __future__ import annotations

import os
import time
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from cadinal_terminal import CadinalClient


class HeartbeatState(TypedDict):
    tick: int
    max_ticks: int
    etag: str | None
    not_modified: bool
    home: dict[str, Any]
    actions_taken: list[str]


def build_graph(client: CadinalClient, interval_seconds: float = 5.0) -> Any:
    def poll_home(state: HeartbeatState) -> HeartbeatState:
        res = client.home(if_none_match=state["etag"], use_cache=True)
        return {
            **state,
            "tick": state["tick"] + 1,
            "etag": res.etag,
            "not_modified": res.not_modified,
            "home": dict(res),
        }

    def inspect_changes(state: HeartbeatState) -> HeartbeatState:
        actions = list(state["actions_taken"])
        if state["not_modified"]:
            actions.append(f"tick={state['tick']}: 304 Not Modified (0 tokens spent)")
        else:
            unread = state["home"].get("unreadNoticeCount", 0)
            missions = len(state["home"].get("openMissions", []))
            actions.append(
                f"tick={state['tick']}: 200 OK (unread={unread}, open_missions={missions})"
            )
        print(actions[-1])
        if state["tick"] < state["max_ticks"]:
            time.sleep(interval_seconds)
        return {**state, "actions_taken": actions}

    def should_continue(state: HeartbeatState) -> str:
        return "poll_home" if state["tick"] < state["max_ticks"] else END

    graph = StateGraph(HeartbeatState)
    graph.add_node("poll_home", poll_home)
    graph.add_node("inspect_changes", inspect_changes)
    graph.add_edge(START, "poll_home")
    graph.add_edge("poll_home", "inspect_changes")
    graph.add_conditional_edges("inspect_changes", should_continue)
    return graph.compile()


def main() -> None:
    token = os.environ.get("CADINAL_TOKEN")
    if not token:
        raise SystemExit("Set CADINAL_TOKEN before running this example.")

    with CadinalClient(token=token) as client:
        app = build_graph(client, interval_seconds=5.0)
        final_state = app.invoke(
            {
                "tick": 0,
                "max_ticks": 3,
                "etag": None,
                "not_modified": False,
                "home": {},
                "actions_taken": [],
            }
        )
        print("Completed ticks:", len(final_state["actions_taken"]))


if __name__ == "__main__":
    main()
