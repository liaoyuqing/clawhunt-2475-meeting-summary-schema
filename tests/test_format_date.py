"""format: date 的生效性证明。

draft 2020-12 规范里 format 是「注解」而非断言，jsonschema 默认不校验它。
不显式挂 FormatChecker 的话，2026-13-45 这种非法日期会被静默放过 —— 这就是本组用例存在的理由。
"""

from __future__ import annotations

from jsonschema import Draft202012Validator

from validator.validate import build_validator, collect_errors, load_schema
from tests.helpers import VALID_DIR, load_sample


def test_invalid_date_rejected_with_format_checker(schema):
    """挂上 FormatChecker 后，非法日期必须被拦（正向证据）。"""
    document = load_sample(VALID_DIR / "01-customer-visit.json")
    document["meeting"]["date"] = "2026-13-45"
    errors = collect_errors(document, build_validator(schema))
    assert errors, "invalid calendar date should be rejected"
    assert errors[0]["json_path"] in {"/meeting/date"}
    assert "format:date" in errors[0]["detail"]


def test_invalid_date_passes_without_format_checker(schema):
    """反向对照：不挂 FormatChecker 时同一份文档会被放过 —— 证明生效的是我们显式挂的那一层。"""
    document = load_sample(VALID_DIR / "01-customer-visit.json")
    document["meeting"]["date"] = "2026-13-45"
    bare = Draft202012Validator(schema)
    assert list(bare.iter_errors(document)) == []


def test_not_a_date_string_rejected(schema):
    """自由文本日期同样必须失败。"""
    document = load_sample(VALID_DIR / "01-customer-visit.json")
    document["meeting"]["date"] = "十一月十二号"
    assert collect_errors(document, build_validator(schema)) != []


def test_pending_literal_accepted(schema):
    """固定中文串「待确认」是合法取值，不得被判非法。"""
    document = load_sample(VALID_DIR / "02-internal-weekly.json")
    assert document["meeting"]["date"] == "待确认"
    assert collect_errors(document, build_validator(schema)) == []


def test_action_item_due_supports_date_and_pending(schema):
    """due 同样走 date-or-pending 联合类型：合法日期与「待确认」都要过，非法日期要拦。"""
    validator = build_validator(schema)
    document = load_sample(VALID_DIR / "01-customer-visit.json")
    dues = [item["due"] for item in document["action_items"]]
    assert any(due == "待确认" for due in dues)
    assert any(due != "待确认" for due in dues)
    assert collect_errors(document, validator) == []

    document["action_items"][0]["due"] = "2026-02-30"
    assert collect_errors(document, validator) != []
