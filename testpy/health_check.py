#!/usr/bin/env python3
"""
Скрипт для проверки здоровья всех сервисов приложения

Запуск: python testpy/health_check.py [опции]

Опции:
  --verbose       - Детальный вывод с логами
  --critical-only - Только критически важные сервисы
  --json          - Вывод в JSON формате
  --no-color      - Отключить цветной вывод

Примеры:
  python testpy/health_check.py
  python testpy/health_check.py --verbose
  python testpy/health_check.py --json > health_status.json
"""

import sys
import os
import subprocess
import requests
import json
import argparse
from pathlib import Path

# Добавляем backend в Python path
backend_path = Path(__file__).parent.parent / "backend"
sys.path.insert(0, str(backend_path))

try:
    import psycopg2
    import redis
except ImportError as e:
    print(f"⚠️  Отсутствуют зависимости: {e}")
    print("Установите: pip install psycopg2-binary redis requests")
    sys.exit(1)


class Colors:
    """Цвета для вывода в консоль"""
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    RESET = "\033[0m"
    BOLD = "\033[1m"


def print_colored(message: str, color: str):
    """Выводит сообщение с цветом"""
    print(f"{color}{message}{Colors.RESET}")


def print_success(message: str):
    """Выводит сообщение об успехе"""
    print_colored(f"✅ {message}", Colors.GREEN)


def print_warning(message: str):
    """Выводит предупреждение"""
    print_colored(f"⚠️  {message}", Colors.YELLOW)


def print_error(message: str):
    """Выводит сообщение об ошибке"""
    print_colored(f"❌ {message}", Colors.RED)


def print_info(message: str):
    """Выводит информационное сообщение"""
    print(f"ℹ️  {message}")


def check_postgres(verbose: bool = False) -> dict:
    """Проверка PostgreSQL"""
    if verbose:
        print_info("Проверка PostgreSQL...")
    
    result = {"name": "PostgreSQL", "port": 5432, "ok": False, "error": None}
    
    try:
        # Проверка через pg_isready
        result_check = subprocess.run(
            ["pg_isready", "-h", "localhost", "-U", "deniszaplakhov"],
            capture_output=True,
            timeout=5
        )
        
        if result_check.returncode == 0:
            result["ok"] = True
            if verbose:
                print_success("PostgreSQL работает через pg_isready")
        else:
            result["error"] = result_check.stderr.decode('utf-8').strip()
            if verbose:
                print_error(f"PostgreSQL не отвечает: {result['error']}")
    except FileNotFoundError:
        # pg_isready не найден, пробуем подключиться напрямую
        try:
            conn = psycopg2.connect(
                "postgresql://deniszaplakhov@localhost:5432/igdebablo_db",
                connect_timeout=5
            )
            conn.close()
            result["ok"] = True
            if verbose:
                print_success("PostgreSQL работает через прямое подключение")
        except Exception as e:
            result["error"] = str(e)
            if verbose:
                print_error(f"PostgreSQL не отвечает: {result['error']}")
    except Exception as e:
        result["error"] = str(e)
        if verbose:
            print_error(f"Ошибка при проверке PostgreSQL: {result['error']}")
    
    return result


def check_redis(verbose: bool = False) -> dict:
    """Проверка Redis"""
    if verbose:
        print_info("Проверка Redis...")
    
    result = {"name": "Redis", "port": 6379, "ok": False, "error": None}
    
    try:
        r = redis.Redis(host='localhost', port=6379, socket_timeout=5)
        r.ping()
        result["ok"] = True
        if verbose:
            print_success("Redis работает")
    except Exception as e:
        result["error"] = str(e)
        if verbose:
            print_error(f"Redis не отвечает: {result['error']}")
    
    return result


def check_backend(verbose: bool = False) -> dict:
    """Проверка Backend API"""
    if verbose:
        print_info("Проверка Backend API...")
    
    result = {"name": "Backend API", "port": 8000, "ok": False, "error": None}
    
    try:
        response = requests.get(
            "http://localhost:8000/health",
            timeout=5
        )
        
        if response.status_code == 200:
            data = response.json()
            if data.get("status") == "healthy":
                result["ok"] = True
                if verbose:
                    print_success("Backend API работает")
            else:
                result["error"] = f"Неожиданный ответ: {data}"
                if verbose:
                    print_warning(result["error"])
        else:
            result["error"] = f"Статус код: {response.status_code}"
            if verbose:
                print_error(f"Backend API вернул {result['error']}")
    except requests.exceptions.Timeout:
        result["error"] = "Таймаут соединения"
        if verbose:
            print_error("Backend API не отвечает (таймаут)")
    except requests.exceptions.ConnectionError:
        result["error"] = "Нет соединения"
        if verbose:
            print_error("Backend API недоступен")
    except Exception as e:
        result["error"] = str(e)
        if verbose:
            print_error(f"Ошибка при проверке Backend API: {result['error']}")
    
    return result


def check_frontend(verbose: bool = False) -> dict:
    """Проверка Frontend"""
    if verbose:
        print_info("Проверка Frontend...")
    
    result = {"name": "Frontend", "port": 9002, "ok": False, "error": None}
    
    try:
        response = requests.get(
            "http://localhost:9002",
            timeout=5
        )
        
        if response.status_code == 200:
            result["ok"] = True
            if verbose:
                print_success("Frontend работает")
        else:
            result["error"] = f"Статус код: {response.status_code}"
            if verbose:
                print_error(f"Frontend вернул {result['error']}")
    except requests.exceptions.Timeout:
        result["error"] = "Таймаут соединения"
        if verbose:
            print_error("Frontend не отвечает (таймаут)")
    except requests.exceptions.ConnectionError:
        result["error"] = "Нет соединения"
        if verbose:
            print_error("Frontend недоступен")
    except Exception as e:
        result["error"] = str(e)
        if verbose:
            print_error(f"Ошибка при проверке Frontend: {result['error']}")
    
    return result


