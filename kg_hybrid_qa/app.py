# -*- coding: utf-8 -*-
"""KG-HybridQA 的轻量 Web 后端与静态文件服务。

只依赖 Python 标准库，运行：
    python app.py
然后访问 http://127.0.0.1:8000
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import random
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from kgqa.calibration import LogisticCalibrator, PlattCalibrator
from kgqa.graph import KnowledgeGraph, Question
from kgqa.pipeline import HybridReasoner, ReasonerConfig
from kgqa.retrieval import EvidenceCorpus
from kgqa.semantic import SemanticScorer

WEB = ROOT / "web"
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


class AppState:
    def __init__(self):
        self.kg = KnowledgeGraph.load(DATA / "kg_academic.json")
        self.semantic = SemanticScorer(self.kg)
        self.corpus = EvidenceCorpus(self.kg)
        self.dev = Question.load_file(DATA / "questions_dev.json")
        self.test = Question.load_file(DATA / "questions_test.json")
        self.calibrator = None
        self.scaler = None
        cal_path = RESULTS / "calibrators.json"
        if cal_path.exists():
            raw = json.loads(cal_path.read_text(encoding="utf-8"))
            self.calibrator = LogisticCalibrator.from_dict(raw["full"]["calibrator"])
            self.scaler = PlattCalibrator.from_dict(raw["full"]["scaler"])
        self.base_reasoner = HybridReasoner(
            self.kg, self.semantic, self.corpus, config=BASELINE_CFG
        )
        self.full_reasoner = HybridReasoner(
            self.kg, self.semantic, self.corpus,
            calibrator=self.calibrator, config=FULL_CFG,
            confidence_scaler=self.scaler,
        )


STATE: AppState | None = None


def json_response(handler: BaseHTTPRequestHandler, obj: dict, status: int = 200):
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    handler.wfile.write(body)


class Handler(BaseHTTPRequestHandler):
    server_version = "KGHybridQA/1.0"

    def log_message(self, fmt, *args):
        # 保持终端输出简洁
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}

    def _serve_static(self, path: str):
        if path == "/":
            path = "/index.html"
        target = (WEB / path.lstrip("/")).resolve()
        if not str(target).startswith(str(WEB.resolve())) or not target.is_file():
            self.send_error(404, "Not Found")
            return
        mime, _ = mimetypes.guess_type(str(target))
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", (mime or "application/octet-stream") + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        assert STATE is not None
        parsed = urlparse(self.path)
        route = parsed.path
        query = parse_qs(parsed.query)
        try:
            if route == "/api/health":
                json_response(self, {"ok": True, "service": "KG-HybridQA"})
            elif route == "/api/meta":
                stats = STATE.kg.stats()
                examples = []
                for q in STATE.test[:8]:
                    examples.append({
                        "id": q.id, "question": q.text, "hop": q.hop,
                        "gold": STATE.kg.name(q.gold_answer),
                    })
                json_response(self, {
                    "ok": True,
                    "stats": stats,
                    "calibrator_loaded": STATE.calibrator is not None,
                    "examples": examples,
                    "methods": [
                        {"id": "hybrid", "name": "混合框架"},
                        {"id": "bfs", "name": "BFS"},
                        {"id": "astar", "name": "A*"},
                        {"id": "mcts", "name": "MCTS"},
                        {"id": "rag", "name": "RAG"},
                    ],
                    "relations": [
                        {"id": r["id"], "name": r["name"], "description": r.get("description", "")}
                        for r in STATE.kg.relations.values()
                    ],
                })
            elif route == "/api/random_question":
                q = random.choice(STATE.test)
                json_response(self, {
                    "ok": True, "question": q.text, "id": q.id, "hop": q.hop,
                    "gold": STATE.kg.name(q.gold_answer),
                    "template": q.template,
                })
            elif route == "/api/entity_search":
                kw = (query.get("q") or [""])[0]
                entities = STATE.kg.search_entities(kw, limit=20)
                json_response(self, {
                    "ok": True,
                    "entities": [
                        {
                            "id": e["id"], "name": e["name"], "type": e["type"],
                            "description": e.get("description", ""),
                        } for e in entities
                    ],
                })
            elif route == "/api/entity":
                eid = (query.get("id") or [""])[0]
                if eid not in STATE.kg.entities:
                    json_response(self, {"ok": False, "error": "实体不存在"}, 404)
                    return
                e = STATE.kg.entities[eid]
                triples = [
                    {
                        "relation": STATE.kg.relation_name(r),
                        "tail": STATE.kg.name(t),
                        "tail_id": t,
                        "weight": round(w, 3),
                    }
                    for r, t, w, _ in STATE.kg.neighbors(eid)
                ]
                json_response(self, {
                    "ok": True, "entity": {
                        "id": eid, "name": e["name"], "type": e["type"],
                        "description": e.get("description", ""),
                    }, "triples": triples[:50],
                })
            elif route == "/api/random_entity":
                eid = random.choice(list(STATE.kg.entities))
                e = STATE.kg.entities[eid]
                triples = [
                    {
                        "relation": STATE.kg.relation_name(r),
                        "tail": STATE.kg.name(t),
                        "tail_id": t,
                    }
                    for r, t, _, _ in STATE.kg.neighbors(eid)
                ]
                json_response(self, {"ok": True, "entity": e, "triples": triples})
            else:
                self._serve_static(route)
        except Exception as exc:  # noqa: BLE001
            json_response(self, {"ok": False, "error": str(exc)}, 500)

    def do_POST(self):
        assert STATE is not None
        route = urlparse(self.path).path
        body = self._read_json()
        try:
            if route == "/api/answer":
                question = (body.get("question") or "").strip()
                if not question:
                    json_response(self, {"ok": False, "error": "问题不能为空"}, 400)
                    return
                method = body.get("method", "hybrid")
                use_semantic = bool(body.get("use_semantic", True))
                use_ga = bool(body.get("use_ga", True))
                use_calibration = bool(body.get("use_calibration", True))
                use_contrastive = bool(body.get("use_contrastive", True))
                use_verification = bool(body.get("use_verification", True))
                reasoner = STATE.full_reasoner if method == "hybrid" else STATE.base_reasoner
                if method == "rag":
                    result = reasoner.answer(
                        question, method="rag", use_semantic=use_semantic,
                        use_calibration=False, use_contrastive=use_contrastive,
                        use_verification=use_verification,
                    )
                else:
                    result = reasoner.answer(
                        question, method=method, use_semantic=use_semantic,
                        use_ga=use_ga, use_calibration=use_calibration,
                        use_contrastive=use_contrastive,
                        use_verification=use_verification,
                    )
                json_response(self, result)
            elif route == "/api/compare":
                question = (body.get("question") or "").strip()
                if not question:
                    json_response(self, {"ok": False, "error": "问题不能为空"}, 400)
                    return
                specs = [
                    ("BFS", STATE.base_reasoner, "bfs", False, False),
                    ("A*", STATE.base_reasoner, "astar", False, False),
                    ("MCTS", STATE.base_reasoner, "mcts", False, False),
                    ("A*+语义", STATE.base_reasoner, "astar", True, False),
                    ("MCTS+语义", STATE.base_reasoner, "mcts", True, False),
                    ("RAG", STATE.base_reasoner, "rag", True, False),
                    ("Hybrid", STATE.full_reasoner, "hybrid", True, True),
                ]
                rows = []
                for name, reasoner, method, use_semantic, use_calibration in specs:
                    out = reasoner.answer(
                        question, method=method, use_semantic=use_semantic,
                        use_ga=True, use_calibration=use_calibration,
                        use_contrastive=True, use_verification=True,
                    )
                    rows.append({
                        "name": name, "method": method, "ok": out.get("ok"),
                        "answer": out.get("answer"), "confidence": out.get("confidence"),
                        "nodes": out.get("search", {}).get("visited_entities"),
                        "latency_ms": out.get("latency_ms"),
                        "error": out.get("error"),
                    })
                json_response(self, {"ok": True, "question": question, "results": rows})
            else:
                json_response(self, {"ok": False, "error": "未知接口"}, 404)
        except Exception as exc:  # noqa: BLE001
            json_response(self, {"ok": False, "error": str(exc)}, 500)


def main():
    global STATE
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    STATE = AppState()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"KG-HybridQA 已启动：http://{args.host}:{args.port}")
    print("按 Ctrl+C 结束")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")


if __name__ == "__main__":
    main()
