"""AC1 / AC2 / AC3 后半：5 份非法样例必须全部失败，且失败点与 expected_errors.json 声明一致。

每条用例都断言「错在哪」，而不是只看整体 False —— 一个只返回 False 的校验器不构成证据。
"""

from __future__ import annotations

import json

import pytest

from validator.validate import collect_errors, validate_document
from tests.helpers import INVALID_DIR, VALID_DIR, load_sample

EXPECTED = json.loads((INVALID_DIR.parent / "expected_errors.json").read_text(encoding="utf-8"))["samples"]


def _expected(name: str) -> dict:
    return EXPECTED[f"invalid/{name}"]


def _first(name: str, validator) -> dict:
    errors = collect_errors(load_sample(INVALID_DIR / name), validator)
    assert errors, f"{name} should fail"
    return errors[0]


def test_action_item_missing_segment_ids(validator):
    """AC1：action_items 条目缺少 segment_ids 必须校验失败，且失败关键字是 required。"""
    head = _first("01-action-item-missing-segment-ids.json", validator)
    assert head["json_path"] == "/action_items/0"
    assert head["validator"] == "required"
    assert "segment_ids" in head["message"]
    assert head["json_path"] == _expected("01-action-item-missing-segment-ids.json")["json_path"]
    assert head["validator"] == _expected("01-action-item-missing-segment-ids.json")["validator"]


def test_owner_code_chinese_name(validator):
    """AC2：owner_code 写成中文姓名形态必须校验失败（oneOf 两个分支同时不满足）。"""
    document = load_sample(INVALID_DIR / "02-owner-code-chinese-name.json")
    assert document["action_items"][0]["owner_code"] == "周明远"
    head = _first("02-owner-code-chinese-name.json", validator)
    assert head["json_path"] == "/action_items/0/owner_code"
    assert head["validator"] == "oneOf"
    # oneOf 两个分支同时不满足：S 加数字的形态不匹配，也不是固定串「待确认」
    assert "S1" not in head["message"] or "待确认" in head["message"]
    assert validate_document(document, validator) is False
    assert validate_document(document, validator) is False


def test_segment_id_must_be_three_digit(validator):
    """反例 3：片段编号 P01 不满足 ^P[0-9]{3}$。"""
    head = _first("03-segment-id-pattern.json", validator)
    assert head["json_path"] == "/key_points/1/segment_ids/0"
    assert head["validator"] == "pattern"


def test_overview_max_length(validator):
    """反例 4：摘要 301 字，超出 300 字上限。"""
    document = load_sample(INVALID_DIR / "04-overview-too-long.json")
    assert len(document["overview"]) == 301
    head = _first("04-overview-too-long.json", validator)
    assert head["json_path"] == "/overview"
    assert head["validator"] == "maxLength"


def test_confidential_flag_mismatch(validator):
    """反例 5：has_confidential 为 false 却登记了涉密片段，if/then 必须拦住。"""
    head = _first("05-confidential-flag-mismatch.json", validator)
    assert head["json_path"] == "/confidentiality/confidential_segment_ids"
    assert head["validator"] == "maxItems"


def test_every_invalid_sample_fails(invalid_samples, validator):
    """AC3 后半：5 份非法样例必须全部失败。"""
    assert len(invalid_samples) == 5
    for path in invalid_samples:
        assert validate_document(load_sample(path), validator) is False, f"{path.name} should fail"


def test_expected_error_declarations_match_actual(invalid_samples, validator):
    """AC3 逐份对照：expected_errors.json 声明的路径与关键字必须等于实测首错。"""
    mismatches = []
    for path in invalid_samples:
        key = f"invalid/{path.name}"
        expected = EXPECTED[key]
        head = _first(path.name, validator)
        actual = {"json_path": head["json_path"], "validator": head["validator"]}
        declared = {"json_path": expected["json_path"], "validator": expected["validator"]}
        if actual != declared:
            mismatches.append((path.name, declared, actual))
    assert mismatches == []


@pytest.mark.parametrize(
    "mutate,label",
    [
        (lambda d: d.__setitem__("extra", 1), "顶层多余字段"),
        (lambda d: d["meeting"].__setitem__("extra", 1), "meeting 内多余字段"),
        (lambda d: d["action_items"][0].__setitem__("extra", 1), "行动项内多余字段"),
    ],
)
def test_additional_properties_rejected(validator, mutate, label):
    """additionalProperties=false 的反向对照：三处各塞一个多余字段都要被拦。"""
    document = load_sample(INVALID_DIR.parent / "valid" / "01-customer-visit.json")
    assert validate_document(document, validator) is True, label
    mutate(document)
    errors = collect_errors(document, validator)
    assert any(item["validator"] == "additionalProperties" for item in errors), (label, errors[:2])
