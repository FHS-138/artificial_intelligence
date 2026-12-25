# -*- coding: utf-8 -*-
"""轻量中文文本工具：字符 n-gram、余弦相似度。"""
from __future__ import annotations

import math
import re
from collections import Counter

_PUNCT_RE = re.compile(r"[\s，。！？；：、“”‘’（）《》【】\[\]{}<>!?.,;:'\"()\-—_/\\|]+")


def normalize(text: str) -> str:
    return _PUNCT_RE.sub("", (text or "").lower())


def char_ngrams(text: str, n: int = 2) -> list[str]:
    t = normalize(text)
    if not t:
        return []
    if len(t) < n:
        return list(t)
    grams = [t[i:i + n] for i in range(len(t) - n + 1)]
    # 单字也保留，避免短问题只有很少的二元组
    grams.extend(list(t))
    return grams


def counter(text: str, n: int = 2) -> Counter:
    return Counter(char_ngrams(text, n))


def cosine_counter(a: Counter, b: Counter) -> float:
    if not a or not b:
        return 0.0
    dot = sum(v * b.get(k, 0) for k, v in a.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def text_similarity(a: str, b: str, n: int = 2) -> float:
    return cosine_counter(counter(a, n), counter(b, n))


class TfidfIndex:
    """字符 n-gram TF-IDF 检索器，不依赖第三方库。"""

    def __init__(self, documents: list[str], n: int = 2):
        self.n = n
        self.docs = documents
        self.doc_tf = []
        df = Counter()
        for doc in documents:
            tf = counter(doc, n)
            self.doc_tf.append(tf)
            for gram in tf:
                df[gram] += 1
        n_docs = max(1, len(documents))
        self.idf = {g: math.log((n_docs + 1) / (c + 1)) + 1.0 for g, c in df.items()}
        self.doc_vecs = [self._weight(tf) for tf in self.doc_tf]
        self.doc_norm = [self._norm(v) for v in self.doc_vecs]

    def _weight(self, tf: Counter) -> Counter:
        return Counter({g: (1 + math.log(c)) * self.idf.get(g, 0.0) for g, c in tf.items()})

    @staticmethod
    def _norm(v: Counter) -> float:
        return math.sqrt(sum(x * x for x in v.values()))

    def query(self, text: str) -> tuple[Counter, float]:
        tf = counter(text, self.n)
        v = self._weight(tf)
        return v, self._norm(v)

    def scores(self, text: str) -> list[float]:
        qv, qn = self.query(text)
        if not qn:
            return [0.0] * len(self.docs)
        out = []
        for dv, dn in zip(self.doc_vecs, self.doc_norm):
            if not dn:
                out.append(0.0)
                continue
            dot = sum(val * dv.get(g, 0.0) for g, val in qv.items())
            out.append(dot / (qn * dn))
        return out

    def search(self, text: str, top_k: int = 5) -> list[tuple[int, float]]:
        s = self.scores(text)
        order = sorted(range(len(s)), key=lambda i: (-s[i], i))[:top_k]
        return [(i, s[i]) for i in order]
