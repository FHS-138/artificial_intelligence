# KG-HybridQA：知识图谱多跳推理演示系统

《人工智能》课程期末项目。系统围绕“知识图谱多跳推理”任务，把 **A\* / MCTS 路径搜索、遗传算法精炼、语义引导、小样本路径校准、对比式证据校验** 放在同一个可运行的前后端系统中，并提供可复现的对比、消融与噪声证据实验。

> 数据说明：项目使用的学术知识图谱由程序合成，包含 660 个实体、11 种关系、3,319 条三元组。人物、机构、论文题目均不对应真实世界事实，仅用于算法对比与系统演示。

## 1. 运行环境

- Python 3.10 及以上（开发与测试环境为 Python 3.12）
- 现代浏览器（Chrome / Edge / Firefox）
- **Web 系统不需要安装任何第三方 Python 包**，后端只使用标准库 `http.server`
- 只有在重新生成图表/报告时，才需要 `Pillow` 与 `python-docx`（见 `requirements-report.txt`）

```bash
cd kg_hybrid_qa
python app.py --port 8000
```

浏览器打开：<http://127.0.0.1:8000>

如果 8000 端口已被占用，可改用：

```bash
python app.py --port 8010
```

## 2. 一键复现实验

```bash
python scripts/generate_data.py       # 重新生成合成图谱与问题（可选）
python scripts/run_experiment.py      # 运行对比、消融、噪声实验，约十几秒
python scripts/make_figures.py        # 重新生成报告图（需要 Pillow）
python scripts/build_report.py        # 重新生成报告 DOCX（需要 python-docx）
```

输出：

- `results/experiment_results.json`：完整指标、校准权重、案例
- `results/results.md`：Markdown 表格
- `results/calibrators.json`：训练好的逻辑回归与 Platt 缩放参数（Web 服务直接加载）

## 3. 系统功能

### 3.1 智能问答

- 输入自然语言问题，后端完成实体链接、跳数估计、答案类型识别与关系线索抽取。
- 可选推理方法：混合框架、A\*、MCTS、BFS、RAG 检索基线。
- 可开关：语义引导、遗传算法、小样本校准、对比检索、证据校验。
- 输出答案、置信度、推理路径、逐条证据、搜索统计与候选路径列表。
- “对比实验”按钮会在同一问题上跑 7 个配置，便于观察方法差异。

### 3.2 图谱浏览

- 按实体名检索实体，查看实体类型、描述与出边三元组。
- 支持随机实体，便于演示图谱结构。

### 3.3 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查 |
| GET | `/api/meta` | 数据规模、示例问题、方法列表 |
| GET | `/api/random_question` | 随机测试问题（含演示参考答案） |
| GET | `/api/entity_search?q=` | 实体检索 |
| GET | `/api/entity?id=` | 实体出边 |
| POST | `/api/answer` | 单方法推理 |
| POST | `/api/compare` | 多方法对比 |

`POST /api/answer` 请求体示例：

```json
{
  "question": "康夏轩的导师就职于哪所机构？",
  "method": "hybrid",
  "use_semantic": true,
  "use_ga": true,
  "use_calibration": true,
  "use_contrastive": true,
  "use_verification": true
}
```

## 4. 目录结构

```text
kg_hybrid_qa/
├─ app.py                       # 标准库 Web 后端 + 静态文件服务
├─ requirements.txt             # Web 系统无第三方依赖
├─ requirements-report.txt      # 重新生成图表/报告时使用
├─ kgqa/
│  ├─ graph.py                  # 知识图谱数据结构、实体链接
│  ├─ nlu.py                    # 问题理解：跳数、答案类型、关系线索
│  ├─ semantic.py               # 语义引导（字符 n-gram TF-IDF 离线替代）
│  ├─ search.py                 # BFS、A*、MCTS、遗传算法
│  ├─ features.py               # 路径特征与未校准打分
│  ├─ calibration.py            # 逻辑回归、Platt 缩放、ECE
│  ├─ retrieval.py              # 证据语料、对比检索、证据校验
│  ├─ baselines.py              # RAG 束搜索基线
│  ├─ models.py                 # Path / SearchStats
│  └─ pipeline.py               # 混合推理主流程
├─ web/
│  ├─ index.html                # 前端页面
│  ├─ style.css                 # 样式
│  └─ app.js                    # 交互逻辑
├─ data/
│  ├─ kg_academic.json          # 合成学术知识图谱
│  ├─ questions_dev.json        # 150 道开发集
│  └─ questions_test.json       # 300 道测试集
├─ scripts/
│  ├─ generate_data.py          # 数据生成
│  ├─ run_experiment.py         # 实验脚本
│  ├─ make_figures.py           # 报告图（Pillow）
│  └─ build_report.py           # 报告 DOCX（python-docx）
├─ results/
│  ├─ experiment_results.json
│  ├─ results.md
│  └─ calibrators.json
├─ docs/
│  
└─ README.md
```

