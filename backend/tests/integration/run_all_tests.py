#!/usr/bin/env python3
"""
Главный скрипт для запуска всех тестов

Запуск: python testpy/run_all_tests.py
"""

import subprocess
import sys
from pathlib import Path

def print_header(text: str):
    """Выводит заголовок"""
    print(f"\n{'='*60}")
    print(f"  {text}")
    print(f"{'='*60}\n")

def run_test(test_file: str):
    """Запускает тестовый файл"""
    print(f"Запуск: {test_file}")
    print("-" * 60)
    
    test_path = Path(__file__).parent / test_file
    
    result = subprocess.run(
        [sys.executable, str(test_path)],
        capture_output=False,
    )
    
    return result.returncode == 0

def main():
    """Главная функция"""
    print("\n🚀 ЗАПУСК ВСЕХ ТЕСТОВ")
    print(f"Рабочая директория: {Path(__file__).parent.parent}")
    
    tests = [
        ("test_database.py", "Проверка базы данных"),
        ("test_login.py", "Проверка авторизации"),
    ]
    
    results = {}
    
    for test_file, description in tests:
        print_header(description)
        success = run_test(test_file)
        results[test_file] = success
        
        if success:
            print(f"✅ {description} - УСПЕХ")
        else:
            print(f"❌ {description} - ОШИБКА")
    
    # Итог
    print_header("РЕЗУЛЬТАТЫ ТЕСТОВ")
    
    all_success = all(results.values())
    
    for test_file, description in tests:
        status = "✅ Успех" if results[test_file] else "❌ Ошибка"
        print(f"{description:<30} {status}")
    
    print("\n" + "="*60)
    if all_success:
        print("✅ ВСЕ ТЕСТЫ ПРОЙДЕНЫ УСПЕШНО")
        sys.exit(0)
    else:
        print("❌ НЕКОТОРЫЕ ТЕСТЫ ПРОВАЛЕНЫ")
        print("\nВыполните предложенные команды для исправления ошибок")
        sys.exit(1)

if __name__ == "__main__":
    main()
