# -*- coding: utf-8 -*-
"""多跳路径搜索：BFS、A*、MCTS 与遗传算法精炼。"""
from __future__ import annotations

import heapq
import itertools
import math
import random
from collections import deque
from dataclasses import dataclass, field
from typing import Callable

from .features import path_features, raw_path_score
from .graph import KnowledgeGraph
from .models import Path, SearchResult, SearchStats
from .semantic import SemanticScorer


def _rank(
    kg: KnowledgeGraph,
    question: str,
    semantic: SemanticScorer,
    paths: list[Path],
    answer_type: str,
    use_semantic: bool,
    top_k: int,
) -> list[Path]:
    scored = []
    seen = set()
    for p in paths:
        if p.key() in seen:
            continue
        seen.add(p.key())
        f = path_features(kg, question, semantic, p, answer_type, use_semantic)
        scored.append((raw_path_score(f), p))
    scored.sort(key=lambda x: -x[0])
    return [p for _, p in scored[:top_k]]


def bfs(
    kg: KnowledgeGraph,
    question: str,
    start: str,
    hops: int,
    answer_type: str,
    semantic: SemanticScorer,
    use_semantic: bool = True,
    max_paths: int = 60,
    max_expansions: int = 6000,
) -> SearchResult:
    """朴素广度优先搜索，枚举到指定跳数，按打分排序返回。"""
    stats = SearchStats(visited_entities={start})
    if start is None:
        return SearchResult([], stats, "BFS")
    queue = deque([Path([start], [], [])])
    goals: list[Path] = []
    expanded = 0
    while queue and expanded < max_expansions:
        path = queue.popleft()
        expanded += 1
        if path.depth == hops:
            if kg.etype(path.terminal) == answer_type:
                goals.append(path)
            continue
        for rid, tail, weight, _ in kg.neighbors(path.terminal):
            if tail in path.nodes:
                continue
            stats.visited_entities.add(tail)
            queue.append(path.extend(rid, tail, weight))
    stats.expanded = expanded
    stats.goals = len(goals)
    return SearchResult(
        _rank(kg, question, semantic, goals, answer_type, use_semantic, max_paths),
        stats,
        "BFS",
    )


def astar(
    kg: KnowledgeGraph,
    question: str,
    start: str,
    hops: int,
    answer_type: str,
    semantic: SemanticScorer,
    use_semantic: bool = True,
    max_expansions: int = 300,
    lam: float = 0.7,
    max_paths: int = 60,
) -> SearchResult:
    """A* 搜索。

    g 为已走路径的代价（关系置信度越低、语义概率越低，代价越大）；
    h 由剩余跳数、当前候选关系的最大语义概率组成。启发函数不是严格可采纳的，
    因此这里把它视为“语义引导的加权 A*”，用于在有限预算内寻找高质量路径。
    """
    stats = SearchStats(visited_entities={start})
    if start is None:
        return SearchResult([], stats, "A*")
    root = Path([start], [], [])
    counter = itertools.count()

    def heuristic(node: str, remaining: int, max_p: float) -> float:
        if remaining <= 0:
            return 0.0
        h_sem = remaining * (1.0 - max_p)
        h_dist = remaining * 0.1
        return lam * h_sem + (1.0 - lam) * h_dist

    start_cands = [r for r, _, _, _ in kg.neighbors(start)]
    start_scores = semantic.relation_scores(question, start_cands, use_semantic)
    start_max_p = max(start_scores.values()) if start_scores else 0.0
    heap = [(heuristic(start, hops, start_max_p), 0, next(counter), root, 0.0)]
    goals: list[Path] = []
    expanded = 0
    seen = set()

    while heap and expanded < max_expansions:
        f, depth, _, path, g = heapq.heappop(heap)
        if path.key() in seen:
            continue
        seen.add(path.key())
        expanded += 1
        node = path.terminal
        if depth == hops:
            if kg.etype(node) == answer_type:
                goals.append(path)
            continue
        cands = [r for r, _, _, _ in kg.neighbors(node)]
        scores = semantic.relation_scores(question, cands, use_semantic)
        if not scores:
            continue
        max_p = max(scores.values())
        for rid, tail, weight, _ in kg.neighbors(node):
            if tail in path.nodes:
                continue
            stats.visited_entities.add(tail)
            p = scores.get(rid, 1.0 / max(1, len(cands)))
            step_cost = -math.log(max(1e-6, weight))
            if use_semantic:
                step_cost += 0.6 * (1.0 - p)
            g2 = g + step_cost
            remaining = hops - depth - 1
            h2 = heuristic(tail, remaining, max_p)
            heapq.heappush(
                heap, (g2 + h2, depth + 1, next(counter), path.extend(rid, tail, weight), g2)
            )

    stats.expanded = expanded
    stats.goals = len(goals)
    return SearchResult(
        _rank(kg, question, semantic, goals, answer_type, use_semantic, max_paths),
        stats,
        "A*",
    )


