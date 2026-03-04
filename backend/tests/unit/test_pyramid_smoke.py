import pytest

@pytest.mark.unit_smoke
def test_unit_smoke_marker_exists() -> None:
    """Unit smoke слой должен быть discoverable через pytest -m unit_smoke."""
    assert True
