# -*- coding: utf-8 -*-
"""生成课程项目使用的学术领域知识图谱与多跳问答数据集。

数据为程序合成，人物、机构、论文题目均不对应真实世界事实，仅用于算法对比
与系统演示。运行方式：

    python scripts/generate_data.py
"""
from __future__ import annotations

import json
import random
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SEED = 20261224

SURNAMES = list(
    "赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜"
    "戚谢邹喻柏水窦章云苏潘葛奚范彭郎鲁韦昌马苗凤花方俞任袁柳酆鲍史唐"
    "费廉岑薛雷贺倪汤滕殷罗毕郝邬安常乐于时傅皮卞齐康伍余元卜顾孟平黄"
    "和穆萧尹"
)
GIVEN_FIRST = list("明思子雨浩嘉一欣梓俊宇可佳梦诗文静志晓海建国永新春秋夏")
GIVEN_SECOND = list("远源涵桐然怡鸣轩辰阳豪杰欣妍琪瑶慧敏强伟军华平安宁康健文斌龙飞鹏鹤松柏竹梅兰")

CITIES = [
    "北京", "上海", "广州", "深圳", "杭州", "南京", "武汉", "成都", "西安", "天津",
    "重庆", "苏州", "青岛", "大连", "厦门", "长沙", "合肥", "郑州", "昆明", "哈尔滨",
]

UNIVERSITIES = [
    "北辰大学", "南岭大学", "东海理工大学", "西江大学", "中原科技大学",
    "云麓大学", "松江大学", "雁回大学", "青岚大学", "云栖大学",
    "星海理工大学", "望江大学", "临川大学", "南屏大学", "北溟大学",
    "东篱大学", "西洲大学", "沧浪大学", "栖霞大学", "长庚大学",
]

TOPICS = [
    "知识图谱", "图神经网络", "强化学习", "计算机视觉", "语音识别",
    "信息检索", "数据挖掘", "机器学习", "自然语言处理", "多模态学习",
    "联邦学习", "可解释人工智能", "知识表示", "语义推理", "对话系统",
    "机器翻译", "推荐系统", "情感分析", "问答系统", "文本生成",
    "图表示学习", "因果推理", "神经符号计算", "认知计算", "边缘智能",
    "智能体", "多智能体系统", "元学习", "小样本学习", "自监督学习",
    "对比学习", "生成模型", "扩散模型", "大语言模型", "检索增强生成",
    "知识蒸馏", "模型压缩", "隐私计算", "可信人工智能", "公平性",
    "鲁棒性", "可解释性", "人机交互", "具身智能", "机器人学习",
    "自动驾驶", "医疗人工智能", "教育人工智能", "科学智能", "计算社会科学",
    "知识推理", "图挖掘", "社群发现", "链接预测", "实体对齐",
    "关系抽取", "事件抽取", "文本分类", "序列标注", "机器阅读",
    "视觉问答", "图像生成", "视频理解", "目标检测", "语义分割",
    "点云处理", "三维重建", "动作识别", "行人重识别", "深度估计",
    "语音合成", "声纹识别", "音乐生成", "代码生成", "程序修复",
    "软件分析", "形式化验证", "区块链", "物联网", "智慧城市",
]

VENUES = [
    "AAAI", "IJCAI", "NeurIPS", "ICML", "ICLR", "ACL", "EMNLP", "NAACL",
    "COLING", "SIGIR", "KDD", "WWW", "CVPR", "ICCV", "ECCV", "CIKM",
    "WSDM", "SDM", "IEEE TKDE", "ACM TPAMI",
]

METHODS = [
    "图对比学习", "检索增强", "知识蒸馏", "多任务学习", "因果推断",
    "元学习", "强化学习", "自监督学习", "跨模态对齐", "规则增强",
    "神经符号融合", "图注意力机制", "小样本微调", "持续学习", "层次化建模",
]

TITLE_PATTERNS = [
    "面向{topic}的{method}方法研究",
    "{method}在{topic}中的应用",
    "基于{method}的{topic}推理框架",
    "融合{method}的{topic}模型",
]