@dataclass
class _MCTSNode:
    path: Path
    parent: "_MCTSNode | None" = None
    action: tuple[str, str, float] | None = None
    prior: float = 1.0
    visits: int = 0
    value: float = 0.0
    untried: list[tuple[str, str, float, float]] = field(default_factory=list)
    children: list["_MCTSNode"] = field(default_factory=list)

    @property
    def terminal(self) -> bool:
        return bool(self.path.relations) and self.path.depth == self.path_hops

    # 由函数外部设置，避免 dataclass 递归默认值
    path_hops: int = 3

    @property
    def q(self) -> float:
        return self.value / self.visits if self.visits else 0.0


def _mcts_actions(
    node: _MCTSNode,
    kg: KnowledgeGraph,
    question: str,
    semantic: SemanticScorer,
    use_semantic: bool,
) -> list[tuple[str, str, float, float]]:
    if node.path.depth >= node.path_hops:
        return []
    cands = [
        (rid, tail, weight)
        for rid, tail, weight, _ in kg.neighbors(node.path.terminal)
        if tail not in node.path.nodes
    ]
    if not cands:
        return []
    rel_ids = [c[0] for c in cands]
    scores = semantic.relation_scores(question, rel_ids, use_semantic)
    if use_semantic:
        raw = [max(1e-9, scores.get(rid, 1e-9)) * (0.5 + 0.5 * w) for rid, _, w in cands]
    else:
        raw = [1.0] * len(cands)
    z = sum(raw)
    return [
        (rid, tail, weight, r / z) for (rid, tail, weight), r in zip(cands, raw)
    ]


def mcts(
    kg: KnowledgeGraph,
    question: str,
    start: str,
    hops: int,
    answer_type: str,
    semantic: SemanticScorer,
    use_semantic: bool = True,
    simulations: int = 300,
    c: float = 1.4,
    max_paths: int = 60,
    seed: int = 0,
) -> SearchResult:
    """基于 PUCT 的蒙特卡洛树搜索。"""
    stats = SearchStats(visited_entities={start})
    if start is None:
        return SearchResult([], stats, "MCTS")
    rng = random.Random(seed)
    root = _MCTSNode(path=Path([start], [], []), path_hops=hops)
    root.untried = _mcts_actions(root, kg, question, semantic, use_semantic)
    all_nodes = [root]

    def best_child(node: _MCTSNode) -> _MCTSNode:
        def score(ch: _MCTSNode) -> float:
            return ch.q + c * ch.prior * math.sqrt(max(1, node.visits)) / (1 + ch.visits)

        return max(node.children, key=score)

    def select() -> _MCTSNode:
        node = root
        while True:
            if node.path.depth >= hops:
                return node
            if node.untried:
                return node
            if not node.children:
                return node
            node = best_child(node)

    def expand(node: _MCTSNode) -> _MCTSNode:
        if node.path.depth >= hops or not node.untried:
            return node
        rid, tail, weight, prior = node.untried.pop(0)
        child = _MCTSNode(
            path=node.path.extend(rid, tail, weight),
            parent=node,
            action=(rid, tail, weight),
            prior=prior,
            path_hops=hops,
        )
        child.untried = _mcts_actions(child, kg, question, semantic, use_semantic)
        node.children.append(child)
        all_nodes.append(child)
        stats.visited_entities.add(tail)
        return child

    def rollout(node: _MCTSNode) -> float:
        path = node.path
        while path.depth < hops:
            actions = _mcts_actions(
                _MCTSNode(path=path, path_hops=hops), kg, question, semantic, use_semantic
            )
            if not actions:
                break
            # 语义先验越强越倾向于贪心，保留一定随机性以便探索
            if use_semantic:
                r = rng.random()
                if r < 0.75:
                    rid, tail, weight, _ = max(actions, key=lambda x: x[3])
                else:
                    rid, tail, weight, _ = rng.choices(
                        actions, weights=[a[3] for a in actions], k=1
                    )[0]
            else:
                rid, tail, weight, _ = rng.choice(actions)
            path = path.extend(rid, tail, weight)
            stats.visited_entities.add(tail)
        if path.depth == hops and kg.etype(path.terminal) == answer_type:
            sem = semantic.path_scores(question, kg, path.nodes, path.relations, use_semantic)
            avg_conf = sum(e[3] for e in path.edges) / max(1, len(path.edges))
            return 0.7 + 0.2 * sem["semantic_mean"] + 0.1 * avg_conf
        return 0.0

    for _ in range(simulations):
        leaf = select()
        if leaf.path.depth < hops and leaf.untried:
            leaf = expand(leaf)
        reward = rollout(leaf)
        node = leaf
        while node is not None:
            node.visits += 1
            node.value += reward
            node = node.parent

    goals = [
        n.path for n in all_nodes
        if n.path.depth == hops and kg.etype(n.path.terminal) == answer_type
    ]
    stats.expanded = len(all_nodes) - 1
    stats.goals = len(goals)
    stats.evaluations = simulations
    # 先按访问次数与均值排序，再交给统一打分
    goals.sort(key=lambda p: -sum(1 for n in all_nodes if n.path.key() == p.key()))
    return SearchResult(
        _rank(kg, question, semantic, goals, answer_type, use_semantic, max_paths),
        stats,
        "MCTS",
    )


