"""linter 业务级语义检查（Schema 管不到的部分）。"""

from __future__ import annotations

from validator.linter import (
    AMOUNT_NOT_CALCULATED,
    OWNER_CODE_LOOKS_LIKE_NAME,
    SEGMENT_ID_UNKNOWN,
    SPEAKER_CODE_NOT_IN_LEGEND,
    lint_document,
)
from tests.helpers import INVALID_DIR, VALID_DIR, load_sample

SEGMENTS = {
    "P001": "对方现有会员数据存放在自建系统，愿以只读接口方式提供会员等级与积分两个字段。",
    "P002": "只读接口接入会员等级与积分，试点期不做双向同步。",
    "P003": "试点选在城南与滨江两家门店，覆盖约 3000 名会员。",
    "P004": "对方要求所有对接数据不出私有云，不接受任何境外中转。",
    "P005": "试点期结束后按门店数计费，双方尚未统一口径。",
    "P006": "对方可提供两家门店的场地用于试点期联合活动。",
}


def test_lint_document_clean_on_valid_sample():
    """合法样例（片段全部存在、金额未出现）不应产生任何 lint。"""
    document = load_sample(VALID_DIR / "01-customer-visit.json")
    assert lint_document(document, known_segments=SEGMENTS, segment_texts=SEGMENTS) == []


def test_unknown_segment_reference_reported():
    """切片编号不在片段集合里 → SEGMENT_ID_UNKNOWN。"""
    document = load_sample(VALID_DIR / "01-customer-visit.json")
    document["key_points"][0]["segment_ids"] = ["P999"]
    issues = lint_document(document, known_segments=SEGMENTS)
    codes = {item["code"] for item in issues}
    assert SEGMENT_ID_UNKNOWN in codes
    hit = [item for item in issues if item["code"] == SEGMENT_ID_UNKNOWN][0]
    assert hit["path"] == "/key_points/0/segment_ids"


def test_owner_code_chinese_name_flagged():
    """AC2 的语义侧补充：中文姓名形态即便绕过结构校验也会被 linter 点名。"""
    document = load_sample(INVALID_DIR / "02-owner-code-chinese-name.json")
    issues = lint_document(document, known_segments=set(SEGMENTS))
    hit = [item for item in issues if item["code"] == OWNER_CODE_LOOKS_LIKE_NAME]
    assert hit, issues
    assert hit[0]["path"] == "/action_items/0/owner_code"
    assert "周明远" in hit[0]["message"]


def test_owner_code_pending_value_not_flagged():
    """「待确认」是合法取值，不是姓名，不得误报。"""
    document = load_sample(VALID_DIR / "01-customer-visit.json")
    owners = [item["owner_code"] for item in document["action_items"]]
    assert "待确认" in owners
    issues = lint_document(document, known_segments=set(SEGMENTS))
    assert [item for item in issues if item["code"] == OWNER_CODE_LOOKS_LIKE_NAME] == []


def test_amount_outside_source_text_flagged():
    """金额不在原文片段里 → 说明模型自己算过账，AMOUNT_NOT_CALCULATED。"""
    document = load_sample(VALID_DIR / "01-customer-visit.json")
    document["action_items"][0]["task"] = "输出只读接口字段清单（预估 120 万元）"
    issues = lint_document(document, known_segments=set(SEGMENTS), segment_texts=SEGMENTS)
    hit = [item for item in issues if item["code"] == AMOUNT_NOT_CALCULATED]
    assert hit, issues
    assert "120万元" in hit[0]["message"]


def test_amount_copied_verbatim_not_flagged():
    """原文照抄的金额不报错：原文里有 3000 名会员，行动项照抄同一写法。"""
    document = load_sample(VALID_DIR / "01-customer-visit.json")
    document["action_items"][1]["task"] = "与对方确认两家试点门店 3000 名会员的数量基线"
    issues = lint_document(document, known_segments=set(SEGMENTS), segment_texts=SEGMENTS)
    assert [item for item in issues if item["code"] == AMOUNT_NOT_CALCULATED] == []


def test_speaker_code_missing_from_legend():
    """给了代号表时，不在表里的说话人代号要被点名。"""
    document = load_sample(VALID_DIR / "01-customer-visit.json")
    legend = {"S1": "平台组 A", "S2": "平台组 B"}
    issues = lint_document(document, known_segments=set(SEGMENTS), legend=legend)
    codes = [item for item in issues if item["code"] == SPEAKER_CODE_NOT_IN_LEGEND]
    assert codes, issues
    assert codes[0]["path"].startswith("/resource_leads/")


def test_lint_issue_shape_matches_schema():
    """lint_issues 回填形态必须符合 Schema 里的 lint_issues 定义（code/path/message 三键）。"""
    document = load_sample(INVALID_DIR / "02-owner-code-chinese-name.json")
    issues = lint_document(document, known_segments=set(SEGMENTS))
    assert issues
    for item in issues:
        assert set(item) == {"code", "path", "message"}
        assert all(isinstance(value, str) for value in item.values())
