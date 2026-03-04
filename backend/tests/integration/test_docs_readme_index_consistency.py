import re
from pathlib import Path


def test_docs_index_links_exist() -> None:
    """Все markdown-ссылки в docs/README.md должны указывать на существующие файлы."""
    docs_readme = Path("docs/README.md")
    content = docs_readme.read_text(encoding="utf-8")

    # Извлекаем все ссылки на .md файлы в формате (filename.md)
    links = re.findall(r"\(([^)]+\.md)\)", content)

    # Проверяем что каждый файл существует в docs/
    missing = []
    for link in links:
        # Ссылки могут быть относительными (SETUP.md) или абсолютными (/path/to/file.md)
        # Если ссылка не начинается с /, считаем её относительной к docs/
        if link.startswith("/") or link.startswith("http"):
            continue  # Пропускаем абсолютные ссылки и внешние URL

        # Формируем путь к файлу
        file_path = Path("docs") / link
        if not file_path.exists():
            missing.append(link)

    assert missing == [], f"Missing docs entries: {missing}"
