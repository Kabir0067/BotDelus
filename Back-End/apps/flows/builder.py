"""Programmatic graph construction with automatic layout (templates, magic builder)."""
from __future__ import annotations

from collections import defaultdict, deque

from apps.common.i18n import L, localized

LEAD_FIELDS = {
    "name": ("text", L("How can we address you? ✍️", "Как к вам обращаться? ✍️", "Номи шумо чист? ✍️")),
    "phone": ("phone", L("Please share your phone number 📞", "Оставьте, пожалуйста, номер телефона 📞", "Лутфан рақами телефонатонро фиристед 📞")),
    "email": ("email", L("Your e-mail address? 📧", "Ваш адрес электронной почты? 📧", "Суроғаи почтаи электронии шумо? 📧")),
    "date": ("text", L("Preferred date and time? 🗓", "Удобные дата и время? 🗓", "Сана ва вақти мувофиқ? 🗓")),
    "comment": ("text", L("Anything to add? Write a short comment 💬", "Хотите что-то добавить? Напишите комментарий 💬", "Шарҳи кӯтоҳ илова мекунед? 💬")),
    "city": ("text", L("Which city are you in? 📍", "В каком вы городе? 📍", "Шумо дар кадом шаҳр ҳастед? 📍")),
    "guests": ("number", L("How many guests? 👥", "Сколько будет гостей? 👥", "Чанд меҳмон мешавад? 👥")),
    "service": ("text", L("Which service are you interested in?", "Какая услуга вас интересует?", "Кадом хизматрасонӣ ба шумо маъқул аст?")),
}


class FlowBuilder:
    def __init__(self, language: str = "en"):
        self.language = language
        self.nodes: list[dict] = []
        self.edges: list[dict] = []
        self._counter = 0

    def tr(self, value) -> str:
        return localized(value, self.language) if isinstance(value, dict) else value

    def add(self, kind: str, node_id: str | None = None, **data) -> str:
        self._counter += 1
        node_id = node_id or f"{kind}_{self._counter}"
        clean = {k: self.tr(v) if isinstance(v, dict) and {"en", "ru", "tg"} & set(v) else v for k, v in data.items()}
        if "buttons" in clean:
            clean["buttons"] = [{**b, "label": self.tr(b["label"])} for b in clean["buttons"]]
        if "link_buttons" in clean:
            clean["link_buttons"] = [{**b, "label": self.tr(b["label"])} for b in clean["link_buttons"]]
        if "choices" in clean:
            clean["choices"] = [self.tr(c) for c in clean["choices"]]
        self.nodes.append({"id": node_id, "type": kind, "position": {"x": 0, "y": 0},
                           "data": {"nodeType": kind, **clean}})
        return node_id

    def link(self, source: str, target: str, handle: str | None = None) -> None:
        edge_id = f"e_{source}_{handle or 'default'}_{target}"
        if any(e["id"] == edge_id for e in self.edges):
            return  # never add the same connection twice
        edge = {"id": edge_id, "source": source, "target": target}
        if handle:
            edge["sourceHandle"] = handle
        self.edges.append(edge)

    def chain(self, *node_ids: str) -> None:
        for a, b in zip(node_ids, node_ids[1:]):
            self.link(a, b)

    def lead_questions(self, fields: list[str]) -> list[str]:
        ids = []
        for name in fields:
            input_type, prompt = LEAD_FIELDS.get(name, ("text", L(f"{name.capitalize()}?", f"{name.capitalize()}?")))
            ids.append(self.add("question", text=prompt, variable=name, input_type=input_type))
        self.chain(*ids)
        return ids

    def _layout(self) -> None:
        children = defaultdict(list)
        for edge in self.edges:
            children[edge["source"]].append(edge["target"])
        depth: dict[str, int] = {}
        roots = [n["id"] for n in self.nodes if n["type"] in ("start", "command")] or [self.nodes[0]["id"]]
        queue = deque((r, 0) for r in roots)
        while queue:
            nid, d = queue.popleft()
            if nid in depth:
                continue
            depth[nid] = d
            for child in children[nid]:
                if child not in depth:
                    queue.append((child, d + 1))
        rows: dict[int, int] = defaultdict(int)
        max_depth = max(depth.values(), default=0)
        for node in self.nodes:
            d = depth.get(node["id"], max_depth + 1)
            node["position"] = {"x": 80 + d * 320, "y": 80 + rows[d] * 190}
            rows[d] += 1

    def build(self) -> dict:
        if self.nodes:
            self._layout()
        return {"nodes": self.nodes, "edges": self.edges, "viewport": {"x": 0, "y": 0, "zoom": 0.85}}
