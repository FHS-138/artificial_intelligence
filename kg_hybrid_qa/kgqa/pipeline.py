# -*- coding: utf-8 -*-
"""混合推理主流程：问题理解、候选生成、校准排序与证据校验。"""
from __future__ import annotations

import time
from dataclasses import dataclass

from .baselines import rag_beam
from .calibration import FEATURE_NAMES, extract_features
from .features import raw_path_score
from .graph import KnowledgeGraph
from .models import Path, SearchResult, SearchStats
from .nlu import analyze_question
from .retrieval import EvidenceCorpus
from .search import astar, bfs, genetic_refine, mcts
from .semantic import SemanticScorer


@dataclass
class ReasonerConfig:
    astar_budget: int = 120
    mcts_simulations: int = 80
    ga_population: int = 16
    ga_generations: int = 10
    max_candidates: int = 50
    fallback_bfs_budget: int = 1500
    rag_beam_width: int = 3
    rag_top_k: int = 6


class HybridReasoner:
    def __init__(
        self,
        kg: KnowledgeGraph,
        semantic: SemanticScorer | None = None,
        corpus: EvidenceCorpus | None = None,
        calibrator=None,
        config: ReasonerConfig | None = None,
        confidence_scaler=None,
    ):
        self.kg = kg
        self.semantic = semantic or SemanticScorer(kg)
        self.corpus = corpus
        self.calibrator = calibrator
        self.confidence_scaler = confidence_scaler
        self.config = config or ReasonerConfig()

    # ---------- 特征与排序 ----------
    def _features(self, question, path, answer_type, use_semantic, use_contrastive):
        return extract_features(
            self.kg, question, self.semantic, path, answer_type,
            corpus=self.corpus, use_semantic=use_semantic,
            use_contrastive=use_contrastive,
        )

    def _rank(
        self,
        question: str,
        paths: list[Path],
        answer_type: str,
        use_semantic: bool,
        use_contrastive: bool,
        use_calibration: bool,
    ) -> list[dict]:
        rows = []
        for p in paths:
            feats = self._features(question, p, answer_type, use_semantic, use_contrastive)
            fd = dict(zip(FEATURE_NAMES, feats))
            raw = raw_path_score({
                "semantic_mean": fd["semantic_mean"],
                "semantic_min": fd["semantic_min"],
                "avg_conf": fd["avg_conf"],
                "type_match": fd["type_match"],
                "avg_degree_norm": fd["avg_degree_norm"],
            })
            if use_calibration and self.calibrator is not None:
                conf = float(self.calibrator.predict_proba([feats])[0])
            else:
                conf = max(0.0, min(1.0, raw))
            rows.append({
                "path": p, "features": feats, "raw": raw, "confidence": conf,
            })
        rows.sort(key=lambda x: -x["confidence"])
        return rows

    # ---------- 证据 ----------
    def _evidence(
        self, question: str, path: Path, use_verification: bool, is_rag: bool
    ) -> tuple[list[dict], dict | None, bool]:
        if self.corpus is None:
            return [], None, False
        if is_rag:
            raw = list(path.evidence)
            if use_verification:
                evidence = [
                    e for e in raw
                    if self.kg.has_triple(e["head"], e["relation"], e["tail"])
                ]
                if not evidence:
                    evidence = self.corpus.best_valid_evidence(question, path, top_k=3)
            else:
                evidence = raw
            adopted = evidence[-1] if evidence else None
        else:
            if use_verification:
                evidence = self.corpus.best_valid_evidence(question, path, top_k=3)
                adopted = evidence[0] if evidence else None
            else:
                retrieved = self.corpus.retrieve(question, top_k=3)
                evidence = [p for p, _ in retrieved]
                adopted = evidence[0] if evidence else None
        invalid = False
        if adopted is not None:
            invalid = not self.kg.has_triple(
                adopted["head"], adopted["relation"], adopted["tail"]
            )
        return evidence, adopted, invalid

    # ---------- 候选生成 ----------
    def _generate_candidates(
        self,
        question: str,
        start: str,
        hops: int,
        answer_type: str,
        use_semantic: bool,
        use_ga: bool,
        seed: int,
        use_calibration_for_ga: bool,
        use_contrastive: bool = True,
    ) -> tuple[list[Path], SearchStats, dict]:
        cfg = self.config
        a = astar(
            self.kg, question, start, hops, answer_type, self.semantic,
            use_semantic=use_semantic, max_expansions=cfg.astar_budget,
        )
        m = mcts(
            self.kg, question, start, hops, answer_type, self.semantic,
            use_semantic=use_semantic, simulations=cfg.mcts_simulations, seed=seed,
        )
        stats = SearchStats()
        stats.merge(a.stats).merge(m.stats)
        pool = a.paths + m.paths
        info = {
            "astar_expanded": a.stats.expanded,
            "mcts_expanded": m.stats.expanded,
            "astar_goals": len(a.paths),
            "mcts_goals": len(m.paths),
        }
        if use_ga:
            fitness_fn = None
            if use_calibration_for_ga and self.calibrator is not None:
                def fitness_fn(p: Path) -> float:
                    feats = self._features(question, p, answer_type, use_semantic, use_contrastive)
                    return float(self.calibrator.predict_proba([feats])[0])

            g = genetic_refine(
                self.kg, question, start, hops, answer_type, self.semantic,
                candidates=pool, use_semantic=use_semantic,
                population_size=cfg.ga_population, generations=cfg.ga_generations,
                seed=seed + 17, fitness_fn=fitness_fn,
            )
            stats.merge(g.stats)
            pool = pool + g.paths
            info["ga_expanded"] = g.stats.expanded
            info["ga_paths"] = len(g.paths)
        # 去重
        uniq = []
        seen = set()
        for p in pool:
            k = p.key()
            if k in seen:
                continue
            seen.add(k)
            uniq.append(p)
        info["pool"] = len(uniq)
        return uniq[: cfg.max_candidates], stats, info

    def _relation_sentence(self, h: str, r: str, t: str) -> str:
        rel = self.kg.relation_name(r)
        hn, tn = self.kg.name(h), self.kg.name(t)
        if self.kg.etype(h) == "paper":
            hn = f"论文《{hn}》"
        if rel in ("就职于", "曾就职于", "位于", "发表于"):
            return f"{hn}{rel}{tn}"
        if rel in ("主研究领域", "导师", "第一作者", "作者", "合作者"):
            return f"{hn}的{rel}是{tn}"
        if rel == "研究领域":
            return f"{hn}的研究领域包括{tn}"
        if rel == "涉及主题":
            return f"{hn}涉及的主题包括{tn}"
        return f"{hn}的{rel}是{tn}"

    # ---------- 对外接口 ----------
    def answer(
        self,
        question: str,
        method: str = "hybrid",
        use_semantic: bool = True,
        use_ga: bool = True,
        use_calibration: bool = True,
        use_contrastive: bool = True,
        use_verification: bool = True,
        fallback_start: str | None = None,
        seed: int = 0,
    ) -> dict:
        t0 = time.perf_counter()
        analysis = analyze_question(self.kg, question, fallback_start=fallback_start)
        if analysis.start is None:
            return {
                "ok": False, "error": "未识别到起始实体",
                "method": method, "question": question,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            }
        start, hops, answer_type = analysis.start, analysis.hops, analysis.answer_type
        stats = SearchStats(visited_entities={start})
        info: dict = {}
        is_rag = method == "rag"

        if method == "bfs":
            res = bfs(self.kg, question, start, hops, answer_type, self.semantic,
                      use_semantic=use_semantic)
            paths, stats = res.paths, res.stats
        elif method == "astar":
            res = astar(self.kg, question, start, hops, answer_type, self.semantic,
                        use_semantic=use_semantic, max_expansions=self.config.astar_budget)
            paths, stats = res.paths, res.stats
        elif method == "mcts":
            res = mcts(self.kg, question, start, hops, answer_type, self.semantic,
                       use_semantic=use_semantic, simulations=self.config.mcts_simulations,
                       seed=seed)
            paths, stats = res.paths, res.stats
        elif method == "rag":
            if self.corpus is None:
                return {"ok": False, "error": "RAG 需要证据语料", "method": method}
            res = rag_beam(
                self.kg, question, start, hops, answer_type, self.semantic, self.corpus,
                use_semantic=use_semantic, beam_width=self.config.rag_beam_width,
                top_k=self.config.rag_top_k,
            )
            paths, stats = res.paths, res.stats
        elif method == "hybrid":
            paths, stats, info = self._generate_candidates(
                question, start, hops, answer_type, use_semantic, use_ga, seed,
                use_calibration_for_ga=(use_calibration and self.calibrator is not None),
                use_contrastive=use_contrastive,
            )
            # 搜索预算过小或语义先验失效时的兜底，保证系统可用
            if not paths:
                fb = bfs(
                    self.kg, question, start, hops, answer_type, self.semantic,
                    use_semantic=use_semantic, max_expansions=self.config.fallback_bfs_budget,
                )
                paths = fb.paths
                stats.merge(fb.stats)
                info["fallback_bfs"] = True
        else:
            return {"ok": False, "error": f"未知方法: {method}", "method": method}

        if not paths:
            return {
                "ok": False, "error": "未找到满足约束的路径",
                "method": method, "question": question,
                "analysis": {
                    "start": self.kg.name(start), "hops": hops,
                    "answer_type": answer_type,
                    "link_fallback": analysis.link_fallback,
                },
                "search": {
                    "visited_entities": len(stats.visited_entities),
                    "expanded": stats.expanded,
                    "evaluations": stats.evaluations,
                    **info,
                },
                "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            }

        if method == "rag":
            # 保持束搜索的原始顺序，置信度取路径上证据段落相似度的均值
            ranked = []
            for p in paths:
                conf = (
                    sum(float(e.get("score", 0.0)) for e in p.evidence) / len(p.evidence)
                    if p.evidence else 0.0
                )
                ranked.append({"path": p, "features": [], "raw": conf, "confidence": conf})
        else:
            ranked = self._rank(
                question, paths, answer_type, use_semantic, use_contrastive,
                use_calibration=(use_calibration and method == "hybrid" and self.calibrator is not None),
            )
        best = ranked[0]
        path: Path = best["path"]
        final_confidence = float(best["confidence"])
        if (
            method == "hybrid" and use_calibration
            and self.confidence_scaler is not None
        ):
            final_confidence = float(self.confidence_scaler.transform(final_confidence))
        evidence, adopted, invalid = self._evidence(
            question, path, use_verification=use_verification, is_rag=is_rag
        )

        def triple_dict(h, r, t, w=None):
            d = {
                "head": h, "head_name": self.kg.name(h),
                "relation": r, "relation_name": self.kg.relation_name(r),
                "tail": t, "tail_name": self.kg.name(t),
            }
            if w is not None:
                d["weight"] = round(float(w), 3)
            return d

        path_out = [
            triple_dict(h, r, t, w) for h, r, t, w in path.edges
        ]
        explanation = "；".join(
            self._relation_sentence(h, r, t) for h, r, t in path.triples
        ) + "。"
        evidence_out = []
        for e in evidence:
            evidence_out.append({
                "text": e["text"], "head_name": self.kg.name(e["head"]),
                "relation_name": self.kg.relation_name(e["relation"]),
                "tail_name": self.kg.name(e["tail"]),
                "score": round(float(e.get("score", 0.0)), 4),
                "valid": self.kg.has_triple(e["head"], e["relation"], e["tail"]),
                "source": e.get("source", "clean"),
            })
        invalid_evidence = invalid
        if is_rag:
            # RAG 的答案由检索段落逐步拼接，只要链路上出现与图谱不一致的三元组，
            # 就视为采纳了错误证据；这与最终解释段落是否被过滤无关。
            invalid_evidence = any(
                not self.kg.has_triple(e["head"], e["relation"], e["tail"])
                for e in path.evidence
            )

        return {
            "ok": True,
            "method": method,
            "question": question,
            "answer": self.kg.name(path.terminal),
            "answer_id": path.terminal,
            "answer_type": answer_type,
            "confidence": round(final_confidence, 4),
            "path": path_out,
            "explanation": explanation,
            "evidence": evidence_out,
            "adopted_evidence": {
                "text": adopted["text"],
                "valid": self.kg.has_triple(
                    adopted["head"], adopted["relation"], adopted["tail"]
                ),
            } if adopted else None,
            "invalid_evidence": bool(invalid_evidence),
            "analysis": {
                "start_id": start, "start": self.kg.name(start),
                "hops": hops, "answer_type": answer_type,
                "relation_cues": [c for c, _ in analysis.relation_cues],
                "link_fallback": analysis.link_fallback,
            },
            "search": {
                "visited_entities": len(stats.visited_entities),
                "expanded": stats.expanded,
                "evaluations": stats.evaluations,
                "candidates": len(ranked),
                **info,
            },
            "top_candidates": [
                {
                    "answer": self.kg.name(r["path"].terminal),
                    "confidence": round(r["confidence"], 4),
                    "raw": round(r["raw"], 4),
                    "relations": [self.kg.relation_name(x) for x in r["path"].relations],
                }
                for r in ranked[:5]
            ],
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
        }
