# -*- coding: utf-8 -*-
"""证据语料、检索与对比式证据校验。"""
from __future__ import annotations

import random
from collections import defaultdict

from .graph import KnowledgeGraph
from .models import Path
from .textutil import TfidfIndex


def _passage_text(kg: KnowledgeGraph, head: str, rel: str, tail: str) -> str:
    return f"{kg.name(head)}的{kg.relation_name(rel)}是{kg.name(tail)}。"


class EvidenceCorpus:
    def __init__(
        self,
        kg: KnowledgeGraph,
        noise_ratio: float = 0.0,
        seed: int = 0,
    ):
        self.kg = kg
        self.passages: list[dict] = []
        self.clean_map: dict[tuple[str, str, str], dict] = {}
        self.by_head_rel: dict[tuple[str, str], list[dict]] = defaultdict(list)
        rng = random.Random(seed)
        by_type = defaultdict(list)
        for e in kg.entities.values():
            by_type[e["type"]].append(e["id"])

        for t in kg.triples:
            h, r, tail = t["head"], t["relation"], t["tail"]
            p = {
                "id": len(self.passages),
                "text": _passage_text(kg, h, r, tail),
                "head": h, "relation": r, "tail": tail,
                "source": "clean", "valid": True,
            }
            self.passages.append(p)
            self.clean_map[(h, r, tail)] = p
            self.by_head_rel[(h, r)].append(p)

        if noise_ratio > 0:
            for t in list(kg.triples):
                if rng.random() >= noise_ratio:
                    continue
                h, r, tail = t["head"], t["relation"], t["tail"]
                same_type = [x for x in by_type[kg.etype(tail)] if x != tail]
                if not same_type:
                    continue
                # 构造与真实三元组同头同关系、但尾实体错误的“似是而非”证据
                wrong = rng.choice(same_type)
                if kg.has_triple(h, r, wrong):
                    continue
                p = {
                    "id": len(self.passages),
                    "text": _passage_text(kg, h, r, wrong),
                    "head": h, "relation": r, "tail": wrong,
                    "source": "noisy", "valid": False,
                }
                self.passages.append(p)
                self.by_head_rel[(h, r)].append(p)

        self.index = TfidfIndex([p["text"] for p in self.passages])
        self.n_clean = sum(1 for p in self.passages if p["source"] == "clean")
        self.n_noisy = len(self.passages) - self.n_clean
        self._score_cache: dict[str, list[float]] = {}

    def _scores(self, question: str) -> list[float]:
        if question not in self._score_cache:
            self._score_cache[question] = self.index.scores(question)
        return self._score_cache[question]

    def _score_passages(self, question: str, passages: list[dict]) -> list[tuple[dict, float]]:
        if not passages:
            return []
        scores = self._scores(question)
        return [(p, scores[p["id"]]) for p in passages]

    def retrieve(self, question: str, top_k: int = 8) -> list[tuple[dict, float]]:
        out = []
        for idx, score in self.index.search(question, top_k=top_k):
            out.append((self.passages[idx], score))
        return out

    def retrieve_for_entity(
        self, question: str, entity: str, top_k: int = 8
    ) -> list[tuple[dict, float]]:
        # 只考虑以当前实体为头部的证据
        passages = [
            p for p in self.passages if p["head"] == entity
        ]
        scored = self._score_passages(question, passages)
        scored.sort(key=lambda x: -x[1])
        return scored[:top_k]

    def passage_for_triple(
        self, question: str, head: str, relation: str, tail: str
    ) -> tuple[dict | None, float]:
        p = self.clean_map.get((head, relation, tail))
        if p is None:
            return None, 0.0
        score = self._scores(question)[p["id"]]
        return p, score

    def verify(self, passage: dict) -> bool:
        return self.kg.has_triple(
            passage["head"], passage["relation"], passage["tail"]
        )

    def evidence_for_path(
        self, question: str, path: Path, use_contrastive: bool = True
    ) -> dict:
        scores = self._scores(question)
        pos = []
        for h, r, t in path.triples:
            p = self.clean_map.get((h, r, t))
            pos.append(scores[p["id"]] if p else 0.0)
        pos_mean = sum(pos) / max(1, len(pos))
        pos_min = min(pos) if pos else 0.0
        neg_max = 0.0
        if use_contrastive:
            for h, r, t in path.triples:
                for p in self.by_head_rel.get((h, r), []):
                    if (p["head"], p["relation"], p["tail"]) == (h, r, t):
                        continue
                    neg_max = max(neg_max, scores[p["id"]])
        contrast = pos_mean - neg_max if use_contrastive else pos_mean
        return {
            "evidence_mean": pos_mean,
            "evidence_min": pos_min,
            "contrastive": contrast,
            "negative_max": neg_max,
        }

    def best_valid_evidence(
        self, question: str, path: Path, top_k: int = 3
    ) -> list[dict]:
        """返回与路径三元组匹配、且通过图谱校验的证据。"""
        out = []
        for h, r, t in path.triples:
            p = self.clean_map.get((h, r, t))
            if p is None:
                continue
            score = self._scores(question)[p["id"]]
            out.append({**p, "score": score})
        out.sort(key=lambda x: -x["score"])
        return out[:top_k]
