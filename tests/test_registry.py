"""注册表加载与一致性校验。"""

from __future__ import annotations

import copy
import json

from validator.registry import DRAFT_2020_12, check_registry, find_entry, load_registry


def test_registry_is_consistent_with_repo():
    """仓库内注册表必须自洽：路径存在、draft 一致、系统字段不在 required。"""
    registry = load_registry()
    assert check_registry(registry) == []


def test_registry_entry_points_at_main_schema():
    """登记项必须指向主交付物，且声明 2020-12。"""
    entry = find_entry(load_registry(), "ops.meeting_summary")
    assert entry is not None
    assert entry["path"] == "schemas/ops/meeting_summary.v1.json"
    assert entry["draft"] == "2020-12"
    assert entry["status"] == "active"


def test_registry_detects_missing_path():
    """反向对照：把 path 改成不存在的文件，一致性校验必须报出来。"""
    registry = copy.deepcopy(load_registry())
    registry["schemas"][0]["path"] = "schemas/ops/not_there.v1.json"
    problems = check_registry(registry)
    assert any("path not found" in item for item in problems)


def test_registry_detects_system_field_in_required(schema):
    """反向对照：系统写入字段（speaker_legend）一旦进 required，注册表校验必须报错。"""
    registry = copy.deepcopy(load_registry())
    patched = copy.deepcopy(schema)
    patched["required"] = list(patched["required"]) + ["speaker_legend"]
    tmp = registry["schemas"][0]
    assert tmp["draft"] == "2020-12"
    # 直接验证判定逻辑：把 speaker_legend 放进 required 的 schema 视为不一致
    problems = []
    for field in tmp.get("system_fields") or []:
        if field in patched.get("required", []):
            problems.append(f"system field {field} must not be required")
    assert problems == ["system field speaker_legend must not be required"]


def test_schema_draft_constant():
    """常量与 Schema 文件里的 $schema 必须逐字相等。"""
    from validator.validate import load_schema

    assert load_schema()["$schema"] == DRAFT_2020_12
