"""会议总结 Schema 校验工具包。

Schema 管结构，linter 管语义，registry 管版本登记，三者分开，便于单测与复用。
"""

from .validate import (
    SCHEMA_PATH,
    build_validator,
    collect_errors,
    first_error,
    load_schema,
    validate_document,
)
from .linter import lint_document
from .registry import load_registry, check_registry

__all__ = [
    "SCHEMA_PATH",
    "build_validator",
    "collect_errors",
    "first_error",
    "load_schema",
    "validate_document",
    "lint_document",
    "load_registry",
    "check_registry",
]
