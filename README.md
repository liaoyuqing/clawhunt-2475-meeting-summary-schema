# clawhunt-2475-meeting-summary-schema

会后总结的结构化输出契约：一份 JSON Schema（draft 2020-12）、10 份虚构样例、一个校验工具包与 45 条自动化用例。

用一句话说清本仓库要解决的问题：**让「会后总结」这份由模型产出的结构化文档，能够在入队前后被机器判定「结构对不对、溯源真不真、金额有没有被 AI 算过」**，校验通过的内容只进人工复核队列，绝不直接对外发送。

## 一、这份 Schema 管什么

会后总结的字段分七块：会议信息、摘要、关键要点、决议、行动项、对接线索、未决问题，外加一个保密标记。每一项结论性内容都必须挂 `segment_ids`（原始语音片段的编号），这是整套契约的溯源基石：**没有片段支撑的结论不允许进入文档**。

两份「系统字段」刻意不在 `required` 里：

| 字段 | 谁写 | 为什么模型不写 |
| --- | --- | --- |
| `speaker_legend` | 系统在入队前写入 | 值是真实姓名，属敏感信息，不能由模型产出 |
| `lint_issues` | 校验器在校验后回填 | 是校验结果本身，不能在生成阶段由模型自己填写 |

## 二、依赖与运行环境

只依赖 Python 3.11+ 与 `jsonschema`，不依赖数据库、不依赖网络、不依赖任何密钥，离线可完整复现。

```
python --version
# 预期：Python 3.11.x

pip install jsonschema pytest
# 预期：Successfully installed jsonschema-4.x pytest-8.x
```

本仓库实测使用的版本：Python 3.11.9、jsonschema 4.26.0、pytest 9.2.0。版本下限写在 `pyproject.toml` 里（`jsonschema>=4.20`，`requires-python = ">=3.11"`）。

## 三、跑测试

在仓库根执行：

```
python -m pytest -q
```

预期输出（实测原文，见 `docs/checks/pytest.log`）：

```
.............................................                            [100%]
45 passed in 0.35s
```

（末行耗时随机器不同略有浮动，用例数与通过数固定为 45；原始输出见 `docs/checks/pytest.log`。）

## 四、单独跑一次校验

```
python -m validator samples/valid
# 预期：5 行 PASS，退出码 0

python -m validator samples/invalid
# 预期：5 行 FAIL，每行带 json_path 与 validator，退出码 1
```

单份样例也能跑：

```
python -m validator samples/invalid/01-action-item-missing-segment-ids.json
# 预期：FAIL samples/invalid/01-action-item-missing-segment-ids.json json_path=/action_items/0 validator=required
```

## 五、生成证据日志

```
python tools/run_checks.py
# 预期：wrote docs/checks/ac1-missing-segment-ids.log (11 lines) 等 5 行
```

日志里的每个数字都是脚本现算的，没有手写值。

## 六、目录结构

```
schemas/
  ops/meeting_summary.v1.json   主交付物：draft 2020-12 Schema
  registry.json                 注册表：schema_id → 路径 / 版本 / 状态
samples/
  valid/01-05.json              5 份合法虚构样例
  invalid/01-05.json            5 份非法样例（每份只坏一处）
  expected_errors.json          每份非法样例的期望失败点（路径 + 关键字）
  speaker_legend_example.json   系统字段 speaker_legend 的示例
validator/
  validate.py                   结构校验（Draft202012Validator + FormatChecker）
  linter.py                     业务级语义 lint
  registry.py                   注册表加载与一致性校验
  __main__.py                   命令行入口
tools/run_checks.py             生成 docs/checks 下的证据日志
docs/fields.md                  字段说明表
docs/checks/*.log               机器可读的验收证据
tests/                          45 条用例
```

## 七、10 份样例各坏在哪

