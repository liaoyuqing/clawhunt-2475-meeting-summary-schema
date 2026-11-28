# 会后总结输出 Schema v1 · 字段说明表

- Schema 文件：`schemas/ops/meeting_summary.v1.json`
- 规范版本：JSON Schema draft 2020-12
- 注册表登记：`schemas/registry.json` 中的 `ops.meeting_summary` / 1.0.0 / status=active
- 消费方：S5-GW 模型网关入队后由模型产出 → 结构校验 → AI 复核队列
- 生效规则：**校验通过的内容只进复核队列，不得直接对外发送**

## 一、口径约定

1. **Schema 管结构、linter 管语义。** Schema 只能校验形态（片段编号是不是 P 加三位数字），无法确认该编号在本次会议里真实存在、也无法判断金额是不是模型自己算的。这两类放在 `validator/linter.py`，输出形态与 `lint_issues` 一致。
2. **一切对象 `additionalProperties: false`。** 多写一个字段就是校验失败，避免模型悄悄加字段。
3. **片段编号（segment_ids）是溯源凭证。** 所有结论性内容都必须挂到原始片段上，至少 1 项，形态 `^P[0-9]{3}$`（如 `P001`）。没有片段支撑的结论不得进入文档。
4. **人名一律代号化。** 责任人写 `S1` 这类代号，未指派写固定串「待确认」，**不得写真实姓名**。代号与姓名的对照由系统在入队前写入 `speaker_legend`，模型不输出该字段。
5. **日期要么是 ISO 8601 date，要么是固定串「待确认」。** 不接受「下周三」「十一月十二号」这类自由文本。
6. **金额只许原样引用。** 纪要里出现的金额必须能在原始片段文本里逐字找到，AI 不做加减乘除、不做单位换算、不做汇率折算。这条由 linter 的 `AMOUNT_NOT_CALCULATED` 检查兜底。
7. **样例全部虚构。** `samples/` 下 10 份样例的会议名、企业名、人名、金额均为虚构，不含任何真实个人信息或企业信息。

## 二、顶层字段

| 字段 | 类型 | 必填 | 约束 | 说明 |
| --- | --- | --- | --- | --- |
| `meeting` | object | 是 | 见下表 | 会议基本信息 |
| `overview` | string | 是 | `maxLength: 300` | 整场会议摘要，上限 300 字 |
| `key_points` | array | 是 | `minItems: 1` | 关键要点，至少 1 条 |
| `decisions` | array | 是 | 可为空数组 | 已形成的决议 |
| `action_items` | array | 是 | 可为空数组 | 行动项 |
| `resource_leads` | array | 是 | 可为空数组 | 对接线索（需求侧 / 供给侧） |
| `open_questions` | array | 是 | 可为空数组 | 未决问题 |
| `confidentiality` | object | 是 | 见下表 | 保密标记 |
| `speaker_legend` | object | **否** | `propertyNames: ^S[0-9]+$`，值为字符串 | 说话人代号与姓名对照。**由系统入队前写入，模型不输出**，故不列入 `required` |
| `lint_issues` | array | **否** | 每项 `{code, path, message}` | 校验器回填的业务级 lint 结果，模型不输出 |

顶层 `required` 恰好 8 项：`meeting` `overview` `key_points` `decisions` `action_items` `resource_leads` `open_questions` `confidentiality`。`speaker_legend` 与 `lint_issues` 不在其中，这是硬约束：前者由系统写入，后者由校验器回填，都不该由模型产出。

## 三、子对象字段

### meeting

| 字段 | 类型 | 必填 | 约束 | 示例 |
| --- | --- | --- | --- | --- |
| `title` | string | 是 | `minLength: 1`，`maxLength: 80` | `星岚科技 会员权益对接第一次沟通` |
| `date` | string | 是 | `oneOf`：`format: date` 且形态 `^[0-9]{4}-[0-9]{2}-[0-9]{2}$`，或固定串「待确认」 | `2026-11-12` |
| `type` | string | 是 | `enum`：`客户拜访` / `内部周会` / `资源对接` / `招商洽谈` / `其他` | `客户拜访` |

### overview

单个字符串，`maxLength: 300`。没有 `minLength`，允许「本次沟通未形成结论」这类极短摘要。

### key_points[] / decisions[] / open_questions[]

| 字段 | 类型 | 必填 | 约束 |
| --- | --- | --- | --- |
| `text` | string | 是 | key_points `maxLength: 120`；decisions 与 open_questions `maxLength: 200` |
| `segment_ids` | array | 是 | `minItems: 1`，每项 `^P[0-9]{3}$` |

### action_items[]

