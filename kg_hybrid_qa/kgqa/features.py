# -*- coding: utf-8 -*-
"""路径特征与未校准打分。"""
from __future__ import annotations

import math
from collections import Counter

from .graph import KnowledgeGraph
from .models import Path
from .semantic import SemanticScorer


def degree_norm(kg: KnowledgeGraph, eid: str, max_out: int) -> float:
    out = len(kg.out.get(eid, []))
    return math.log(1 + out) / math.log(1 + max(1, max_out))


def path_features(
    kg: KnowledgeGraph,
    question: str,
    semantic: SemanticScorer,
    path: Path,
    answer_type: str,
    use_semantic: bool = True,
) -> dict:
    sem = semantic.path_scores(
        question, kg, path.nodes, path.relations, use_semantic=use_semantic
    )
    weights = [e[3] for e in path.edges]
    counts = Counter(t["relation"] for t in kg.triples)
    total = max(1, len(kg.triples))
    rel_rarity = (
        sum(1.0 - counts.get(r, 0) / total for r in path.relations) / max(1, len(path.relations))
    )
    return {
        "semantic_mean": sem["semantic_mean"],
        "semantic_min": sem["semantic_min"],
        "semantic_geo": sem["semantic_geo"],
        "avg_conf": sum(weights) / max(1, len(weights)),
        "conf_min": min(weights) if weights else 0.0,
        "length_norm": len(path.relations) / 3.0,
        "start_degree_norm": degree_norm(kg, path.nodes[0], kg.max_out_degree),
        "avg_degree_norm": sum(
            degree_norm(kg, n, kg.max_out_degree) for n in path.nodes
        ) / max(1, len(path.nodes)),
        "terminal_degree_norm": degree_norm(kg, path.terminal, kg.max_out_degree),
        "type_match": 1.0 if kg.etype(path.terminal) == answer_type else 0.0,
        "relation_rarity": rel_rarity,
    }


def raw_path_score(f: dict) -> float:
    """未校准的综合打分，用于搜索内部排序与对比实验中的原始置信度。"""
    return (
        0.45 * f["semantic_mean"]
        + 0.15 * f["semantic_min"]
        + 0.20 * f["avg_conf"]
        + 0.10 * f["type_match"]
        + 0.10 * (1.0 - f["avg_degree_norm"])
    )
