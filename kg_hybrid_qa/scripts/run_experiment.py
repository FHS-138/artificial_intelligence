# -*- coding: utf-8 -*-
"""在自建学术知识图谱上运行对比、消融与噪声鲁棒性实验。

运行：
    python scripts/run_experiment.py
输出：
    results/experiment_results.json
    results/results.md
"""
from __future__ import annotations

import json
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from kgqa.calibration import LogisticCalibrator, PlattCalibrator, expected_calibration_error as ece
from kgqa.graph import KnowledgeGraph, Question
from kgqa.models import Path
from kgqa.pipeline import HybridReasoner, ReasonerConfig
from kgqa.retrieval import EvidenceCorpus
from kgqa.semantic import SemanticScorer
DATA = ROOT / "data"
RESULTS = ROOT / "results"

BASELINE_CFG = ReasonerConfig(
    astar_budget=120, mcts_simulations=80,
    ga_population=16, ga_generations=10,
)
FULL_CFG = ReasonerConfig(
    astar_budget=40, mcts_simulations=40,
    ga_population=12, ga_generations=6,
)


def gold_path(kg: KnowledgeGraph, q: Question) -> Path:
    nodes = [q.gold_path[0]["head"]] if q.gold_path else [q.start]
    rels, edges = [], []
    for t in q.gold_path:
        h, r, tail = t["head"], t["relation"], t["tail"]
        idx = kg.triple_index[(h, r, tail)]
        w = float(kg.triples[idx].get("weight", 1.0))
        rels.append(r)
        edges.append((h, r, tail, w))
        nodes.append(tail)
    return Path(nodes, rels, edges)


def path_f1(pred: dict, q: Question) -> float:
    if not pred.get("ok"):
        return 0.0
    p = {(d["head"], d["relation"], d["tail"]) for d in pred.get("path", [])}
    g = {(d["head"], d["relation"], d["tail"]) for d in q.gold_path}
    if not p or not g:
        return 0.0
    inter = len(p & g)
    prec = inter / len(p)
    rec = inter / len(g)
    return 2 * prec * rec / (prec + rec) if prec + rec else 0.0


def build_training_set(
    reasoner: HybridReasoner,
    dev: list[Question],
    use_semantic: bool,
    use_ga: bool,
    use_contrastive: bool,
):
    X, y = [], []
    for q in dev:
        paths, _, _ = reasoner._generate_candidates(
            q.text, q.start, q.hop, q.answer_type,
            use_semantic=use_semantic, use_ga=use_ga, seed=int(q.id[1:]),
            use_calibration_for_ga=False, use_contrastive=use_contrastive,
        )
        paths = list(paths) + [gold_path(reasoner.kg, q)]
        for p in paths:
            feats = reasoner._features(
                q.text, p, q.answer_type, use_semantic, use_contrastive
            )
            X.append(feats)
            y.append(1 if p.terminal == q.gold_answer else 0)
    return X, y


def build_platt_set(
    reasoner: HybridReasoner,
    dev: list[Question],
    use_semantic: bool,
    use_ga: bool,
    use_contrastive: bool,
):
    """用开发集上“最终被选中的候选”训练一维 Platt 缩放。"""
    probs, labels = [], []
    for q in dev:
        paths, _, _ = reasoner._generate_candidates(
            q.text, q.start, q.hop, q.answer_type,
            use_semantic=use_semantic, use_ga=use_ga, seed=int(q.id[1:]),
            use_calibration_for_ga=True, use_contrastive=use_contrastive,
        )
        rows = reasoner._rank(
            q.text, paths, q.answer_type, use_semantic, use_contrastive,
            use_calibration=True,
        )
        if not rows:
            probs.append(0.0)
            labels.append(0)
            continue
        top = rows[0]
        probs.append(float(top["confidence"]))
        labels.append(1 if top["path"].terminal == q.gold_answer else 0)
    return probs, labels