| 字段 | 类型 | 必填 | 约束 | 示例 |
| --- | --- | --- | --- | --- |
| `task` | string | 是 | `maxLength: 80` | `输出只读接口字段清单与字段口径说明` |
| `owner_code` | string | 是 | `oneOf`：`^S[0-9]+$` 或固定串「待确认」 | `S1` |
| `due` | string | 是 | `oneOf`：`format: date` 或固定串「待确认」 | `2026-11-20` |
| `priority` | string | 是 | `enum`：`高` / `中` / `低` | `高` |
| `segment_ids` | array | **是** | `minItems: 1`，`^P[0-9]{3}$` | `["P002"]` |

`segment_ids` 在 `action_items` 里是 `required` 的一员 —— 这是验收标准第 1 条的直接落点：少写这个字段，校验必须在 `/action_items/{i}` 上报 `required`。

### resource_leads[]

| 字段 | 类型 | 必填 | 约束 | 示例 |
| --- | --- | --- | --- | --- |
| `kind` | string | 是 | `enum`：`需求` / `供给` | `供给` |
| `description` | string | 是 | `maxLength: 120` | `华东区域常温仓配，每月 20 托盘起订。` |
| `speaker_code` | string | 是 | `^S[0-9]+$` | `S5` |
| `segment_ids` | array | 是 | `minItems: 1`，`^P[0-9]{3}$` | `["P021"]` |

`kind` 的语义：`需求` 表示对方存在某项需求、`供给` 表示对方能提供某项资源。两类共用同一套字段，仅以此字段区分方向。

### confidentiality

| 字段 | 类型 | 必填 | 约束 | 示例 |
| --- | --- | --- | --- | --- |
| `has_confidential` | boolean | 是 | — | `false` |
| `confidential_segment_ids` | array | 是 | 每项 `^P[0-9]{3}$`；`has_confidential=false` 时必须为空数组 | `[]` |

后一条用 `if/then` 表达：`has_confidential` 为 `false` 时，`confidential_segment_ids` 的 `maxItems` 收窄到 0。这样「标了不涉密却登记了涉密片段」这种自相矛盾的输出会被直接拦下。

### speaker_legend（系统字段，模型不输出）

对象，键必须匹配 `^S[0-9]+$`，值为非空字符串：

```json
{ "S1": "平台组 产品负责人", "S2": "平台组 交付负责人", "S3": "招商一组" }
```

该字段的值可能是真实姓名，属于敏感信息，**因此只允许系统在入队前写入**：模型既不产出它，也不在 `solution_text`、日志或样例里出现真实姓名。完整示例见 `samples/speaker_legend_example.json`。

### lint_issues（校验器回填，模型不输出）

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `code` | string | 是 | 问题码，取值见下表 |
| `path` | string | 是 | 出问题的位置，JSON Pointer 形态 |
| `message` | string | 是 | 面向复核人员的一句话说明 |

linter 目前产出四类问题码：

| code | 触发条件 | 处置 |
| --- | --- | --- |
| `SEGMENT_ID_UNKNOWN` | 片段编号不在本次会议的片段集合内 | 打回复核，疑似编造溯源 |
| `OWNER_CODE_LOOKS_LIKE_NAME` | `owner_code` 命中 2–4 个汉字的姓名形态 | 换成代号或「待确认」 |
| `AMOUNT_NOT_CALCULATED` | 结论里的金额未在原始片段文本中原样出现 | 打回，禁止 AI 计算金额 |
| `SPEAKER_CODE_NOT_IN_LEGEND` | `speaker_code` 不在给定的 `speaker_legend` 中 | 补代号表或改代号 |

## 四、校验层级与判定顺序

1. **结构校验**（`validator.validate`）：draft 2020-12 + `FormatChecker`。失败即拒绝入队，错误以 JSON Pointer 定位。
2. **业务 lint**（`validator.linter`）：结构通过后跑语义检查，问题回填到 `lint_issues`，进复核队列由人工判断。
3. **注册表一致性**（`validator.registry`）：网关加载 Schema 前校验 `schema_id` 唯一、`path` 存在、`$schema` 与登记的 draft 一致、系统字段不在 `required` 内。

## 五、与上下游的对接点

| 方向 | 接口 | 当前状态 |
| --- | --- | --- |
| 上游 S5-GW 模型网关 | 入队时写入 `speaker_legend`，模型产出其余字段 | **接口桩**：本仓库不接模型，只提供契约与校验；网关调用 `validate_document` 后再入复核队列 |
| 下游 AI 复核队列 | 接收结构合法 + lint 结果的文档 | **接口桩**：复核队列的投递接口不在本单范围，README 已写明对接点 |

Schema 不依赖任何网络、数据库或密钥，纯文件 + 纯函数，可在离线环境完全复现。
