import pytest

from polypings.db.repositories.wallets import normalize_label


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("  big \t\n whale  ", "big whale"), ("   ", None), ("", None), (None, None)],
)
def test_normalize_label(raw, expected):
    assert normalize_label(raw) == expected