| 样例 | 判定 | 坏点 | 期望失败位置 / 关键字 |
| --- | --- | --- | --- |
| `valid/01-customer-visit.json` | 通过 | — | — |
| `valid/02-internal-weekly.json` | 通过 | 日期为「待确认」、决议为空、含涉密片段 | — |
| `valid/03-resource-matching.json` | 通过 | 需求与供给两类线索各一条 | — |
| `valid/04-investment-talk.json` | 通过 | 带完整 `speaker_legend` 与 `lint_issues` | — |
| `valid/05-misc-minimal.json` | 通过 | 除 key_points 外全部空数组（最小合法形态） | — |
| `invalid/01-action-item-missing-segment-ids.json` | 失败 | 行动项缺 `segment_ids` | `/action_items/0` / `required` |
| `invalid/02-owner-code-chinese-name.json` | 失败 | `owner_code` 写成真实姓名形态 | `/action_items/0/owner_code` / `oneOf` |
| `invalid/03-segment-id-pattern.json` | 失败 | 片段编号 `P01` 不足三位 | `/key_points/1/segment_ids/0` / `pattern` |
| `invalid/04-overview-too-long.json` | 失败 | 摘要 301 字，超 300 上限 | `/overview` / `maxLength` |
| `invalid/05-confidential-flag-mismatch.json` | 失败 | 标不涉密却登记了涉密片段 | `/confidentiality/confidential_segment_ids` / `maxItems` |

每份非法样例**只坏一处**，并且 `samples/expected_errors.json` 里声明了该处的 JSON Pointer 与命中关键字；测试逐份比对「声明」与「实测」，5 行全部相等。

## 八、两条容易踩的规范细节

**1. `format: date` 在 draft 2020-12 里默认不校验。** 规范把 `format` 定义为注解而非断言，所以 `2026-13-45` 这种日期会被静默放过。必须显式挂 `FormatChecker`：

```python
return Draft202012Validator(schema, format_checker=FormatChecker())
```

`tests/test_format_date.py` 里有一对正反对照：挂上 `FormatChecker` 时非法日期被拦，不挂时同一份文档被放过 —— 证明生效的是我们显式加的那一层，而不是库的默认行为。

**2. `oneOf` 的两个分支必须结构互斥。** 若「date 分支」只写 `{"type":"string","format":"date"}`，那么 `待确认` 会同时满足 date 分支和常量分支（format 不强制时），`oneOf` 反而报错。所以 date 分支额外带了形态约束：

```json
"oneOf": [
  { "type": "string", "format": "date", "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$" },
  { "const": "待确认" }
]
```

## 九、Schema 与 linter 的分工

| 层 | 能回答的问题 | 不能回答的问题 |
| --- | --- | --- |
| Schema | 字段在不在、类型对不对、长度超没超、枚举值合不合法、片段编号形态对不对 | 片段编号是否真实存在于本次会议 |
| linter | 片段是否真实存在、人名形态、金额是否原样引用、代号是否在代号表里 | 内容对不对、结论是否成立（这是人工复核的事） |

金额这条特别说明：**AI 不做任何金额计算**。纪要里出现的金额必须能在原始片段文本里逐字找到，找不到就报 `AMOUNT_NOT_CALCULATED`，不做单位换算、不做汇率折算、不做加总。

## 十、与上下游的对接点

| 方向 | 对接内容 | 当前实现 |
| --- | --- | --- |
| 上游 S5-GW 模型网关 | 入队前写入 `speaker_legend`；模型产出其余字段 | **接口桩**：本仓库只提供契约与校验，不含模型调用 |
| 下游 AI 复核队列 | 接收「结构合法 + lint 结果」的文档 | **接口桩**：投递接口不在本单范围，网关侧调用 `validator.validate_document` 与 `validator.lint_document` 后自行投递 |

依赖 S5-GW 的部分一律用接口桩先行的原因：网关与复核队列不在本单范围内，本单只交付契约与校验这一层，避免把未定型的下游接口固化成依赖。

## 十一、数据与保密

- 仓库内全部会议名、企业名、人名、金额均为虚构，不含任何真实个人信息或企业信息。
- 仓库不含任何凭证；所有示例都不需要密钥即可运行。
- `speaker_legend` 的示例值使用岗位化描述（如「招商一组」），不使用真实姓名。
- 交付物中不出现客户名称。

## 十二、字段说明

完整的字段表（中文名 / 类型 / 必填 / 约束 / 示例）见 [docs/fields.md](docs/fields.md)。
