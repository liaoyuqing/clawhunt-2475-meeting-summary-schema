"""命令行入口：python -m validator <文件或目录> [--segments segments.json]。

输出每份样例的判定、首个失败点，以及回填进文档的 lint_issues。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .validate import build_validator, collect_errors, load_schema
from .linter import lint_document


def _iter_targets(target: Path):
    if target.is_dir():
        for path in sorted(target.rglob("*.json")):
            if path.name in {"expected_errors.json", "speaker_legend_example.json"}:
                continue
            yield path
    else:
        yield target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="校验会后总结 JSON")
    parser.add_argument("target", help="样例文件或目录")
    parser.add_argument("--segments", help="片段集合 JSON，键为片段编号、值为原文")
    args = parser.parse_args(argv)

    validator = build_validator(load_schema())
    segments: dict[str, str] = {}
    if args.segments:
        with Path(args.segments).open("r", encoding="utf-8") as fp:
            segments = json.load(fp)

    failed = 0
    for path in _iter_targets(Path(args.target)):
        with path.open("r", encoding="utf-8") as fp:
            document = json.load(fp)
        errors = collect_errors(document, validator)
        status = "PASS" if not errors else "FAIL"
        if errors:
            failed += 1
        head = errors[0] if errors else {}
        print(
            f"{status} {path.as_posix()} "
            f"json_path={head.get('json_path', '-')} validator={head.get('validator', '-')}"
        )
        for issue in lint_document(document, known_segments=segments or None, segment_texts=segments):
            print(f"  lint {issue['code']} {issue['path']} {issue['message']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
