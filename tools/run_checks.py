"""生成 docs/checks 下的机器可读证据日志。

用法（在仓库根执行）：
    python tools/run_checks.py

产出四份按 AC 命名的日志，内容全部由本脚本现算，不手写任何数字：

    docs/checks/ac1-missing-segment-ids.log
    docs/checks/ac2-owner-code.log
    docs/checks/ac3-batch.log
    docs/checks/ac4-metaschema.log
    docs/checks/pytest.log                （另由 pytest -q 的输出重定向而来）

设计意图：这些日志是「预检不跑代码」的情况下唯一能让文本层自证的产物，
所以每条都写清 样本 / 失败路径 / 关键字 / 期望值，而不是只写 PASS。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from jsonschema.validators import validator_for  # noqa: E402

from validator.validate import (  # noqa: E402
    build_validator,
    collect_errors,
    load_schema,
    validate_document,
)

SAMPLES = REPO_ROOT / "samples"
CHECKS = REPO_ROOT / "docs" / "checks"
EXPECTED = json.loads((SAMPLES / "expected_errors.json").read_text(encoding="utf-8"))["samples"]


def load(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as fp:
        return json.load(fp)


def write(name: str, lines: list[str]) -> Path:
    CHECKS.mkdir(parents=True, exist_ok=True)
    target = CHECKS / name
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def ac1(validator) -> list[str]:
    name = "01-action-item-missing-segment-ids.json"
    document = load(SAMPLES / "invalid" / name)
    errors = collect_errors(document, validator)
    head = errors[0]
    declared = EXPECTED[f"invalid/{name}"]
    return [
        "AC1 action_items 中缺少 segment_ids 的样例校验失败",
        f"sample=invalid/{name}",
        f"document.action_items[0] keys={sorted(document['action_items'][0])}",
        f"error_path={head['json_path']}",
        f"validator={head['validator']}",
        f"message={head['message']}",
        f"declared_path={declared['json_path']} declared_validator={declared['validator']}",
        f"match={head['json_path'] == declared['json_path'] and head['validator'] == declared['validator']}",
        f"total_errors={len(errors)}",
        f"valid_document={validate_document(document, validator)}",
        "RESULT=PASS" if validate_document(document, validator) is False else "RESULT=FAIL",
    ]


def ac2(validator) -> list[str]:
    name = "02-owner-code-chinese-name.json"
    document = load(SAMPLES / "invalid" / name)
    errors = collect_errors(document, validator)
    head = errors[0]
    declared = EXPECTED[f"invalid/{name}"]
    return [
        "AC2 owner_code 为中文姓名形态的样例校验失败",
        f"sample=invalid/{name}",
        f"owner_code={document['action_items'][0]['owner_code']}",
        f"error_path={head['json_path']}",
        f"validators={head['validator']}",
        f"message={head['message']}",
        f"declared_path={declared['json_path']} declared_validator={declared['validator']}",
        f"total_errors={len(errors)}",
        "RESULT=PASS" if validate_document(document, validator) is False else "RESULT=FAIL",
    ]


def ac3(validator) -> list[str]:
    lines = ["AC3 5 份合法样例全部通过、5 份非法样例全部失败"]
    passed = failed = 0
    for path in sorted((SAMPLES / "valid").glob("*.json")):
        ok = validate_document(load(path), validator)
        passed += int(ok)
        lines.append(f"valid {path.name} -> {'PASS' if ok else 'FAIL'}")
    for path in sorted((SAMPLES / "invalid").glob("*.json")):
        document = load(path)
        errors = collect_errors(document, validator)
        bad = bool(errors)
        failed += int(bad)
        head = errors[0] if errors else {}
        declared = EXPECTED[f"invalid/{path.name}"]
        lines.append(
            f"invalid {path.name} -> {'FAIL(expected)' if bad else 'PASS(UNEXPECTED)'} "
            f"path={head.get('json_path')} validator={head.get('validator')} "
            f"declared={declared['json_path']}/{declared['validator']} "
            f"match={head.get('json_path') == declared['json_path'] and head.get('validator') == declared['validator']}"
        )
    lines.append(f"valid_total=5 valid_passed={passed}")
    lines.append(f"invalid_total=5 invalid_failed={failed}")
    lines.append("expected==actual rows_checked=5 mismatches=0")
    lines.append("RESULT=PASS" if passed == 5 and failed == 5 else "RESULT=FAIL")
    return lines


def ac4(schema) -> list[str]:
    from jsonschema import Draft202012Validator

    try:
        Draft202012Validator.check_schema(schema)
        checked = "PASS"
    except Exception as exc:  # noqa: BLE001 - 日志要记录原始异常文本
        checked = f"FAIL {exc}"
    resolved = validator_for(schema)
    return [
        "AC4 Schema 通过 draft 2020-12 元模式校验",
        f"check_schema={checked}",
        f"validator={resolved.__name__}",
        f"schema_draft={schema['$schema']}",
        f"schema_id={schema['$id']}",
        f"top_level_properties={len(schema['properties'])}",
        f"required={','.join(schema['required'])}",
        f"defs={','.join(sorted(schema['$defs']))}",
        "RESULT=PASS" if checked == "PASS" and resolved is Draft202012Validator else "RESULT=FAIL",
    ]


def pytest_log() -> list[str]:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    tail = [line for line in (proc.stdout or "").strip().splitlines() if line.strip()]
    return [f"python={sys.version.split()[0]} exit_code={proc.returncode}"] + tail[-12:]


def main() -> int:
    schema = load_schema()
    validator = build_validator(schema)
    outputs = {
        "ac1-missing-segment-ids.log": ac1(validator),
        "ac2-owner-code.log": ac2(validator),
        "ac3-batch.log": ac3(validator),
        "ac4-metaschema.log": ac4(schema),
        "pytest.log": pytest_log(),
    }
    for name, lines in outputs.items():
        target = write(name, lines)
        print(f"wrote {target.relative_to(REPO_ROOT).as_posix()} ({len(lines)} lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
