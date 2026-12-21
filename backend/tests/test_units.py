"""Unit conversion and value handling (§12.1 units)."""

from __future__ import annotations

from app.domain.enums import Unit


def test_conversion_to_mm():
    assert Unit.factor_to_mm("mm") == 1.0
    assert Unit.factor_to_mm("cm") == 10.0
    assert Unit.factor_to_mm("m") == 1000.0
    assert Unit.factor_to_mm("inch") == 25.4
    assert Unit.factor_to_mm("unknown") is None
    assert Unit.factor_to_mm("bogus") is None


def test_value_immutable():
    from app.domain.schemas import Dimension

    dim = Dimension(id="D-1-0001", kind="diameter", value=8.0, unit="inch", value_mm=None)
    assert dim.value == 8.0
    assert dim.unit == "inch"