def evaluate(
    reasoner: HybridReasoner,
    questions: list[Question],
    method: str,
    name: str,
    use_semantic: bool = True,
    use_ga: bool = True,
    use_calibration: bool = True,
    use_contrastive: bool = True,
    use_verification: bool = True,
) -> tuple[dict, list[dict]]:
    rows = []
    for q in questions:
        out = reasoner.answer(
            q.text, method=method, use_semantic=use_semantic, use_ga=use_ga,
            use_calibration=use_calibration, use_contrastive=use_contrastive,
            use_verification=use_verification, fallback_start=q.start,
            seed=int(q.id[1:]),
        )
        rows.append({"q": q, "out": out})
    n = len(rows)
    correct = []
    confs = []
    nodes, expanded, latencies = [], [], []
    f1s = []
    invalid = 0
    no_answer = 0
    link_fb = 0
    by_hop = defaultdict(lambda: [0, 0])
    for r in rows:
        q, out = r["q"], r["out"]
        ok = bool(out.get("ok"))
        hit = ok and out.get("answer_id") == q.gold_answer
        correct.append(1 if hit else 0)
        confs.append(float(out.get("confidence", 0.0)) if ok else 0.0)
        f1s.append(path_f1(out, q))
        if ok:
            nodes.append(out["search"]["visited_entities"])
            expanded.append(out["search"]["expanded"])
            latencies.append(out["latency_ms"])
            if out.get("analysis", {}).get("link_fallback"):
                link_fb += 1
            if out.get("invalid_evidence"):
                invalid += 1
        else:
            no_answer += 1
            nodes.append(0)
            expanded.append(0)
            latencies.append(out.get("latency_ms", 0.0))
        by_hop[q.hop][1] += 1
        by_hop[q.hop][0] += 1 if hit else 0
    metrics = {
        "name": name,
        "n": n,
        "hits1": round(sum(correct) / n, 4),
        "path_f1": round(sum(f1s) / n, 4),
        "avg_nodes": round(sum(nodes) / n, 2),
        "avg_expanded": round(sum(expanded) / n, 2),
        "ece": round(ece(correct, confs), 4),
        "avg_confidence": round(sum(confs) / n, 4),
        "invalid_evidence_rate": round(invalid / n, 4),
        "no_answer_rate": round(no_answer / n, 4),
        "link_fallback_rate": round(link_fb / n, 4),
        "avg_latency_ms": round(sum(latencies) / n, 2),
        "by_hop": {
            str(h): round(v[0] / v[1], 4) for h, v in sorted(by_hop.items())
        },
    }
    return metrics, rows


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    kg = KnowledgeGraph.load(DATA / "kg_academic.json")
    dev = Question.load_file(DATA / "questions_dev.json")
    test = Question.load_file(DATA / "questions_test.json")
    semantic = SemanticScorer(kg)
    clean = EvidenceCorpus(kg)
    noisy = EvidenceCorpus(kg, noise_ratio=0.20, seed=123)

    base_reasoner = HybridReasoner(kg, semantic, clean, config=BASELINE_CFG)
    full_reasoner = HybridReasoner(kg, semantic, clean, config=FULL_CFG)

    # 训练校准器：完整模型、消融模型分别使用与自身一致的特征与候选生成配置
    print("训练校准器 ...")
    train_configs = {
        "full": dict(use_semantic=True, use_ga=True, use_contrastive=True),
        "no_semantic": dict(use_semantic=False, use_ga=True, use_contrastive=True),
        "no_ga": dict(use_semantic=True, use_ga=False, use_contrastive=True),
        "no_contrastive": dict(use_semantic=True, use_ga=True, use_contrastive=False),
    }
    calibrators = {}
    for key, cfg in train_configs.items():
        X, y = build_training_set(full_reasoner, dev, **cfg)
        cal = LogisticCalibrator(l2=0.08, lr=0.05, epochs=600).fit(X, y)
        calibrators[key] = cal
        print(f"  {key}: 样本 {len(X)}，正例 {sum(y)}")
    scalers = {}
    for key, cfg in train_configs.items():
        full_reasoner.calibrator = calibrators[key]
        full_reasoner.confidence_scaler = None
        probs, labels = build_platt_set(full_reasoner, dev, **cfg)
        sc = PlattCalibrator().fit(probs, labels)
        scalers[key] = sc
        print(f"  {key}: top-1 开发集准确率 {sum(labels)/max(1,len(labels)):.3f}, "
              f"Platt a={sc.a:.3f}, b={sc.b:.3f}")
    full_reasoner.calibrator = calibrators["full"]
    full_reasoner.confidence_scaler = scalers["full"]

    # 主对比实验
    print("主对比实验 ...")
    methods = [
        ("BFS", base_reasoner, "bfs", "BFS", dict(use_semantic=False, use_calibration=False)),
        ("A*", base_reasoner, "astar", "A*", dict(use_semantic=False, use_calibration=False)),
        ("MCTS", base_reasoner, "mcts", "MCTS", dict(use_semantic=False, use_calibration=False)),
        ("A*+语义", base_reasoner, "astar", "A*+语义", dict(use_semantic=True, use_calibration=False)),
        ("MCTS+语义", base_reasoner, "mcts", "MCTS+语义", dict(use_semantic=True, use_calibration=False)),
        ("RAG", base_reasoner, "rag", "RAG", dict(use_semantic=True, use_calibration=False)),
        ("Hybrid", full_reasoner, "hybrid", "Hybrid", dict(use_semantic=True, use_calibration=True)),
    ]
    main_metrics = {}
    hybrid_rows = []
    for name, reasoner, method, label, flags in methods:
        t0 = time.time()
        metrics, rows = evaluate(reasoner, test, method, label, **flags)
        main_metrics[name] = metrics
        if name == "Hybrid":
            hybrid_rows = rows
        print(f"  {label}: Hits@1={metrics['hits1']}, P@1={metrics['path_f1']}, "
              f"nodes={metrics['avg_nodes']}, ECE={metrics['ece']}, "
              f"time={time.time()-t0:.1f}s")

    # 消融实验
    print("消融实验 ...")
    ablations = [
        ("w/o semantic", full_reasoner, dict(
            use_semantic=False, use_ga=True, use_calibration=True,
            use_contrastive=True, calibrator=calibrators["no_semantic"],
            scaler=scalers["no_semantic"])),
        ("w/o GA", full_reasoner, dict(
            use_semantic=True, use_ga=False, use_calibration=True,
            use_contrastive=True, calibrator=calibrators["no_ga"],
            scaler=scalers["no_ga"])),
        ("w/o calibration", full_reasoner, dict(
            use_semantic=True, use_ga=True, use_calibration=False,
            use_contrastive=True, calibrator=None, scaler=None)),
        ("w/o contrastive", full_reasoner, dict(
            use_semantic=True, use_ga=True, use_calibration=True,
            use_contrastive=False, calibrator=calibrators["no_contrastive"],
            scaler=scalers["no_contrastive"])),
    ]
    ablation_metrics = {}
    for name, reasoner, cfg in ablations:
        old_cal = reasoner.calibrator
        old_scaler = reasoner.confidence_scaler
        reasoner.calibrator = cfg.pop("calibrator")
        reasoner.confidence_scaler = cfg.pop("scaler")
        metrics, _ = evaluate(reasoner, test, "hybrid", name, **cfg)
        reasoner.calibrator = old_cal
        reasoner.confidence_scaler = old_scaler
        ablation_metrics[name] = metrics
        print(f"  {name}: Hits@1={metrics['hits1']}, P@1={metrics['path_f1']}, "
              f"nodes={metrics['avg_nodes']}, ECE={metrics['ece']}")

    # 噪声证据实验
    print("噪声证据实验 ...")
    noise_metrics = {}
    rag_noisy = HybridReasoner(kg, semantic, noisy, config=BASELINE_CFG)
    full_noisy = HybridReasoner(
        kg, semantic, noisy, calibrator=calibrators["full"], config=FULL_CFG,
        confidence_scaler=scalers["full"],
    )
    noise_cases = [
        ("RAG (噪声证据)", rag_noisy, "rag", dict(use_semantic=True, use_calibration=False)),
        ("Hybrid (无校验)", full_noisy, "hybrid", dict(
            use_semantic=True, use_calibration=True, use_verification=False)),
        ("Hybrid (有校验)", full_noisy, "hybrid", dict(
            use_semantic=True, use_calibration=True, use_verification=True)),
    ]
    for name, reasoner, method, flags in noise_cases:
        metrics, _ = evaluate(reasoner, test, method, name, **flags)
        noise_metrics[name] = metrics
        print(f"  {name}: Hits@1={metrics['hits1']}, "
              f"invalid_evidence={metrics['invalid_evidence_rate']}")

    # 示例：一个完整框架答对的三跳案例，以及一个无语义消融答错的案例
    examples = []
    for r in hybrid_rows:
        q, out = r["q"], r["out"]
        if q.hop == 3 and out.get("ok") and out.get("answer_id") == q.gold_answer:
            examples.append({
                "type": "correct",
                "question": q.text,
                "gold": kg.name(q.gold_answer),
                "predicted": out["answer"],
                "confidence": out["confidence"],
                "path": out["path"],
                "evidence": out["evidence"],
                "top_candidates": out["top_candidates"],
            })
            break
    # 无语义消融的失败案例
    no_sem = HybridReasoner(
        kg, semantic, clean, calibrator=calibrators["no_semantic"], config=FULL_CFG,
        confidence_scaler=scalers["no_semantic"],
    )
    for q in test:
        out = no_sem.answer(
            q.text, method="hybrid", use_semantic=False, use_ga=True,
            use_calibration=True, use_contrastive=True,
            fallback_start=q.start, seed=int(q.id[1:]),
        )
        if out.get("ok") and out.get("answer_id") != q.gold_answer:
            examples.append({
                "type": "failure_without_semantic",
                "question": q.text,
                "gold": kg.name(q.gold_answer),
                "predicted": out["answer"],
                "confidence": out["confidence"],
                "path": out["path"],
                "top_candidates": out["top_candidates"],
            })
            break

    dataset = {
        "kg": kg.stats(),
        "n_dev": len(dev),
        "n_test": len(test),
        "test_by_hop": {
            str(h): sum(1 for q in test if q.hop == h) for h in (1, 2, 3)
        },
        "corpus_clean": clean.n_clean,
        "corpus_noisy": noisy.n_noisy,
    }
    result = {
        "dataset": dataset,
        "config": {
            "baseline": BASELINE_CFG.__dict__,
            "full": FULL_CFG.__dict__,
            "noise_ratio": 0.20,
            "calibrator": {
                k: {
                    "weights": {n: round(w, 4) for n, w in zip(
                        calibrators[k].feature_names, calibrators[k].weights)},
                    "bias": round(calibrators[k].bias, 4),
                } for k in calibrators
            },
            "scaler": {k: {"a": round(v.a, 4), "b": round(v.b, 4)} for k, v in scalers.items()},
        },
        "main": main_metrics,
        "ablation": ablation_metrics,
        "noise": noise_metrics,
        "examples": examples,
    }
    (RESULTS / "experiment_results.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    cal_out = {
        k: {
            "calibrator": calibrators[k].to_dict(),
            "scaler": scalers[k].to_dict(),
        }
        for k in calibrators
    }
    (RESULTS / "calibrators.json").write_text(
        json.dumps(cal_out, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Markdown 汇总
    lines = ["# 实验结果汇总", "", "## 测试集主结果", "",
             "| 方法 | Hits@1 | 路径F1 | 平均访问实体数 | ECE |",
             "|---|---:|---:|---:|---:|"]
    for name, m in main_metrics.items():
        lines.append(
            f"| {m['name']} | {m['hits1']:.3f} | {m['path_f1']:.3f} | "
            f"{m['avg_nodes']:.1f} | {m['ece']:.3f} |"
        )
    lines += ["", "## 消融实验", "",
              "| 设置 | Hits@1 | 路径F1 | 平均访问实体数 | ECE |",
              "|---|---:|---:|---:|---:|"]
    lines.append(
        f"| 完整框架 | {main_metrics['Hybrid']['hits1']:.3f} | "
        f"{main_metrics['Hybrid']['path_f1']:.3f} | "
        f"{main_metrics['Hybrid']['avg_nodes']:.1f} | "
        f"{main_metrics['Hybrid']['ece']:.3f} |"
    )
    for name, m in ablation_metrics.items():
        lines.append(
            f"| {name} | {m['hits1']:.3f} | {m['path_f1']:.3f} | "
            f"{m['avg_nodes']:.1f} | {m['ece']:.3f} |"
        )
    lines += ["", "## 噪声证据鲁棒性", "",
              "| 设置 | Hits@1 | 错误证据率 | 平均访问实体数 |",
              "|---|---:|---:|---:|"]
    for name, m in noise_metrics.items():
        lines.append(
            f"| {m['name']} | {m['hits1']:.3f} | "
            f"{m['invalid_evidence_rate']:.3f} | {m['avg_nodes']:.1f} |"
        )
    lines += ["", "## 数据规模", "", json.dumps(dataset, ensure_ascii=False, indent=2)]
    (RESULTS / "results.md").write_text("\n".join(lines), encoding="utf-8")
    print("完成，结果已写入 results/experiment_results.json 与 results/results.md")


if __name__ == "__main__":
    main()
