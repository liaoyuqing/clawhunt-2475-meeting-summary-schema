"""Schema 注册表的加载与一致性校验。

注册表是「哪个 schema_id 对应哪个文件、什么版本、什么状态」的唯一事实来源。
一致性校验保证三件事：schema_id 不重复、path 真实存在、schema 的 $schema 与登记
的 draft 版本一致。任何一条不成立，注册表就不能被网关加载。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
REGISTRY_PATH = REPO_ROOT / "schemas" / "registry.json"

ALLOWED_STATUS = {"draft", "active", "deprecated"}
DRAFT_2020_12 = "https://json-schema.org/draft/2020-12/schema"


def load_registry(path: str | Path | None = None) -> dict[str, Any]:
    """读入注册表。"""
    target = Path(path) if path is not None else REGISTRY_PATH
    with target.open("r", encoding="utf-8") as fp:
        return json.load(fp)


def find_entry(registry: dict[str, Any], schema_id: str) -> dict[str, Any] | None:
    """按 schema_id 取一条登记项。"""
    for entry in registry.get("schemas") or []:
        if entry.get("schema_id") == schema_id:
            return entry
    return None


def check_registry(registry: dict[str, Any], repo_root: str | Path | None = None) -> list[str]:
    """返回注册表的全部问题描述；空列表表示一致。"""
    root = Path(repo_root) if repo_root is not None else REPO_ROOT
    problems: list[str] = []
    seen: set[str] = set()
    entries = registry.get("schemas") or []
    if not entries:
        problems.append("registry has no entries")

    for entry in entries:
        schema_id = entry.get("schema_id")
        if not schema_id:
            problems.append("entry without schema_id")
            continue
        if schema_id in seen:
            problems.append(f"duplicate schema_id: {schema_id}")
        seen.add(schema_id)

        if entry.get("status") not in ALLOWED_STATUS:
            problems.append(f"{schema_id}: status {entry.get('status')} not in {sorted(ALLOWED_STATUS)}")

        rel = entry.get("path")
        if not rel:
            problems.append(f"{schema_id}: missing path")
            continue
        target = root / rel
        if not target.exists():
            problems.append(f"{schema_id}: path not found: {rel}")
            continue

        with target.open("r", encoding="utf-8") as fp:
            schema = json.load(fp)
        if entry.get("draft") == "2020-12" and schema.get("$schema") != DRAFT_2020_12:
            problems.append(f"{schema_id}: schema declares {schema.get('$schema')} but registry says 2020-12")
        for field in entry.get("system_fields") or []:
            if field in (schema.get("required") or []):
                problems.append(f"{schema_id}: system field {field} must not be required")
    return problems
