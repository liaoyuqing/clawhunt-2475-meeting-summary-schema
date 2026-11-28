"""AC3 前半：5 份合法样例必须全部通过结构校验。"""

from __future__ import annotations

import pytest

from validator.validate import collect_errors, validate_document
from tests.helpers import load_sample


def test_five_valid_samples_present(valid_samples):
    assert len(valid_samples) == 5, [p.name for p in valid_samples]


@pytest.mark.parametrize("index", range(5))
def test_valid_sample_passes(index, valid_samples, validator):
    path = valid_samples[index]
    document = load_sample(path)
    errors = collect_errors(document, validator)
    assert errors == [], f"{path.name} should pass but got {errors[:3]}"
    assert validate_document(document, validator) is True
