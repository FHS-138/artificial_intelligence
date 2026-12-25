# -*- coding: utf-8 -*-
"""问题理解：实体链接、跳数估计、答案类型识别。"""
from __future__ import annotations

from dataclasses import dataclass, field

from .graph import KnowledgeGraph

# 关系线索。手写规则用于稳定地抽取问题中的关系短语；在完整系统中，
# 这部分可由大模型完成，本课程实现使用可解释的规则作为离线替代。
RELATION_CUES = [
    ("第一作者", "R05"),
    ("主研究领域", "R03"),
    ("主要研究领域", "R03"),
    ("主攻方向", "R03"),
    ("曾就职于", "R11"),
    ("曾任职于", "R11"),
    ("指导教师", "R02"),
    ("博士生导师", "R02"),
    ("硕士生导师", "R02"),
    ("所在机构", "R01"),
    ("就职于", "R01"),
    ("任职于", "R01"),
    ("工作于", "R01"),
    ("研究领域", "R04"),
    ("研究方向", "R04"),
    ("发表于", "R07"),
    ("发表在", "R07"),
    ("收录于", "R07"),
    ("合作者", "R10"),
    ("导师", "R02"),
    ("位于", "R09"),
    ("坐落于", "R09"),
    ("作者", "R06"),
]

RELATION_CUES.sort(key=lambda x: -len(x[0]))


@dataclass
class QuestionAnalysis:
    text: str
    start: str | None
    hops: int
    answer_type: str
    relation_cues: list[tuple[str, str]] = field(default_factory=list)
    link_fallback: bool = False

    @property
    def hint_relations(self) -> list[str]:
        return [r for _, r in self.relation_cues]


def _scan_relation_cues(text: str) -> list[tuple[str, str]]:
    """按出现顺序做最长匹配，得到问题中的关系短语。"""
    found = []
    i = 0
    while i < len(text):
        matched = None
        for phrase, rel in RELATION_CUES:
            if text.startswith(phrase, i):
                matched = (phrase, rel)
                break
        if matched:
            found.append(matched)
            i += len(matched[0])
        else:
            i += 1
    return found


def _infer_answer_type(text: str) -> str:
    # 先判断城市/机构/会议，再判断研究领域，最后判断“谁”。
    if "哪座城市" in text or "哪个城市" in text or "什么城市" in text:
        return "city"
    if "哪所机构" in text or "哪个机构" in text or "什么机构" in text or "哪家机构" in text:
        return "institution"
    if "哪个会议" in text or "哪个期刊" in text or "会议或期刊" in text or "发表于哪" in text or "发表在哪" in text:
        return "venue"
    if "研究领域" in text or "研究方向" in text or "主攻方向" in text:
        return "topic"
    if "哪篇论文" in text or "什么论文" in text or "哪篇文章" in text:
        return "paper"
    if "谁" in text:
        return "person"
    return "entity"


def analyze_question(
    kg: KnowledgeGraph, text: str, fallback_start: str | None = None
) -> QuestionAnalysis:
    start = kg.link_entity(text)
    fallback = False
    if start is None and fallback_start is not None:
        start = fallback_start
        fallback = True
    cues = _scan_relation_cues(text)
    hops = len(cues) if cues else 1
    return QuestionAnalysis(
        text=text,
        start=start,
        hops=hops,
        answer_type=_infer_answer_type(text),
        relation_cues=cues,
        link_fallback=fallback,
    )