def check_celery_worker(verbose: bool = False) -> dict:
    """Проверка Celery Worker"""
    if verbose:
        print_info("Проверка Celery Worker...")
    
    result = {"name": "Celery Worker", "port": None, "ok": False, "error": None}
    
    try:
        # Проверяем процессы
        result_check = subprocess.run(
            ["ps", "aux"],
            capture_output=True,
            timeout=5
        )
        
        output = result_check.stdout.decode('utf-8')
        if 'celery' in output and 'worker' in output:
            result["ok"] = True
            if verbose:
                print_success("Celery Worker запущен")
        else:
            result["error"] = "Процесс не найден"
            if verbose:
                print_error("Celery Worker не запущен")
    except Exception as e:
        result["error"] = str(e)
        if verbose:
            print_error(f"Ошибка при проверке Celery Worker: {result['error']}")
    
    return result


def check_celery_beat(verbose: bool = False) -> dict:
    """Проверка Celery Beat"""
    if verbose:
        print_info("Проверка Celery Beat...")
    
    result = {"name": "Celery Beat", "port": None, "ok": False, "error": None}
    
    try:
        # Проверяем процессы
        result_check = subprocess.run(
            ["ps", "aux"],
            capture_output=True,
            timeout=5
        )
        
        output = result_check.stdout.decode('utf-8')
        if 'celery' in output and 'beat' in output:
            result["ok"] = True
            if verbose:
                print_success("Celery Beat запущен")
        else:
            result["error"] = "Процесс не найден"
            if verbose:
                print_warning("Celery Beat не запущен (не критично)")
    except Exception as e:
        result["error"] = str(e)
        if verbose:
            print_error(f"Ошибка при проверке Celery Beat: {result['error']}")
    
    return result


def run_all_checks(verbose: bool = False, critical_only: bool = False) -> list:
    """Запуск всех проверок"""
    print(f"\n{Colors.BOLD}🏥 ПРОВЕРКА ЗДОРОВЬЯ ПРИЛОЖЕНИЯ{Colors.RESET}")
    print("="*70)
    
    checks = [
        (check_postgres, "CRITICAL"),
        (check_redis, "CRITICAL"),
        (check_backend, "CRITICAL"),
        (check_frontend, "HIGH"),
        (check_celery_worker, "CRITICAL"),
        (check_celery_beat, "MEDIUM"),
    ]
    
    results = []
    
    for check_func, priority in checks:
        if critical_only and priority != "CRITICAL":
            continue
            
        result = check_func(verbose)
        result["priority"] = priority
        results.append(result)
    
    return results


def print_results(results: list, use_colors: bool = True):
    """Выводит результаты проверок"""
    print()
    
    for result in results:
        if not use_colors:
            colors = Colors
        else:
            colors = Colors
        
        if result["ok"]:
            status = "✅"
            color = Colors.GREEN
        else:
            status = "❌"
            color = Colors.RED
        
        port_str = f":{result['port']}" if result.get('port') else ""
        name = f"{result['name']}{port_str}"
        
        if use_colors:
            print(f"{color}{status} {name}{Colors.RESET}")
        else:
            print(f"{status} {name}")
        
        if result.get("error"):
            if use_colors:
                print(f"   {Colors.YELLOW}Ошибка: {result['error']}{Colors.RESET}")
            else:
                print(f"   Ошибка: {result['error']}")
    
    print()
    
    # Статистика
    total = len(results)
    ok = sum(1 for r in results if r["ok"])
    percent = int((ok / total) * 100) if total > 0 else 0
    
    print("="*70)
    
    if use_colors:
        if ok == total:
            print(f"{Colors.GREEN}{Colors.BOLD}✅ ВСЕ СЕРВИСЫ РАБОТАЮТ ({ok}/{total}){Colors.RESET}")
        elif ok >= total * 0.8:
            print(f"{Colors.YELLOW}{Colors.BOLD}⚠️  Большинство сервисов работают ({ok}/{total}, {percent}%){Colors.RESET}")
        else:
            print(f"{Colors.RED}{Colors.BOLD}❌ МНОГИЕ СЕРВИСЫ НЕ РАБОТАЮТ ({ok}/{total}, {percent}%){Colors.RESET}")
    else:
        if ok == total:
            print(f"✅ ВСЕ СЕРВИСЫ РАБОТАЮТ ({ok}/{total})")
        elif ok >= total * 0.8:
            print(f"⚠️  Большинство сервисов работают ({ok}/{total}, {percent}%)")
        else:
            print(f"❌ МНОГИЕ СЕРВИСЫ НЕ РАБОТАЮТ ({ok}/{total}, {percent}%)")
    
    print("="*70)
    print()


def main():
    """Главная функция"""
    parser = argparse.ArgumentParser(description="Проверка здоровья всех сервисов приложения")
    parser.add_argument("--verbose", action="store_true", help="Детальный вывод с логами")
    parser.add_argument("--critical-only", action="store_true", help="Только критически важные сервисы")
    parser.add_argument("--json", action="store_true", help="Вывод в JSON формате")
    parser.add_argument("--no-color", action="store_true", help="Отключить цветной вывод")
    
    args = parser.parse_args()
    
    # Запуск проверок
    results = run_all_checks(
        verbose=args.verbose,
        critical_only=args.critical_only
    )
    
    # Вывод результатов
    if args.json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
    else:
        print_results(results, use_colors=not args.no_color)
    
    # Код возврата
    all_ok = all(r["ok"] for r in results)
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
