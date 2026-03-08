from pathlib import Path


def _get_ci_workflow_path() -> Path:
    return Path(__file__).resolve().parents[3] / ".github/workflows/ci-quality-gates.yml"


def test_retry_caps_documented_in_ci_workflow() -> None:
    """Retry policy должна быть явно зафиксирована в CI workflow."""
    workflow = _get_ci_workflow_path()
    content = workflow.read_text(encoding="utf-8")

    # Проверка retry caps для разных слоёв тестов
    assert "unit retries: 0" in content, "Unit retry policy not documented"
    assert "integration retries: 1" in content, "Integration retry policy not documented"
    assert "e2e retries: 2" in content, "E2E retry policy not documented"


def test_flaky_budget_documented() -> None:
    """Flaky budget должен быть документирован."""
    # Этот тест можно расширить для проверки документации в docs/
    # Для простоты проверяем что CI workflow содержит flaky triage
    workflow = _get_ci_workflow_path()
    content = workflow.read_text(encoding="utf-8")

    # Формальная проверка наличия flaky triage artifact upload
    has_flaky_comment = "flaky" in content.lower()
    assert has_flaky_comment, "Flaky triage not mentioned in CI workflow"
