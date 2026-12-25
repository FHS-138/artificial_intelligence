# -*- coding: utf-8 -*-
"""基础冒烟测试：python -m unittest discover -s tests -v"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from kgqa.calibration import LogisticCalibrator, PlattCalibrator, expected_calibration_error
from kgqa.graph import KnowledgeGraph, Question
from kgqa.nlu import analyze_question
from kgqa.pipeline import HybridReasoner, ReasonerConfig
from kgqa.retrieval import EvidenceCorpus
from kgqa.semantic import SemanticScorer


class SmokeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kg = KnowledgeGraph.load(ROOT / "data" / "kg_academic.json")
        cls.semantic = SemanticScorer(cls.kg)
        cls.corpus = EvidenceCorpus(cls.kg)
        cls.reasoner = HybridReasoner(
            cls.kg, cls.semantic, cls.corpus,
            config=ReasonerConfig(astar_budget=40, mcts_simulations=40),
        )
        cal_path = ROOT / "results" / "calibrators.json"
        if cal_path.exists():
            import json
            raw = json.loads(cal_path.read_text(encoding="utf-8"))
            cls.reasoner.calibrator = LogisticCalibrator.from_dict(
                raw["full"]["calibrator"]
            )
            cls.reasoner.confidence_scaler = PlattCalibrator.from_dict(
                raw["full"]["scaler"]
            )

    def test_entity_linking_and_nlu(self):
        q = "康夏轩的导师就职于哪所机构？"
        a = analyze_question(self.kg, q)
        self.assertEqual(self.kg.name(a.start), "康夏轩")
        self.assertEqual(a.hops, 2)
        self.assertEqual(a.answer_type, "institution")

    def test_hybrid_answer(self):
        question = "论文《融合多任务学习的链接预测模型》的第一作者的导师就职于哪所机构？"
        out = self.reasoner.answer(question, method="hybrid", use_calibration=True)
        self.assertTrue(out["ok"])
        self.assertEqual(out["answer"], "雁回大学人工智能学院")

    def test_rag_answer(self):
        question = "康夏轩的导师就职于哪所机构？"
        out = self.reasoner.answer(question, method="rag")
        self.assertTrue(out["ok"])
        self.assertEqual(out["answer"], "北辰大学人工智能学院")

    def test_ece(self):
        ece = expected_calibration_error([1, 1, 0, 0], [0.9, 0.8, 0.2, 0.1])
        self.assertLess(ece, 0.21)

    def test_dataset_question(self):
        qs = Question.load_file(ROOT / "data" / "questions_test.json")
        self.assertGreaterEqual(len(qs), 300)


if __name__ == "__main__":
    unittest.main()
