"""基于 jsonschema Draft202012Validator 的结构校验入口。

三个关键实现点：

1. draft 2020-12 里 format: date 默认只是注解，不强制校验，必须显式传入 FormatChecker，
   否则 2026-13-45 这类日期会被静默放过。这里统一在 build_validator 里挂上。
2. 失败点统一表达成 JSON Pointer（形如 /action_items/0），而不是库默认的 $.action_items[0]，
   便于日志与测试逐条比对「错在哪」，也便于回填到 lint_issues.path。
3. oneOf 失败时 jsonschema 只给出笼统的 oneOf 消息，测试无法断言「是不是日期格式的问题」，
   所以这里额外从子错误上下文里提炼一个更具体的 detail（如 format:date），只在内存里用，
   不改动 Schema 本身。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

from jsonschema import Draft202012Validator, FormatChecker

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = REPO_ROOT / "schemas" / "ops" / "meeting_summary.v1.json"

# 同一路径下优先报告的关键字权重：required 最该先说，其次是数量与形态类约束。
_VALIDATOR_WEIGHT = {
    "required": 100,
    "maxItems": 90,
    "minItems": 90,
    "maxLength": 80,
    "minLength": 80,
    "oneOf": 70,
    "pattern": 60,
    "enum": 50,
    "additionalProperties": 40,
}


def load_schema(path: str | Path | None = None) -> dict[str, Any]:
    """读入 Schema 文件。路径缺省时取仓库内的主交付物。"""
    target = Path(path) if path is not None else SCHEMA_PATH
    with target.open("r", encoding="utf-8") as fp:
        return json.load(fp)


def build_validator(schema: dict[str, Any]) -> Draft202012Validator:
    """构造带 FormatChecker 的 Draft202012Validator。

    FormatChecker 是 date 格式真正生效的前提；缺它则非法日期不会被拦。
    """
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def to_json_pointer(parts: Iterable[Any]) -> str:
    """把 jsonschema 的路径片段序列渲染成 RFC 6901 JSON Pointer。

    空序列渲染成空串（表示文档根）；数组下标转成十进制字符串。
    """
    tokens = [str(part).replace("~", "~0").replace("/", "~1") for part in parts]
    return "".join(f"/{token}" for token in tokens)


def _describe(error: Any) -> str:
    """给一条错误一个更具体的补充说明；取不到就返回空串。

    典型用途：oneOf 失败时，从子错误里找出 format / pattern / const 层面的线索，
    让「日期格式不对」和「完全不是日期」在日志里可区分。
    """
    kinds: list[str] = []
    for suberror in error.context:
        validator = str(suberror.validator)
        if validator == "format":
            kinds.append("format:date")
        elif validator == "pattern":
            kinds.append("pattern:date-shape")
    return ",".join(sorted(set(kinds)))


def _sort_key(item: dict[str, Any]) -> tuple[str, int, str]:
    return (item["json_path"], -_VALIDATOR_WEIGHT.get(item["validator"], 0), item["message"])


def collect_errors(
    document: dict[str, Any],
    validator: Draft202012Validator | None = None,
) -> list[dict[str, Any]]:
    """返回全部失败点，按 (JSON 路径, 关键字权重) 稳定排序。

    每条记录含 json_path / validator / message / schema_path / detail 五个字段。
    """
    active = validator or build_validator(load_schema())
    records: list[dict[str, Any]] = []
    for error in active.iter_errors(document):
        records.append(
            {
                "json_path": to_json_pointer(error.absolute_path),
                "validator": error.validator,
                "message": error.message,
                "schema_path": to_json_pointer(error.absolute_schema_path),
                "detail": _describe(error),
            }
        )
    return sorted(records, key=_sort_key)


def first_error(
    document: dict[str, Any],
    validator: Draft202012Validator | None = None,
) -> dict[str, Any] | None:
    """返回排序后的第一个失败点，合法文档返回 None。"""
    errors = collect_errors(document, validator)
    return errors[0] if errors else None


def validate_document(
    document: dict[str, Any],
    validator: Draft202012Validator | None = None,
) -> bool:
    """结构是否合法。等价于「没有任何失败点」。"""
    return first_error(document, validator) is None


def iter_failure_paths(errors: Iterable[dict[str, Any]]) -> list[str]:
    """把失败点压成去重后的路径列表，供日志逐行打印。"""
    seen: list[str] = []
    for item in errors:
        if item["json_path"] not in seen:
            seen.append(item["json_path"])
    return seen
