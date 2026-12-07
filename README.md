# 转写稿后处理模块（标点恢复 / 口语词删减 / 数字规范 / 热词纠正）

个人 IP 内容助手 · 会员空间平台 AI 辅助工具。
把 ASR 转写分段做规则与本地模型结合的后处理：**`raw_text` 永不修改**，结果写入 `text`，
每段输出改动摘要，结果固定为草稿（`review_state = pending_review`），进入复核队列，不直接对外发送。

全部测试数据为虚构句子，不含任何真实个人信息或企业信息。

---

## 1. 快速开始

```bash
git clone <本仓库地址>
cd <仓库目录>
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt

# 跑全部单元测试
python -m pytest tests -q

# 重新生成交付证据（JSON 报告 + PNG 对照图）
python scripts\make_evidence.py

# 启动接口服务（可选；监听地址与端口由部署方通过环境变量指定）
python -m uvicorn transcript_postprocess.api:app --host $env:API_HOST --port $env:API_PORT
```

Python 3.11+。除接口层外，核心包**零第三方依赖**；`pypinyin` 为可选增强（缺失时自动回退内置拼音表）。

---

## 2. 目录结构

```
transcript_postprocess/
  models.py            数据模型：Segment / Correction / SegmentSummary / SegmentResult / ProcessResult
  config.py            配置模型：四类规则各自的开关与参数
  pinyin.py            拼音后端：pypinyin 优先，内置常用字表兜底
  engine.py            后处理引擎：规则编排、corrections 与改动摘要
  api.py               FastAPI 接口层（可选）
  rules/
    punctuation.py      规则一 标点恢复
    filler.py          规则二 口语填充词与连续重复删减
    number.py          规则三 数字规范（只格式化，不换算）
    hotword.py         规则四 热词纠正（拼音同音判定）
config/
  postprocess.example.json   总配置示例（四类开关 + 词表）
  fillers.example.json        口语词表示例
  hotwords.example.json       热词表示例
tests/
  fixtures/cases.json         38 条虚构测试句（含期望输出与期望规则）
  test_cases_ac1.py           验收标准 1
  test_raw_text_ac2.py        验收标准 2
  test_hotword_ac3.py         验收标准 3
  test_switches_ac4.py        验收标准 4
  test_rules.py               规则级边界用例
  test_summary.py             改动摘要与草稿状态
  test_config_and_pinyin.py   配置与拼音后端
  test_api.py                 接口层
scripts/make_evidence.py     生成 evidence/ 下的报告与对照图
evidence/                    真实运行产出的证据文件
```

---

## 3. 四类规则

每类规则都有**独立开关**（`enabled`），关闭后该类规则不产生任何改动。

| 规则 | 开关 | 输入 | 输出 | 关键行为 |
| --- | --- | --- | --- | --- |
| 标点恢复 | `punctuation.enabled` | 停顿标记、并列话语标记 | 逗号 / 问号 / 句号 | 疑问判定按「句末语气词 → 情态疑问词 → 一般疑问词」优先级；否定句用 `question_blockers` 排除 |
| 口语词删减 | `filler.enabled` | 嗯 / 啊 / 呃 / 哦、连续重复 | 文本 | **不改动时间戳**；`protected_terms` 保护固定词组；连续重复折叠为一个 |
| 数字规范 | `number.enabled` | 二零二五年、百分之三十 | 2025 年、30% | 金额**只格式化不换算**，单位字样原样保留；AI 不做任何金额计算 |
| 热词纠正 | `hotword.enabled` | 同音误识 | 项目级热词 | 候选窗口与热词**字数必须相同**，逐位拼音命中率 ≥ `min_similarity` 才纠正 |

### 3.1 规则顺序

`口语词删减 → 数字规范 → 热词纠正 → 标点恢复`。
先做删减与替换，最后补标点，保证句末标点落在最终文本上。

### 3.2 数字规范的边界（重要）

需求明确「涉及金额的表述只做格式化，不做任何换算，AI 不计算金额」，因此：

- `三万元` → `3 万元`（阿拉伯化 + 千分位，**单位保留**，绝不写成 `30,000 元`）；
- `预算三百五十万元` → `预算350 万元`（`万` 是原单位，保留，不折算成 `元`）；
- `两万五千元` → `两万五千元`（`万` 嵌在数字中间，改写会隐含换算，整串不改）；
- `求解二元一次方程` → 不变（金额后紧跟技术词汇时不当作金额）；
- 模块内**没有**汇率、折扣、合计、比例换算等任何计算逻辑。

### 3.3 热词纠正的判定方式

候选窗口与热词**字数必须相同**，再逐位比较拼音音节，命中率 = 命中位数 / 热词字数，
达到 `min_similarity`（默认 0.85）即纠正。例：`示例科级` 与 `示例科技` 逐位同音，命中率 1.00，判定为同音误识。

`aliases` 走精确替换，不经过相似度判定，用于处理「同音但不是同一个词」的情况。

