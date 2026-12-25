# -*- coding: utf-8 -*-
"""语义引导模块。

课程环境不一定有可用的大模型 API，因此这里提供一个与 LLM 输出形式一致的
离线语义先验：用字符 n-gram TF-IDF 计算问题与候选关系的相关性，再经 softmax
得到候选关系分布。若配置了 KGQA_LLM_ENDPOINT，可在 llm.py 中替换为真实模型。
"""
from __future__ import annotations

import math
from collections import Counter
from typing import Iterable

from .graph import KnowledgeGraph
from .textutil import TfidfIndex


def _softmax(logits: dict[str, float], temperature: float = 0.7) -> dict[str, float]:
    if not logits:
        return {}
    m = max(logits.values())
    exps = {k: math.exp((v - m) / temperature) for k, v in logits.items()}
    z = sum(exps.values())
    return {k: v / z for k, v in exps.items()}


class SemanticScorer:
    def __init__(self, kg: KnowledgeGraph):
        self.kg = kg
        self.relation_ids = list(kg.relations)
        docs = []
        for rid in self.relation_ids:
            r = kg.relations[rid]
            text = " ".join([r["name"]] + list(r.get("aliases", [])) + [r.get("description", "")])
            docs.append(text)
        self.index = TfidfIndex(docs)
        self._rel_scores_cache: dict[str, dict[str, float]] = {}
        total = max(1, len(kg.triples))
        self.relation_prior = {
            rid: math.log(1 + sum(1 for t in kg.triples if t["relation"] == rid)) / total
            for rid in self.relation_ids
        }
        self._score_cache: dict[tuple[str, tuple[str, ...], bool], dict[str, float]] = {}

    def _base_scores(self, question: str) -> dict[str, float]:
        if question in self._rel_scores_cache:
            return self._rel_scores_cache[question]
        sims = self.index.scores(question)
        scored = {}
        for rid, sim in zip(self.relation_ids, sims):
            r = self.kg.relations[rid]
            bonus = 0.0
            if r["name"] in question:
                bonus += 0.30
            for alias in r.get("aliases", []):
                if alias and alias in question:
                    # 更长的别名优先，缓解“研究领域”包含于“主研究领域”的歧义
                    bonus += 0.02 * len(alias)
            scored[rid] = sim * 2.5 + bonus + self.relation_prior.get(rid, 0.0) * 0.1
        self._rel_scores_cache[question] = scored
        return scored

    def relation_scores(
        self,
        question: str,
        candidate_ids: Iterable[str],
        use_semantic: bool = True,
    ) -> dict[str, float]:
        ids = tuple(sorted(set(candidate_ids)))
        if not ids:
            return {}
        if len(ids) == 1:
            return {ids[0]: 1.0}
        key = (question, ids, use_semantic)
        if key in self._score_cache:
            return self._score_cache[key]
        if not use_semantic:
            p = {rid: 1.0 / len(ids) for rid in ids}
        else:
            base = self._base_scores(question)
            logits = {rid: base.get(rid, 0.0) for rid in ids}
            p = _softmax(logits, temperature=0.45)
        self._score_cache[key] = p
        return p

    def path_scores(
        self,
        question: str,
        kg: KnowledgeGraph,
        nodes: list[str],
        relations: list[str],
        use_semantic: bool = True,
    ) -> dict:
        """计算一条路径的语义分数：平均概率、最小概率与几何平均。"""
        probs = []
        for i, rid in enumerate(relations):
            node = nodes[i]
            cand = [r for r, _, _, _ in kg.neighbors(node)]
            if rid not in cand:
                return {"semantic_mean": 0.0, "semantic_min": 0.0, "semantic_geo": 0.0}
            p = self.relation_scores(question, cand, use_semantic=use_semantic)
            probs.append(max(1e-9, p.get(rid, 1e-9)))
        if not probs:
            return {"semantic_mean": 1.0, "semantic_min": 1.0, "semantic_geo": 1.0}
        mean = sum(probs) / len(probs)
        return {
            "semantic_mean": mean,
            "semantic_min": min(probs),
            "semantic_geo": math.exp(sum(math.log(p) for p in probs) / len(probs)),
        }
