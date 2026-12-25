# -*- coding: utf-8 -*-
"""小样本路径特征校准：带 L2 正则的逻辑回归与 ECE 计算。"""
from __future__ import annotations

import math

from .features import path_features
from .graph import KnowledgeGraph
from .models import Path
from .semantic import SemanticScorer

FEATURE_NAMES = [
    "semantic_mean", "semantic_min", "avg_conf", "conf_min",
    "length_norm", "start_degree_norm", "avg_degree_norm",
    "terminal_degree_norm", "type_match", "relation_rarity",
    "evidence_mean", "contrastive",
]


def extract_features(
    kg: KnowledgeGraph,
    question: str,
    semantic: SemanticScorer,
    path: Path,
    answer_type: str,
    corpus=None,
    use_semantic: bool = True,
    use_contrastive: bool = True,
) -> list[float]:
    f = path_features(kg, question, semantic, path, answer_type, use_semantic)
    if corpus is not None:
        ev = corpus.evidence_for_path(question, path, use_contrastive=use_contrastive)
        f["evidence_mean"] = ev["evidence_mean"]
        f["contrastive"] = ev["contrastive"]
    else:
        f["evidence_mean"] = 0.0
        f["contrastive"] = 0.0
    return [float(f[k]) for k in FEATURE_NAMES]


def _sigmoid(z: float) -> float:
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


class LogisticCalibrator:
    """手写逻辑回归，避免引入 sklearn 依赖。

    特征先标准化；损失函数为带 L2 正则的加权交叉熵。小样本场景下使用类别
    权重缓解正负样本不平衡。
    """

    def __init__(self, l2: float = 0.05, lr: float = 0.08, epochs: int = 500):
        self.l2 = l2
        self.lr = lr
        self.epochs = epochs
        self.weights: list[float] = []
        self.bias = 0.0
        self.mean: list[float] = []
        self.std: list[float] = []
        self.feature_names = list(FEATURE_NAMES)

    def _standardize(self, X: list[list[float]]) -> list[list[float]]:
        n = len(X)
        d = len(X[0]) if X else 0
        self.mean = [sum(row[j] for row in X) / max(1, n) for j in range(d)]
        self.std = []
        for j in range(d):
            var = sum((row[j] - self.mean[j]) ** 2 for row in X) / max(1, n)
            self.std.append(math.sqrt(var) if var > 1e-12 else 1.0)
        return [
            [(row[j] - self.mean[j]) / self.std[j] for j in range(d)]
            for row in X
        ]

    def fit(self, X: list[list[float]], y: list[int]) -> "LogisticCalibrator":
        if not X:
            raise ValueError("训练数据为空")
        Xs = self._standardize(X)
        n, d = len(Xs), len(Xs[0])
        pos = sum(y)
        neg = n - pos
        pos_weight = (neg / pos) if pos and neg else 1.0
        self.weights = [0.0] * d
        self.bias = 0.0
        for _ in range(self.epochs):
            gw = [0.0] * d
            gb = 0.0
            for row, label in zip(Xs, y):
                z = self.bias + sum(w * x for w, x in zip(self.weights, row))
                err = _sigmoid(z) - label
                w_sample = pos_weight if label == 1 else 1.0
                err *= w_sample
                for j in range(d):
                    gw[j] += err * row[j]
                gb += err
            inv = 1.0 / n
            for j in range(d):
                self.weights[j] -= self.lr * (gw[j] * inv + self.l2 * self.weights[j])
            self.bias -= self.lr * gb * inv
        return self

    def predict_proba(self, X: list[list[float]]) -> list[float]:
        out = []
        for row in X:
            z = self.bias + sum(
                w * ((x - m) / s)
                for w, x, m, s in zip(self.weights, row, self.mean, self.std)
            )
            out.append(_sigmoid(z))
        return out

    def to_dict(self) -> dict:
        return {
            "feature_names": self.feature_names,
            "weights": self.weights,
            "bias": self.bias,
            "mean": self.mean,
            "std": self.std,
            "l2": self.l2,
            "lr": self.lr,
            "epochs": self.epochs,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "LogisticCalibrator":
        obj = cls(l2=data.get("l2", 0.05), lr=data.get("lr", 0.08), epochs=data.get("epochs", 500))
        obj.feature_names = data.get("feature_names", list(FEATURE_NAMES))
        obj.weights = data["weights"]
        obj.bias = data["bias"]
        obj.mean = data["mean"]
        obj.std = data["std"]
        return obj


def expected_calibration_error(
    y_true: list[int], y_prob: list[float], n_bins: int = 10
) -> float:
    if not y_true:
        return 0.0
    bins = [[] for _ in range(n_bins)]
    for y, p in zip(y_true, y_prob):
        idx = min(n_bins - 1, max(0, int(p * n_bins)))
        bins[idx].append((y, p))
    n = len(y_true)
    ece = 0.0
    for b in bins:
        if not b:
            continue
        acc = sum(y for y, _ in b) / len(b)
        conf = sum(p for _, p in b) / len(b)
        ece += len(b) / n * abs(acc - conf)
    return ece


class PlattCalibrator:
    """在候选级打分之上做一维 Platt 缩放，使“被选中答案”的置信度与实际命中率对齐。"""

    def __init__(self, lr: float = 0.05, epochs: int = 300, l2: float = 0.01):
        self.a = 1.0
        self.b = 0.0
        self.lr = lr
        self.epochs = epochs
        self.l2 = l2

    def fit(self, probs: list[float], labels: list[int]) -> "PlattCalibrator":
        if not probs:
            return self
        for _ in range(self.epochs):
            ga = gb = 0.0
            for p, y in zip(probs, labels):
                pred = _sigmoid(self.a * p + self.b)
                err = pred - y
                ga += err * p
                gb += err
            n = len(probs)
            self.a -= self.lr * (ga / n + self.l2 * (self.a - 1.0))
            self.b -= self.lr * (gb / n + self.l2 * self.b)
        return self

    def transform(self, p: float) -> float:
        return _sigmoid(self.a * p + self.b)

    def to_dict(self) -> dict:
        return {"a": self.a, "b": self.b, "lr": self.lr, "epochs": self.epochs, "l2": self.l2}

    @classmethod
    def from_dict(cls, data: dict) -> "PlattCalibrator":
        obj = cls(
            lr=data.get("lr", 0.05), epochs=data.get("epochs", 300), l2=data.get("l2", 0.01)
        )
        obj.a, obj.b = data.get("a", 1.0), data.get("b", 0.0)
        return obj