## 5. 方法要点

1. **问题理解**：最长别名匹配做实体链接；按关系线索扫描估计跳数；按疑问词判断答案类型。
2. **语义引导**：对候选关系做字符 n-gram TF-IDF 相似度计算，经 softmax 得到关系分布；该模块通过统一的 `SemanticScorer` 接口接入，可替换为真实大模型。
3. **混合搜索**：A\* 用置信度与语义概率构造代价，MCTS 用 PUCT 有偏采样，遗传算法以关系序列为染色体，在候选路径池上做交叉、变异与修复。
4. **小样本校准**：在 150 道开发集上抽取路径级特征（语义均值、最小语义概率、平均置信度、路径长度、实体度数、证据分数等），训练带 L2 正则的逻辑回归，再做一维 Platt 缩放得到答案级置信度。
5. **证据校验**：构建“头实体 + 关系 + 尾实体”的文本证据语料，用 TF-IDF 检索；对候选路径做正负证据对比；生成阶段只采纳与图谱一致的三元组作为证据，冲突证据回退到图谱路径。

## 6. 主要实验结果

测试集 300 道（1/2/3 跳各 100 道）：

| 方法 | Hits@1 | 路径 F1 | 平均访问实体数 | ECE |
|---|---:|---:|---:|---:|
| BFS | 0.873 | 0.877 | 53.9 | 0.357 |
| A* | 0.877 | 0.880 | 47.1 | 0.360 |
| MCTS | 0.727 | 0.724 | 26.6 | 0.254 |
| A*+语义 | 1.000 | 1.000 | 52.8 | 0.268 |
| MCTS+语义 | 0.997 | 0.997 | 22.1 | 0.268 |
| RAG | 0.903 | 0.907 | 16.7 | 0.449 |
| **Hybrid** | **1.000** | **1.000** | 40.0 | **0.042** |

消融实验（测试集）：

| 设置 | Hits@1 | 路径 F1 | 平均访问实体数 | ECE |
|---|---:|---:|---:|---:|
| 完整框架 | 1.000 | 1.000 | 40.0 | 0.042 |
| 去语义引导 | 0.997 | 0.997 | 36.3 | 0.045 |
| 去遗传算法 | 1.000 | 1.000 | 39.8 | 0.042 |
| 去小样本校准 | 0.923 | 0.936 | 39.9 | 0.183 |
| 去对比检索 | 0.997 | 0.997 | 40.0 | 0.039 |

噪声证据实验（在干净语料上额外加入 655 条错误三元组证据，约 20%）：

| 设置 | Hits@1 | 错误证据率 |
|---|---:|---:|
| RAG（噪声证据） | 0.703 | 0.190 |
| Hybrid（无校验） | 0.990 | 0.107 |
| Hybrid（有校验） | 0.990 | 0.000 |

结论：在本合成数据上，**小样本校准是完整框架准确率提升的主要来源**；**语义引导在单独 A\* 上提升显著**（0.877 → 1.000），但在完整框架中，校准器与其他特征已经能补偿大部分语义信号，去掉语义只下降 0.3 个百分点；**遗传算法没有带来可测的准确率提升**，是当前配置下最可能冗余的模块。噪声实验表明，证据校验能显著降低“采纳与图谱冲突的证据”的比例。

## 7. 演示视频

在docs/文件夹里面

## 8. 已知局限

- 知识图谱与问题均为程序合成，规模较小，结论不能直接外推到 WebQSP、ComplexWebQuestions 等真实数据集。
- 课程环境没有稳定的大模型 API，语义引导使用轻量字符 n-gram 先验替代；系统接口可替换为真实大模型，但本文未评测具体大模型。
- 遗传算法的适应度函数在搜索阶段依赖校准器，校准器在开发集上训练；在真实低资源场景中需要更严格的交叉验证。
- 证据语料由三元组模板生成，文本形态较单一；真实 RAG 场景需要处理段落级、带噪声的长文本。
- 前端未使用图布局库，图谱浏览以实体出边列表为主。

## 9. 提交说明

- 报告：`202425310604_冯焕珊_知识图谱多跳推理混合路径搜索.docx`
- 源码：上传到 GitHub 
- 演示视频