"""测试共用路径与加载函数（独立模块，测试用例直接 import 它）。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

SAMPLES = REPO_ROOT / "samples"
VALID_DIR = SAMPLES / "valid"
INVALID_DIR = SAMPLES / "invalid"
SCHEMA_FILE = REPO_ROOT / "schemas" / "ops" / "meeting_summary.v1.json"
REGISTRY_FILE = REPO_ROOT / "schemas" / "registry.json"

EXPECTED_FILE = SAMPLES / "expected_errors.json"


def load_sample(path: Path) -> dict:
    with Path(path).open("r", encoding="utf-8") as fp:
        return json.load(fp)


def expected_errors() -> dict:
    return load_sample(EXPECTED_FILE)["samples"]
