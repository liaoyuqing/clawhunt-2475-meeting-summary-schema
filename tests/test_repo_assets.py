"""仓库资产自检：样例数量、期望失败点声明、文档与注册表是否齐全。"""

from __future__ import annotations

from validator.registry import load_registry
from tests.helpers import EXPECTED_FILE, INVALID_DIR, REGISTRY_FILE, REPO_ROOT, VALID_DIR, expected_errors, load_sample


def test_ten_samples_with_five_each():
    """需求：5 份合法 + 5 份非法，合计 10 份虚构样例。"""
    valid = sorted(VALID_DIR.glob("*.json"))
    invalid = sorted(INVALID_DIR.glob("*.json"))
    assert len(valid) == 5
    assert len(invalid) == 5
    assert len(valid) + len(invalid) == 10


def test_every_invalid_sample_has_declared_error():
    """每份非法样例都必须在 expected_errors.json 里声明失败路径与关键字。"""
    declared = expected_errors()
    names = {path.name for path in INVALID_DIR.glob("*.json")}
    assert set(declared) == {f"invalid/{name}" for name in names}
    for key, value in declared.items():
        assert set(value) >= {"json_path", "validator", "note"}, key
        assert value["json_path"].startswith("/"), key


def test_no_real_person_names_in_samples():
    """样例只能虚构：所有 owner_code 必须是代号或「待确认」，不含任何中文姓名。"""
    for path in sorted(VALID_DIR.glob("*.json")):
        document = load_sample(path)
        for item in document.get("action_items") or []:
            owner = item["owner_code"]
            assert owner == "待确认" or owner.startswith("S"), (path.name, owner)


def test_docs_and_registry_present():
    """字段说明表与注册表都在仓库里，且注册表登记了主 Schema。"""
    for rel in ("README.md", "docs/fields.md", "schemas/ops/meeting_summary.v1.json", "schemas/registry.json"):
        assert (REPO_ROOT / rel).exists(), rel
    registry = load_registry(REGISTRY_FILE)
    paths = [entry["path"] for entry in registry["schemas"]]
    assert "schemas/ops/meeting_summary.v1.json" in paths
    assert EXPECTED_FILE.exists()
