from pathlib import Path


def test_ci_workflow_contains_mandatory_jobs() -> None:
    """CI workflow должен содержать все mandatory gates."""
    workflow = Path(".github/workflows/ci-quality-gates.yml")
    content = workflow.read_text(encoding="utf-8")

    # Проверка наличия всех mandatory jobs
    mandatory_jobs = ["lint:", "typecheck:", "unit-smoke:", "security:", "openapi-diff:"]
    for job in mandatory_jobs:
        assert job in content, f"Missing mandatory job: {job}"
