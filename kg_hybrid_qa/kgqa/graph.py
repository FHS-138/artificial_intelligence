# -*- coding: utf-8 -*-
"""知识图谱数据结构与实体链接。"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Iterable

from .textutil import char_ngrams, cosine_counter, text_similarity


class KnowledgeGraph:
    def __init__(self, data: dict):
        self.meta = data.get("meta", {})
        self.entities = {e["id"]: e for e in data.get("entities", [])}
        self.relations = {r["id"]: r for r in data.get("relations", [])}
        self.triples = data.get("triples", [])
        self.out = defaultdict(list)
        self.in_edges = defaultdict(list)
        self.triple_index = {}
        for idx, t in enumerate(self.triples):
            self.out[t["head"]].append((t["relation"], t["tail"], float(t.get("weight", 1.0)), idx))
            self.in_edges[t["tail"]].append((t["relation"], t["head"], float(t.get("weight", 1.0)), idx))
            self.triple_index[(t["head"], t["relation"], t["tail"])] = idx
        self.max_out_degree = max((len(v) for v in self.out.values()), default=1)
        self._build_alias_index()

    @classmethod
    def load(cls, path: str | Path) -> "KnowledgeGraph":
        with open(path, "r", encoding="utf-8") as f:
            return cls(json.load(f))

    def _build_alias_index(self):
        alias_map = defaultdict(list)
        for eid, e in self.entities.items():
            for alias in set(e.get("aliases", []) + [e["name"]]):
                if alias:
                    alias_map[alias].append(eid)
        # 先长后短，优先匹配完整论文标题、完整机构名等
        self.alias_list = sorted(alias_map.items(), key=lambda kv: (-len(kv[0]), kv[0]))

    def entity(self, eid: str) -> dict:
        return self.entities[eid]

    def name(self, eid: str) -> str:
        return self.entities[eid]["name"]

    def etype(self, eid: str) -> str:
        return self.entities[eid]["type"]

    def relation_name(self, rid: str) -> str:
        return self.relations[rid]["name"]

    def neighbors(self, eid: str) -> list[tuple[str, str, float, int]]:
        return self.out.get(eid, [])

    def out_relations(self, eid: str) -> list[str]:
        return [r for r, _, _, _ in self.out.get(eid, [])]

    def has_triple(self, head: str, relation: str, tail: str) -> bool:
        return (head, relation, tail) in self.triple_index

    def link_entity(self, text: str) -> str | None:
        """返回问题中最靠前的实体；找不到时使用字符 n-gram 相似度兜底。"""
        candidates = []
        for alias, eids in self.alias_list:
            pos = text.find(alias)
            if pos >= 0:
                for eid in eids:
                    candidates.append((pos, -len(alias), eid))
        if candidates:
            candidates.sort()
            return candidates[0][2]
        # 模糊兜底：与实体名称做字符二元组相似度比较
        best_id, best_score = None, 0.0
        q = set(char_ngrams(text, 2))
        for eid, e in self.entities.items():
            score = text_similarity(text, e["name"])
            if score > best_score:
                best_id, best_score = eid, score
        return best_id if best_score >= 0.55 else None

    def degree(self, eid: str) -> int:
        return len(self.out.get(eid, [])) + len(self.in_edges.get(eid, []))

    def stats(self) -> dict:
        by_type = defaultdict(int)
        for e in self.entities.values():
            by_type[e["type"]] += 1
        by_rel = defaultdict(int)
        for t in self.triples:
            by_rel[t["relation"]] += 1
        return {
            "n_entities": len(self.entities),
            "n_relations": len(self.relations),
            "n_triples": len(self.triples),
            "entity_types": dict(by_type),
            "relation_counts": dict(by_rel),
            "avg_out_degree": round(
                sum(len(v) for v in self.out.values()) / max(1, len(self.entities)), 2
            ),
            "max_out_degree": max((len(v) for v in self.out.values()), default=0),
        }

    def search_entities(self, keyword: str, limit: int = 20) -> list[dict]:
        keyword = keyword.strip().lower()
        if not keyword:
            return [self.entities[eid] for eid in list(self.entities)[:limit]]
        scored = []
        for e in self.entities.values():
            name = e["name"].lower()
            if keyword in name:
                scored.append((0 if name.startswith(keyword) else 1, e))
            else:
                s = text_similarity(keyword, e["name"])
                if s > 0.35:
                    scored.append((2, e))
        scored.sort(key=lambda x: (x[0], x[1]["name"]))
        return [e for _, e in scored[:limit]]


class Question:
    """一道多跳问题的结构化表示。"""

    __slots__ = (
        "id", "text", "start", "hop", "answer_type", "gold_answer",
        "gold_path", "template",
    )

    def __init__(self, q: dict):
        self.id = q.get("id", "")
        self.text = q.get("question", "")
        self.start = q.get("start")
        self.hop = int(q.get("hop", 1))
        self.answer_type = q.get("answer_type", "entity")
        self.gold_answer = q.get("gold_answer")
        self.gold_path = q.get("gold_path", [])
        self.template = q.get("template", "")

    @classmethod
    def load_file(cls, path: str | Path) -> list["Question"]:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        items = data.get("questions", data) if isinstance(data, dict) else data
        return [cls(x) for x in items]

    def to_dict(self) -> dict:
        return {
            "id": self.id, "text": self.text, "start": self.start, "hop": self.hop,
            "answer_type": self.answer_type, "gold_answer": self.gold_answer,
            "gold_path": self.gold_path, "template": self.template,
        }
