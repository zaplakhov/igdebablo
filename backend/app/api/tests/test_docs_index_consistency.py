from pathlib import Path


def test_docs_readme_contains_policy_links() -> None:
    root = Path(__file__).resolve().parents[4]
    readme = (root / "docs" / "README.md").read_text(encoding="utf-8")

    required_docs = [
        "API_CONTRACT_POLICY.md",
        "API_BREAKING_CHANGES_POLICY.md",
        "ARCHITECTURE_BOUNDARIES.md",
    ]

    for doc_name in required_docs:
        assert doc_name in readme, f"docs/README.md не содержит ссылку на {doc_name}"
        assert (root / "docs" / doc_name).exists(), f"docs/{doc_name} отсутствует"
