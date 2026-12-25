# -*- coding: utf-8 -*-
"""搜索过程中使用的基础数据结构。"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Path:
    nodes: list[str]
    relations: list[str]
    edges: list[tuple[str, str, str, float]] = field(default_factory=list)
    evidence: list = field(default_factory=list)

    @property
    def terminal(self) -> str:
        return self.nodes[-1]

    @property
    def depth(self) -> int:
        return len(self.relations)

    @property
    def triples(self) -> list[tuple[str, str, str]]:
        return [(h, r, t) for h, r, t, _ in self.edges]

    @property
    def relation_tuple(self) -> tuple[str, ...]:
        return tuple(self.relations)

    def key(self) -> tuple:
        return tuple(self.nodes), tuple(self.relations)

    def extend(self, relation: str, tail: str, weight: float, evidence=None) -> "Path":
        return Path(
            nodes=self.nodes + [tail],
            relations=self.relations + [relation],
            edges=self.edges + [(self.terminal, relation, tail, float(weight))],
            evidence=(list(self.evidence) + [evidence]) if evidence is not None else list(self.evidence),
        )

    def copy(self) -> "Path":
        return Path(list(self.nodes), list(self.relations), list(self.edges), list(self.evidence))


@dataclass
class SearchStats:
    visited_entities: set[str] = field(default_factory=set)
    expanded: int = 0
    goals: int = 0
    evaluations: int = 0

    def merge(self, other: "SearchStats") -> "SearchStats":
        self.visited_entities.update(other.visited_entities)
        self.expanded += other.expanded
        self.goals += other.goals
        self.evaluations += other.evaluations
        return self


@dataclass
class SearchResult:
    paths: list[Path]
    stats: SearchStats
    name: str = ""