# ---------------- 遗传算法 ----------------

def _decode(
    kg: KnowledgeGraph, start: str, chromosome: tuple[str, ...]
) -> Path | None:
    cur = start
    nodes = [start]
    rels = []
    edges = []
    for rid in chromosome:
        candidates = [x for x in kg.neighbors(cur) if x[0] == rid]
        if not candidates:
            return None
        # 同一关系有多个尾实体时，取置信度最高的一条
        r, tail, weight, _ = max(candidates, key=lambda x: x[2])
        if tail in nodes:
            return None
        rels.append(rid)
        nodes.append(tail)
        edges.append((cur, rid, tail, weight))
        cur = tail
    return Path(nodes, rels, edges)


def _random_path(
    kg: KnowledgeGraph,
    start: str,
    hops: int,
    semantic: SemanticScorer,
    question: str,
    use_semantic: bool,
    rng: random.Random,
) -> Path | None:
    cur = start
    nodes = [start]
    rels = []
    edges = []
    for _ in range(hops):
        cands = [
            x for x in kg.neighbors(cur) if x[1] not in nodes
        ]
        if not cands:
            return None
        rel_ids = [x[0] for x in cands]
        scores = semantic.relation_scores(question, rel_ids, use_semantic)
        weights = [max(1e-6, scores.get(rid, 1.0 / len(cands))) for rid, _, _, _ in cands]
        rid, tail, weight, _ = rng.choices(cands, weights=weights, k=1)[0]
        rels.append(rid)
        nodes.append(tail)
        edges.append((cur, rid, tail, weight))
        cur = tail
    return Path(nodes, rels, edges)


def _repair(
    kg: KnowledgeGraph,
    start: str,
    chromosome: tuple[str, ...],
    hops: int,
    semantic: SemanticScorer,
    question: str,
    use_semantic: bool,
    rng: random.Random,
) -> tuple[str, ...]:
    cur = start
    nodes = [start]
    out: list[str] = []
    for i in range(hops):
        rid = chromosome[i] if i < len(chromosome) else None
        candidates = [x for x in kg.neighbors(cur) if x[1] not in nodes]
        if not candidates:
            return tuple(out)
        if rid and any(x[0] == rid for x in candidates):
            chosen = max([x for x in candidates if x[0] == rid], key=lambda x: x[2])
        else:
            rel_ids = [x[0] for x in candidates]
            scores = semantic.relation_scores(question, rel_ids, use_semantic)
            weights = [max(1e-6, scores.get(x[0], 1.0 / len(candidates))) for x in candidates]
            chosen = rng.choices(candidates, weights=weights, k=1)[0]
        rid2, tail, _, _ = chosen
        out.append(rid2)
        nodes.append(tail)
        cur = tail
    return tuple(out)