RELATIONS = [
    {
        "id": "R01", "name": "就职于",
        "aliases": ["就职于", "任职于", "工作于", "所在机构", "目前就职于"],
        "description": "人员目前任职的机构",
    },
    {
        "id": "R02", "name": "导师",
        "aliases": ["导师", "指导教师", "博士生导师", "硕士生导师"],
        "description": "人员的学术指导关系",
    },
    {
        "id": "R03", "name": "主研究领域",
        "aliases": ["主研究领域", "主要研究领域", "主攻方向", "主研究方向"],
        "description": "人员的主要研究领域",
    },
    {
        "id": "R04", "name": "研究领域",
        "aliases": ["研究领域", "研究方向", "研究兴趣"],
        "description": "人员关注的研究领域，可以有多个",
    },
    {
        "id": "R05", "name": "第一作者",
        "aliases": ["第一作者", "第一作者是", "首要作者"],
        "description": "论文的第一作者",
    },
    {
        "id": "R06", "name": "作者",
        "aliases": ["作者", "署名作者", "合作作者"],
        "description": "论文的作者",
    },
    {
        "id": "R07", "name": "发表于",
        "aliases": ["发表于", "发表在", "收录于", "发表会议", "发表期刊"],
        "description": "论文发表的会议或期刊",
    },
    {
        "id": "R08", "name": "涉及主题",
        "aliases": ["涉及主题", "论文主题", "关键词", "涉及领域"],
        "description": "论文涉及的研究主题",
    },
    {
        "id": "R09", "name": "位于",
        "aliases": ["位于", "坐落于", "所在城市", "地处"],
        "description": "机构所在的城市",
    },
    {
        "id": "R10", "name": "合作者",
        "aliases": ["合作者", "合作作者", "共同作者"],
        "description": "人员的合作者",
    },
    {
        "id": "R11", "name": "曾就职于",
        "aliases": ["曾就职于", "曾任职于", "此前就职于"],
        "description": "人员曾经任职的机构",
    },
]

# 模板定义：template_id, hop, 文本构造方式, 关系序列
TEMPLATES = [
    # 1-hop
    ("t1_person_inst", 1, "person", "institution",
     ["R01"], lambda x: f"{x['name']}就职于哪所机构？"),
    ("t1_person_topic", 1, "person", "topic",
     ["R03"], lambda x: f"{x['name']}的主研究领域是什么？"),
    ("t1_person_advisor", 1, "person", "person",
     ["R02"], lambda x: f"{x['name']}的导师是谁？"),
    ("t1_paper_venue", 1, "paper", "venue",
     ["R07"], lambda x: f"论文《{x['name']}》发表在哪个会议或期刊？"),
    ("t1_inst_city", 1, "institution", "city",
     ["R09"], lambda x: f"{x['name']}位于哪座城市？"),
    # 2-hop
    ("t2_adv_inst", 2, "person", "institution",
     ["R02", "R01"], lambda x: f"{x['name']}的导师就职于哪所机构？"),
    ("t2_adv_topic", 2, "person", "topic",
     ["R02", "R03"], lambda x: f"{x['name']}的导师的主研究领域是什么？"),
    ("t2_inst_city", 2, "person", "city",
     ["R01", "R09"], lambda x: f"{x['name']}所在机构位于哪座城市？"),
    ("t2_paper_inst", 2, "paper", "institution",
     ["R05", "R01"], lambda x: f"论文《{x['name']}》的第一作者就职于哪所机构？"),
    ("t2_paper_topic", 2, "paper", "topic",
     ["R05", "R03"], lambda x: f"论文《{x['name']}》的第一作者的主研究领域是什么？"),
    # 3-hop
    ("t3_adv_adv_inst", 3, "person", "institution",
     ["R02", "R02", "R01"], lambda x: f"{x['name']}的导师的导师就职于哪所机构？"),
    ("t3_adv_adv_topic", 3, "person", "topic",
     ["R02", "R02", "R03"], lambda x: f"{x['name']}的导师的导师的主研究领域是什么？"),
    ("t3_adv_inst_city", 3, "person", "city",
     ["R02", "R01", "R09"], lambda x: f"{x['name']}的导师所在机构位于哪座城市？"),
    ("t3_paper_inst_city", 3, "paper", "city",
     ["R05", "R01", "R09"], lambda x: f"论文《{x['name']}》的第一作者所在机构位于哪座城市？"),
    ("t3_paper_adv_inst", 3, "paper", "institution",
     ["R05", "R02", "R01"], lambda x: f"论文《{x['name']}》的第一作者的导师就职于哪所机构？"),
]


