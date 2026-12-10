"""Production signals: off with none of their three settings, refused with some."""

import pytest

from oceens import signals


@pytest.fixture
def unset(monkeypatch):
    for name in signals.SETTINGS:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_none_set_leaves_posthog_off(unset):
    assert signals.start("oceens") is None


@pytest.mark.parametrize("missing", signals.SETTINGS)
def test_some_set_refuses_to_start_naming_the_missing_one(unset, missing):
    for name in signals.SETTINGS:
        if name != missing:
            unset.setenv(name, "x")

    with pytest.raises(ValueError, match=f"{missing} missing"):
        signals.start("oceens")