### 3.4 拼音后端

- `pinyin_backend = "auto"`（默认）：有 `pypinyin` 就用 `pypinyin`，没有则回退内置常用字表；
- `pinyin_backend = "pypinyin"`：强制使用 `pypinyin`，缺失时抛错；
- `pinyin_backend = "builtin"`：只用内置常用字表。

内置表只覆盖常用字（数百个），表外字符 `covers()` 返回 False，该窗口不做判定。
本仓库交付时的验证环境装有 `pypinyin 0.55.0`，实际走的是 pypinyin 分支。

---

## 4. 数据模型与输出

```python
from transcript_postprocess import PostProcessor, PostProcessConfig, Segment

config = PostProcessConfig.from_json("config/postprocess.example.json")
processor = PostProcessor(config)
result = processor.process_segment(Segment("s1", "嗯刚才示例科级的同事说二零二五年要完成百分之三十"))

result.raw_text    # 原文，逐字保留
result.text        # 处理结果
result.corrections # [{segment_id, before, after, rule, detail}, ...]
result.summary     # {changed, label, total_changes, counts, items}
result.review_state # "pending_review"，结果仍是草稿
```

批量处理用 `processor.process([...])`，返回 `ProcessResult`，含 `segments`、`corrections`、
`summary`（`segment_count` / `changed_segment_count` / `correction_count` / `corrections_by_rule`）。

---

## 5. 接口（可选）

`transcript_postprocess/api.py` 提供 FastAPI 服务：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/healthz` | 健康检查 |
| POST | `/postprocess` | 批量后处理 |
| POST | `/postprocess/text` | 单段快捷接口 |

**对接点**：本服务不依赖任何其他工单的接口，只依赖本仓库内的 `transcript_postprocess` 包。
工作台侧只需把转写分段按 `segment_id` / `raw_text` / `start_time` / `end_time` / `speaker` 组装后调用即可；
返回值中 `raw_text` 与入参完全一致，调用方可直接做回归断言。
配置由环境变量 `TRANSCRIPT_POSTPROCESS_CONFIG` 指向的 JSON 文件决定，代码内不写死任何密钥；
本服务**不写库**，是否落库、是否对外发送由校对编辑器决定。

---

## 6. 测试

```bash
python -m pytest tests -q
```

本次交付的真实运行结果：**305 passed**（Python 3.11.9 / pytest 8.4.2 / pypinyin 0.55.0）。
证据文件 `evidence/summary.json` 与 `evidence/samples.png` 由 `scripts/make_evidence.py` 真实跑出，
其中 `samples.png` 是四类规则处理前后的对照图（1610×1316 像素）。

测试句集 `tests/fixtures/cases.json` 共 **38 条**虚构句（要求 30 条以上），分布：
数字规范 11 条、口语词删减 9 条、标点恢复 7 条、热词纠正 6 条、混合 5 条。

---

## 7. 已知缺口（请评审重点看这里）

1. **标点恢复是规则桩，不是真实标点模型**。判定依赖停顿标记、并列话语标记与疑问词表；
   长句、嵌套从句、无停顿标记的流水句仍会漏标或标错位置。需求允许「本地标点模型或规则」，本交付只做了规则侧，
   预留了 `PunctuationRule` 的替换点，可后续换成本地标点模型。
2. **拼音相似度只在热词表覆盖的长度上比对**。词表外的同音词不会被纠正；
   同音但语义不同的另一个词（如另一家企业的名字）无法区分，需要靠 `aliases` 精确映射兜底。
3. **多音字按 pypinyin 默认读音判定**。个别专有名词（如姓氏、地名）可能需要人工确认。
4. **内置兜底拼音表覆盖有限**（数百个常用字）。在没有 pypinyin 的环境里，词表外的字不做判定，
   热词纠正的实际覆盖会明显下降。
5. **未做大语料评测**。38 条虚构句只验证功能正确性，没有真实会议转写的分布统计，
   规则在真实口语上的误改率（尤其是标点与数字规则）没有量化数据。
6. **金额规则偏保守**。带量级词的复合金额整串不改写（如 `两万五千元`），
   宁可漏改也不错改；这类表述仍需人工在复核队列里处理。
7. **只有单语（简体中文）**。没有处理繁简混写、英文夹中文、英文标点与中文标点混排。
8. **接口层是薄封装**。没有鉴权、没有限流、没有异步任务队列；生产接入需要按工作台的统一约定补齐。
9. **没有落库与校对编辑器**。本单只交付后处理模块，`corrections` 表结构与复核队列由下游工单承接；
   本仓库用 `corrections` 字段集合表达约定（`segment_id` / `before` / `after` / `rule`）。

---

## 8. 许可与数据说明

- 全部测试句、示例配置、热词表均为**虚构**，不含任何真实个人信息或企业信息；
- 仓库内不含客户名称，不含任何密钥或凭据；
- 核心包无第三方依赖，接口层只用 FastAPI / Pydantic（可选安装）。
