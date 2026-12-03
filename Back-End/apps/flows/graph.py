"""Graph helpers shared by the validator and the runtime engine."""
from __future__ import annotations

import hashlib
import json

DEFAULT_HANDLES = {None, "", "default", "out", "output", "source"}


def node_type(node: dict) -> str:
    data = node.get("data") or {}
    return str(data.get("nodeType") or node.get("type") or "")


def node_data(node: dict) -> dict:
    data = node.get("data")
    return data if isinstance(data, dict) else {}


def index_nodes(graph: dict) -> dict[str, dict]:
    return {str(n.get("id")): n for n in graph.get("nodes") or [] if isinstance(n, dict) and n.get("id")}


def outgoing(graph: dict, source: str) -> list[dict]:
    return [e for e in graph.get("edges") or [] if isinstance(e, dict) and str(e.get("source")) == source]


def button_id(button: dict, index: int) -> str:
    return str(button.get("id") or button.get("value") or f"btn{index + 1}")


def next_node_id(graph: dict, source: str, handle: str | None = None) -> str | None:
    edges = outgoing(graph, source)
    if handle not in DEFAULT_HANDLES:
        for edge in edges:
            if str(edge.get("sourceHandle") or "") == handle:
                return str(edge.get("target"))
        return None
    for edge in edges:
        if edge.get("sourceHandle") in DEFAULT_HANDLES:
            return str(edge.get("target"))
    return str(edges[0].get("target")) if len(edges) == 1 else None


def find_start(graph: dict) -> dict | None:
    for node in graph.get("nodes") or []:
        if isinstance(node, dict) and node_type(node) == "start":
            return node
    return None


def checksum(graph: dict) -> str:
    return hashlib.sha256(json.dumps(graph, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def empty_graph() -> dict:
    return {
        "nodes": [{"id": "start", "type": "start", "position": {"x": 80, "y": 120}, "data": {"nodeType": "start"}}],
        "edges": [],
        "viewport": {"x": 0, "y": 0, "zoom": 1},
    }
