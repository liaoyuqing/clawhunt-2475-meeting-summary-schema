"""AC3：批量跑 10 份样例，输出 valid 5/5 PASS、invalid 5/5 FAIL 与逐份路径对照表。"""

from __future__ import annotations

import json

from validator.validate import collect_errors
from tests.helpers import INVALID_DIR, VALID_DIR, load_sample

EXPECTED = json.loads((INVALID_DIR.parent / "expected_errors.json").read_text(encoding="utf-8"))["samples"]


def _run(validator):
    valid_hits, invalid_hits, table = [], [], []
    for path in sorted(VALID_DIR.glob("*.json")):
        errors = collect_errors(load_sample(path), validator)
        valid_hits.append((path.name, not errors))
    for path in sorted(INVALID_DIR.glob("*.json")):
        errors = collect_errors(load_sample(path), validator)
        head = errors[0] if errors else None
        invalid_hits.append((path.name, bool(errors)))
        declared = EXPECTED[f"invalid/{path.name}"]
        table.append(
            {
                "sample": path.name,
                "declared_path": declared["json_path"],
                "actual_path": head["json_path"] if head else None,
                "declared_validator": declared["validator"],
                "actual_validator": head["validator"] if head else None,
                "match": bool(head)
                and head["json_path"] == declared["json_path"]
                and head["validator"] == declared["validator"],
            }
        )
    return valid_hits, invalid_hits, table


def test_valid_all_pass(validator):
    valid_hits, _, _ = _run(validator)
    assert len(valid_hits) == 5
    passed = [name for name, ok in valid_hits if ok]
    assert passed == [name for name, _ in valid_hits], valid_hits


def test_invalid_all_fail(validator):
    _, invalid_hits, _ = _run(validator)
    assert len(invalid_hits) == 5
    failed = [name for name, bad in invalid_hits if bad]
    assert failed == [name for name, _ in invalid_hits], invalid_hits


def test_comparison_table_has_ten_rows_all_match(validator):
    """逐份对照表：10 行（5 合法 + 5 非法），非法 5 行的声明与实测必须逐字相等。"""
    valid_hits, invalid_hits, table = _run(validator)
    assert len(valid_hits) + len(invalid_hits) == 10
    assert len(table) == 5
    assert all(row["match"] for row in table), [row for row in table if not row["match"]]


def test_batch_summary_counts(validator):
    """汇总计数：通过 5、失败 5，两者之和等于样例总数 10。"""
    valid_hits, invalid_hits, _ = _run(validator)
    passed = sum(1 for _, ok in valid_hits if ok)
    failed = sum(1 for _, bad in invalid_hits if bad)
    assert passed == 5
    assert failed == 5
    assert passed + failed == 10
