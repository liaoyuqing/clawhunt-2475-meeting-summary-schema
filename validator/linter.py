"""业务级 lint：Schema 管结构，linter 管语义。

Schema 只能校验形态（比如片段编号是不是 P 加三位数字），无法回答三件事：

1. 这个片段编号在本次会议的片段集合里真的存在吗；
2. 结论里的金额是原文照抄，还是模型自己算出来的；
3. 责任人代号虽然在「待确认」这个合法取值上，是不是个别名（中文姓名）被塞了进来。

这三条属于语义约束，放在这里做。linter 的输出形态与 Schema 里的 lint_issues 完全一致
（code / path / message 三个字段），可以直接回填到文档的 lint_issues 字段。
"""

from __future__ import annotations

import re
from typing import Any, Iterable, Mapping

PENDING = "待确认"

SEGMENT_ID_PATTERN = re.compile(r"^P[0-9]{3}$")
SPEAKER_CODE_PATTERN = re.compile(r"^S[0-9]+$")
# 中文姓名形态：2 到 4 个汉字。固定取值「待确认」不算姓名，单独放行。
CHINESE_NAME_PATTERN = re.compile(r"^[\u4e00-\u9fa5]{2,4}$")
# 金额与比率：数字后面紧跟单位，用于判断模型有没有「算过账」。
AMOUNT_PATTERN = re.compile(r"([0-9]+(?:\.[0-9]+)?)\s*(万元|元|万|%|％)")

SEGMENT_ID_UNKNOWN = "SEGMENT_ID_UNKNOWN"
OWNER_CODE_LOOKS_LIKE_NAME = "OWNER_CODE_LOOKS_LIKE_NAME"
AMOUNT_NOT_CALCULATED = "AMOUNT_NOT_CALCULATED"
SPEAKER_CODE_NOT_IN_LEGEND = "SPEAKER_CODE_NOT_IN_LEGEND"


def _issue(code: str, path: str, message: str) -> dict[str, str]:
    return {"code": code, "path": path, "message": message}


def _iter_segment_refs(document: Mapping[str, Any]) -> Iterable[tuple[str, str]]:
    """枚举文档里所有片段引用，产出 (JSON 路径, 片段编号) 二元组。"""
    for section in ("key_points", "decisions", "action_items", "resource_leads", "open_questions"):
        for index, item in enumerate(document.get(section) or []):
            for seg in item.get("segment_ids") or []:
                yield f"/{section}/{index}/segment_ids", str(seg)
    confidentiality = document.get("confidentiality") or {}
    for seg in confidentiality.get("confidential_segment_ids") or []:
        yield "/confidentiality/confidential_segment_ids", str(seg)


def check_segment_refs(
    document: Mapping[str, Any],
    known_segments: Iterable[str],
) -> list[dict[str, str]]:
    """片段引用必须真实存在于本次会议的片段集合里。"""
    known = set(known_segments)
    issues: list[dict[str, str]] = []
    for path, seg in _iter_segment_refs(document):
        if seg not in known:
            issues.append(
                _issue(
                    SEGMENT_ID_UNKNOWN,
                    path,
                    f"片段 {seg} 不在本次会议的片段集合内，疑似编造溯源",
                )
            )
    return issues


def check_owner_codes(document: Mapping[str, Any]) -> list[dict[str, str]]:
    """责任人代号只能是 S 加数字或「待确认」；中文姓名形态单独报一条可读性更强的错。"""
    issues: list[dict[str, str]] = []
    for index, item in enumerate(document.get("action_items") or []):
        owner = item.get("owner_code")
        if not isinstance(owner, str) or owner == PENDING:
            continue
        if CHINESE_NAME_PATTERN.match(owner):
            issues.append(
                _issue(
                    OWNER_CODE_LOOKS_LIKE_NAME,
                    f"/action_items/{index}/owner_code",
                    f"责任人代号 {owner} 形似真实姓名，应改为 S 加数字的代号",
                )
            )
    return issues


def check_amounts(
    document: Mapping[str, Any],
    segment_texts: Mapping[str, str],
) -> list[dict[str, str]]:
    """金额只许原样引用：结论里的数字必须能在原始片段文本里找到同样写法。

    原文里没有的数字，说明是模型自己算出来的，一律报错。这一条不改数值、不做单位换算。
    """
    corpus = " ".join(str(text) for text in segment_texts.values())
    issues: list[dict[str, str]] = []
    scanned: list[tuple[str, str]] = []
    for index, item in enumerate(document.get("action_items") or []):
        scanned.append((f"/action_items/{index}/task", str(item.get("task") or "")))
    for index, item in enumerate(document.get("decisions") or []):
        scanned.append((f"/decisions/{index}/text", str(item.get("text") or "")))
    for index, item in enumerate(document.get("key_points") or []):
        scanned.append((f"/key_points/{index}/text", str(item.get("text") or "")))

    for path, text in scanned:
        for match in AMOUNT_PATTERN.finditer(text):
            literal = match.group(0)
            # 日志与报错统一去掉数字与单位之间的空白，便于逐字比对。
            normalized = re.sub(r"\s+", "", literal)
            if literal not in corpus and normalized not in corpus:
                issues.append(
                    _issue(
                        AMOUNT_NOT_CALCULATED,
                        path,
                        f"金额 {normalized} 未在原始片段中原样出现，纪要只能原样引用、不做计算",
                    )
                )
    return issues


def check_speaker_codes(
    document: Mapping[str, Any],
    legend: Mapping[str, str] | None,
) -> list[dict[str, str]]:
    """给了 speaker_legend 时，resource_leads 的说话人代号必须能在代号表里找到。"""
    if not legend:
        return []
    issues: list[dict[str, str]] = []
    for index, item in enumerate(document.get("resource_leads") or []):
        code = item.get("speaker_code")
        if isinstance(code, str) and SPEAKER_CODE_PATTERN.match(code) and code not in legend:
            issues.append(
                _issue(
                    SPEAKER_CODE_NOT_IN_LEGEND,
                    f"/resource_leads/{index}/speaker_code",
                    f"说话人代号 {code} 不在 speaker_legend 中",
                )
            )
    return issues


def lint_document(
    document: Mapping[str, Any],
    known_segments: Iterable[str] | None = None,
    segment_texts: Mapping[str, str] | None = None,
    legend: Mapping[str, str] | None = None,
) -> list[dict[str, str]]:
    """跑全部业务级检查，返回 lint_issues 形态的问题列表。

    known_segments 为 None 时跳过引用存在性检查（调用方没有片段集合时不该误报）。
    """
    issues: list[dict[str, str]] = []
    if known_segments is not None:
        issues.extend(check_segment_refs(document, known_segments))
    issues.extend(check_owner_codes(document))
    issues.extend(check_amounts(document, segment_texts or {}))
    issues.extend(check_speaker_codes(document, legend))
    return issues
