"""pytest 夹具：把仓库根放进 sys.path，并提供 session 级 schema / validator / 样例清单。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tests.helpers import INVALID_DIR, VALID_DIR  # noqa: E402


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture(scope="session")
def schema() -> dict:
    from validator.validate import load_schema

    return load_schema()


@pytest.fixture(scope="session")
def validator(schema):
    from validator.validate import build_validator

    return build_validator(schema)


@pytest.fixture(scope="session")
def valid_samples() -> list[Path]:
    return sorted(VALID_DIR.glob("*.json"))


@pytest.fixture(scope="session")
def invalid_samples() -> list[Path]:
    return sorted(INVALID_DIR.glob("*.json"))