def genetic_refine(
    kg: KnowledgeGraph,
    question: str,
    start: str,
    hops: int,
    answer_type: str,
    semantic: SemanticScorer,
    candidates: list[Path],
    use_semantic: bool = True,
    population_size: int = 20,
    generations: int = 12,
    max_paths: int = 40,
    seed: int = 0,
    fitness_fn: Callable[[Path], float] | None = None,
) -> SearchResult:
    """在候选路径集合上进行种群级重组。

    染色体为关系序列；由于起点固定，关系序列可以唯一解码为一条路径（同一关系
    有多个尾实体时取置信度最高者）。交叉、变异后若解码失败，则按语义先验修复。
    """
    stats = SearchStats(visited_entities={start})
    if start is None:
        return SearchResult([], stats, "GA")
    rng = random.Random(seed)
    rels = [r for r, _, _, _ in kg.neighbors(start)]
    if not rels:
        return SearchResult([], stats, "GA")

    def evaluate(chrom: tuple[str, ...]) -> tuple[tuple[str, ...], Path | None, float]:
        path = _decode(kg, start, chrom)
        if path is None:
            chrom = _repair(kg, start, chrom, hops, semantic, question, use_semantic, rng)
            path = _decode(kg, start, chrom)
        if path is None or path.depth != hops:
            return chrom, None, -1.0
        stats.visited_entities.update(path.nodes)
        stats.evaluations += 1
        if fitness_fn is not None:
            fit = fitness_fn(path)
        else:
            f = path_features(kg, question, semantic, path, answer_type, use_semantic)
            fit = raw_path_score(f)
        if kg.etype(path.terminal) != answer_type:
            fit -= 0.5
        return chrom, path, fit

    # 初始种群：已有候选 + 随机路径
    initial = []
    for p in candidates:
        if p.depth == hops:
            initial.append(p.relation_tuple)
    while len(initial) < population_size and len(initial) < 200:
        rp = _random_path(kg, start, hops, semantic, question, use_semantic, rng)
        if rp is not None:
            initial.append(rp.relation_tuple)
    if not initial:
        return SearchResult([], stats, "GA")
    initial = list(dict.fromkeys(initial))[:population_size]

    population = []
    for chrom in initial:
        population.append(evaluate(chrom))

    for _ in range(generations):
        population.sort(key=lambda x: -x[2])
        elites = population[:2]
        new_pop = elites[:]
        while len(new_pop) < population_size:
            # 锦标赛选择
            a = max(rng.sample(population, min(3, len(population))), key=lambda x: x[2])[0]
            b = max(rng.sample(population, min(3, len(population))), key=lambda x: x[2])[0]
            if len(a) == hops and len(b) == hops and hops > 1 and rng.random() < 0.8:
                point = rng.randrange(1, hops)
                child = a[:point] + b[point:]
            else:
                child = a
            # 变异
            if rng.random() < 0.35:
                child = _repair(
                    kg, start, child, hops, semantic, question, use_semantic, rng
                )
                if child:
                    idx = rng.randrange(len(child))
                    prefix = child[:idx]
                    # 先按前缀走到变异位置
                    tmp = _decode(kg, start, prefix)
                    if tmp is not None:
                        cands = [
                            x for x in kg.neighbors(tmp.terminal) if x[1] not in tmp.nodes
                        ]
                        if cands:
                            rel_ids = [x[0] for x in cands]
                            scores = semantic.relation_scores(question, rel_ids, use_semantic)
                            weights = [
                                max(1e-6, scores.get(x[0], 1.0 / len(cands))) for x in cands
                            ]
                            chosen = rng.choices(cands, weights=weights, k=1)[0][0]
                            child = prefix + (chosen,) + child[idx + 1:]
            child = _repair(
                kg, start, child, hops, semantic, question, use_semantic, rng
            )
            new_pop.append(evaluate(child))
        population = new_pop

    population.sort(key=lambda x: -x[2])
    paths = [p for _, p, fit in population if p is not None and fit >= 0]
    # 去重并保留原顺序
    uniq = []
    seen = set()
    for p in paths:
        if p.key() not in seen:
            seen.add(p.key())
            uniq.append(p)
    stats.goals = sum(1 for p in uniq if kg.etype(p.terminal) == answer_type)
    return SearchResult(uniq[:max_paths], stats, "GA")
