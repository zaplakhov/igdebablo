from pathlib import Path


def test_debug_scripts_not_named_as_pytest_tests() -> None:
    """Debug-файлы не должны начинаться с test_."""
    debug_files = list(Path("scripts/debug").glob("test_*.py"))
    assert debug_files == [], f"Found debug files with test_ prefix: {debug_files}"