def build_entities(rng: random.Random):
    entities = []
    # 200 位研究人员
    names = set()
    while len(names) < 200:
        names.add(rng.choice(SURNAMES) + rng.choice(GIVEN_FIRST) + rng.choice(GIVEN_SECOND))
    names = sorted(names)
    for i, name in enumerate(names, 1):
        entities.append({
            "id": f"P{i:03d}", "name": name, "type": "person",
            "aliases": [name], "description": "研究人员",
        })

    # 40 个机构（20 所高校 × 2 个学院）
    inst_names = []
    for uni in UNIVERSITIES:
        inst_names.extend([f"{uni}计算机学院", f"{uni}人工智能学院"])
    for i, name in enumerate(inst_names, 1):
        entities.append({
            "id": f"I{i:03d}", "name": name, "type": "institution",
            "aliases": [name], "description": "高校教学科研机构",
        })

    for i, city in enumerate(CITIES, 1):
        entities.append({
            "id": f"C{i:03d}", "name": city, "type": "city",
            "aliases": [city], "description": "城市",
        })
    for i, topic in enumerate(TOPICS, 1):
        entities.append({
            "id": f"T{i:03d}", "name": topic, "type": "topic",
            "aliases": [topic], "description": "研究主题",
        })
    for i, venue in enumerate(VENUES, 1):
        entities.append({
            "id": f"V{i:03d}", "name": venue, "type": "venue",
            "aliases": [venue], "description": "学术会议或期刊",
        })

    # 300 篇论文
    paper_titles = set()
    i = 0
    while len(paper_titles) < 300:
        topic = rng.choice(TOPICS)
        method = rng.choice(METHODS)
        title = rng.choice(TITLE_PATTERNS).format(topic=topic, method=method)
        if title in paper_titles:
            continue
        paper_titles.add(title)
        i += 1
        entities.append({
            "id": f"A{i:03d}", "name": title, "type": "paper",
            "aliases": [title, f"论文《{title}》"], "description": "学术论文",
        })
    return entities


def build_triples(entities, rng: random.Random):
    by_type = defaultdict(list)
    for e in entities:
        by_type[e["type"]].append(e["id"])

    persons = by_type["person"]
    insts = by_type["institution"]
    topics = by_type["topic"]
    venues = by_type["venue"]
    papers = by_type["paper"]
    cities = by_type["city"]

    triples = []

    def add(head, rel, tail, weight=None):
        triples.append({
            "head": head, "relation": rel, "tail": tail,
            "weight": round(weight if weight is not None else rng.uniform(0.75, 1.0), 2),
        })

    # 机构 -> 城市
    for idx, inst in enumerate(insts):
        add(inst, "R09", cities[idx % len(cities)], rng.uniform(0.9, 1.0))

    # 人员 -> 就职机构（每人一个），并给 30% 的人员增加“曾就职于”干扰边
    for idx, p in enumerate(persons):
        cur = insts[idx % len(insts)]
        add(p, "R01", cur, rng.uniform(0.85, 0.99))
        if rng.random() < 0.30:
            old = rng.choice([x for x in insts if x != cur])
            add(p, "R11", old, rng.uniform(0.65, 0.85))

    # 导师关系：0-19 为资深人员；20-119 的导师来自 0-19；120-199 的导师来自 20-119。
    # 这样既保证无环，也保证存在足够多的三跳导师链。
    for idx, p in enumerate(persons):
        if idx < 20:
            continue
        if idx < 120:
            advisor = persons[rng.randrange(0, 20)]
        else:
            advisor = persons[rng.randrange(20, 120)]
        add(p, "R02", advisor, rng.uniform(0.85, 0.99))

    # 主研究领域（每人一个）与多个一般研究领域
    for p in persons:
        main_topic = rng.choice(topics)
        add(p, "R03", main_topic, rng.uniform(0.85, 0.99))
        for t in rng.sample(topics, 2):
            if t != main_topic:
                add(p, "R04", t, rng.uniform(0.65, 0.9))

    # 论文：第一作者、其他作者、发表 venue、涉及主题
    for paper in papers:
        first = rng.choice(persons)
        add(paper, "R05", first, rng.uniform(0.9, 1.0))
        others = rng.sample([p for p in persons if p != first], rng.randint(1, 2))
        for o in others:
            add(paper, "R06", o, rng.uniform(0.75, 0.95))
        add(paper, "R07", rng.choice(venues), rng.uniform(0.85, 0.99))
        for t in rng.sample(topics, 2):
            add(paper, "R08", t, rng.uniform(0.65, 0.9))

    # 合作者干扰边
    for p in persons:
        for q in rng.sample([x for x in persons if x != p], rng.randint(2, 4)):
            add(p, "R10", q, rng.uniform(0.6, 0.85))

    return triples


