"""AC4：Schema 自身必须通过 draft 2020-12 元模式校验，且被解析为 Draft202012Validator。"""

from __future__ import annotations

from jsonschema import Draft202012Validator
from jsonschema.validators import validator_for


def test_schema_passes_draft_2020_12_metaschema(schema):
    """AC4：check_schema 不抛错即通过元模式校验。"""
    Draft202012Validator.check_schema(schema)  # 抛错即测试失败


def test_schema_declares_and_resolves_to_draft_2020_12(schema):
    """AC4 补充：$schema 声明与 validator_for 解析结果必须是同一个 draft。"""
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    resolved = validator_for(schema)
    assert resolved is Draft202012Validator
    assert resolved.META_SCHEMA["$id"] == "https://json-schema.org/draft/2020-12/schema"


def test_all_objects_forbid_additional_properties(schema):
    """需求硬约束：所有对象节点 additionalProperties=false。"""
    object_nodes = []

    def walk(node, pointer):
        if isinstance(node, dict):
            if node.get("type") == "object":
                object_nodes.append(pointer)
            for key, value in node.items():
                walk(value, f"{pointer}/{key}")
        elif isinstance(node, list):
            for index, value in enumerate(node):
                walk(value, f"{pointer}/{index}")

    walk(schema, "#")
    # speaker_legend 的 additionalProperties 是 schema（代号到姓名的映射），不在此列。
    offenders = [p for p in object_nodes if p != "#/properties/speaker_legend"]
    assert offenders, "schema should contain object nodes"
    for pointer in offenders:
        node = schema
        for token in pointer.strip("#/").split("/"):
            if not token:
                continue
            node = node[token] if isinstance(node, dict) else node[int(token)]
        assert node.get("additionalProperties") is False, f"{pointer} must set additionalProperties=false"
