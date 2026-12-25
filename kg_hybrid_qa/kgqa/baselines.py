# -*- coding: utf-8 -*-
"""检索增强基线：在证据语料上做束搜索，作为“LLM+RAG”的轻量模拟。"""
from __future__ import annotations

from .graph import KnowledgeGraph
from .models import Path, SearchResult, SearchStats
from .retrieval import EvidenceCorpus
from .semantic import SemanticScorer


def rag_beam(
    kg: KnowledgeGraph,
    question: str,
    start: str,
    hops: int,
    answer_type: str,
    semantic: SemanticScorer,
    corpus: EvidenceCorpus,
    use_semantic: bool = True,
    beam_width: int = 3,
    top_k: int = 6,
    max_paths: int = 20,
) -> SearchResult:
    """逐跳检索证据并使用束搜索拼接多跳路径。

    与图搜索不同，该基线直接以语料中的段落为动作来源，因此可能采纳与图谱
    不一致的噪声证据；这正是后续“错误证据采纳率”要度量的现象。
    """
    stats = SearchStats(visited_entities={start})
    if start is None:
        return SearchResult([], stats, "RAG")
    beam: list[tuple[float, Path]] = [(0.0, Path([start], [], []))]
    for step in range(hops):
        candidates: list[tuple[float, Path]] = []
        for parent_score, path in beam:
            entity = path.terminal
            passages = corpus.retrieve_for_entity(question, entity, top_k=top_k)
            if not passages:
                continue
            rel_ids = [p["relation"] for p, _ in passages]
            rel_scores = semantic.relation_scores(question, rel_ids, use_semantic)
            for passage, sim in passages:
                tail = passage["tail"]
                if tail in path.nodes:
                    continue
                rel = passage["relation"]
                score = parent_score + 0.75 * sim + 0.25 * rel_scores.get(rel, 0.0)
                if step == hops - 1:
                    score += 0.12 if kg.etype(tail) == answer_type else -0.12
                ev = {**passage, "score": sim}
                child = path.extend(rel, tail, max(0.05, sim), evidence=ev)
                candidates.append((score, child))
                stats.visited_entities.add(tail)
                stats.expanded += 1
        if not candidates:
            beam = []
            break
        best: dict[tuple, tuple[float, Path]] = {}
        for score, path in candidates:
            key = path.key()
            if key not in best or score > best[key][0]:
                best[key] = (score, path)
        beam = sorted(best.values(), key=lambda x: -x[0])[:beam_width]
    goals = [(s, p) for s, p in beam if kg.etype(p.terminal) == answer_type]
    if not goals:
        goals = beam
    goals.sort(key=lambda x: -x[0])
    stats.goals = sum(1 for _, p in goals if kg.etype(p.terminal) == answer_type)
    paths = [p for _, p in goals[:max_paths]]
    return SearchResult(paths, stats, "RAG")