def build_questions(entities, triples, rng: random.Random):
    by_id = {e["id"]: e for e in entities}
    out = defaultdict(list)
    for t in triples:
        out[(t["head"], t["relation"])].append(t["tail"])

    def follow(start, rels):
        path = []
        cur = start
        for rel in rels:
            tails = out.get((cur, rel), [])
            if not tails:
                return None
            # 对于本数据集中的功能关系，每个 (head, relation) 只有一个尾实体；
            # 非功能关系不会出现在模板路径中。
            if len(tails) != 1:
                return None
            nxt = tails[0]
            path.append((cur, rel, nxt))
            cur = nxt
        return path

    all_questions = []
    qid = 0
    for template_id, hop, start_type, answer_type, rels, text_fn in TEMPLATES:
        candidates = []
        for e in entities:
            if e["type"] != start_type:
                continue
            path = follow(e["id"], rels)
            if not path:
                continue
            answer = path[-1][2]
            if by_id[answer]["type"] != answer_type:
                continue
            text = text_fn(e)
            candidates.append((text, e, path, answer))
        rng.shuffle(candidates)
        for text, e, path, answer in candidates[:30]:
            qid += 1
            all_questions.append({
                "id": f"Q{qid:04d}",
                "question": text,
                "start": e["id"],
                "hop": hop,
                "template": template_id,
                "answer_type": answer_type,
                "gold_answer": answer,
                "gold_answer_name": by_id[answer]["name"],
                "gold_path": [
                    {"head": h, "relation": r, "tail": t} for h, r, t in path
                ],
            })

    # 每个跳数 150 道，前 50 为开发集，后 100 为测试集
    dev, test = [], []
    for hop in (1, 2, 3):
        subset = [q for q in all_questions if q["hop"] == hop]
        rng.shuffle(subset)
        dev.extend(subset[:50])
        test.extend(subset[50:150])

    for i, q in enumerate(dev, 1):
        q["id"] = f"D{i:04d}"
    for i, q in enumerate(test, 1):
        q["id"] = f"T{i:04d}"
    return dev, test


def main():
    rng = random.Random(SEED)
    DATA.mkdir(parents=True, exist_ok=True)
    entities = build_entities(rng)
    triples = build_triples(entities, rng)
    dev, test = build_questions(entities, triples, rng)

    kg = {
        "meta": {
            "name": "Academic-KG",
            "description": "课程项目合成的学术领域知识图谱，人物、机构、论文均不对应真实事实。",
            "seed": SEED,
            "n_entities": len(entities),
            "n_relations": len(RELATIONS),
            "n_triples": len(triples),
        },
        "entities": entities,
        "relations": RELATIONS,
        "triples": triples,
    }
    (DATA / "kg_academic.json").write_text(
        json.dumps(kg, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (DATA / "questions_dev.json").write_text(
        json.dumps({"meta": {"n": len(dev)}, "questions": dev}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (DATA / "questions_test.json").write_text(
        json.dumps({"meta": {"n": len(test)}, "questions": test}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    from collections import Counter
    stats = {
        "entities": len(entities),
        "entity_types": Counter(e["type"] for e in entities),
        "triples": len(triples),
        "relations": Counter(t["relation"] for t in triples),
        "dev": len(dev),
        "test": len(test),
        "hop_counts": Counter(q["hop"] for q in dev + test),
    }
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
