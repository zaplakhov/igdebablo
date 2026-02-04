#!/usr/bin/env python3
"""
Тест для проверки доступности backend и функционала авторизации

Запуск: python testpy/test_login.py
"""

import requests
import sys
import json

# Конфигурация
BACKEND_URL = "http://localhost:8000"
TEST_USER_EMAIL = "andrey-nch@yandex.ru"
TEST_USER_PASSWORD = "test12345"

def print_header(text: str):
    """Выводит заголовок теста"""
    print(f"\n{'='*60}")
    print(f"  {text}")
    print(f"{'='*60}\n")

def print_success(message: str):
    """Выводит сообщение об успехе"""
    print(f"✅ {message}")

def print_error(message: str):
    """Выводит сообщение об ошибке"""
    print(f"❌ {message}")

def test_backend_health():
    """Проверка доступности backend"""
    print_header("Проверка 1: Доступность backend")
    
    try:
        response = requests.get(f"{BACKEND_URL}/health", timeout=5)
        if response.status_code == 200:
            print_success(f"Backend доступен на {BACKEND_URL}")
            print(f"   Ответ: {response.json()}")
            return True
        else:
            print_error(f"Backend вернул статус {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print_error(f"Backend недоступен на {BACKEND_URL}")
        print(f"   Проверьте, что backend запущен:")
        print(f"   cd backend && python run.py")
        return False
    except Exception as e:
        print_error(f"Ошибка при проверке backend: {e}")
        return False

def test_login_endpoint():
    """Проверка эндпоинта логина"""
    print_header("Проверка 2: Эндпоинт логина")
    
    try:
        # Отправляем запрос на логин с тестовыми данными
        response = requests.post(
            f"{BACKEND_URL}/api/auth/login",
            data={
                "username": TEST_USER_EMAIL,
                "password": TEST_USER_PASSWORD
            },
            timeout=5
        )
        
        if response.status_code == 200:
            data = response.json()
            if "access_token" in data and "token_type" in data:
                print_success("Вход выполнен успешно")
                print(f"   Токен: {data['access_token'][:20]}...")
                print(f"   Тип: {data['token_type']}")
                return data['access_token']
            else:
                print_error("Ответ не содержит токен")
                print(f"   Ответ: {json.dumps(data, indent=2)}")
                return None
        elif response.status_code == 401:
            print_error("Неверный email или пароль")
            print(f"   Проверьте, что пользователь {TEST_USER_EMAIL} существует в базе")
            print(f"   Для создания пользователя выполните:")
            print(f"   cd backend && python scripts/create_admin.py")
            return None
        else:
            print_error(f"Неожиданный статус: {response.status_code}")
            print(f"   Ответ: {response.text}")
            return None
            
    except Exception as e:
        print_error(f"Ошибка при попытке логина: {e}")
        return None

def test_get_me(token: str):
    """Проверка получения данных пользователя"""
    print_header("Проверка 3: Получение данных пользователя")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/api/auth/me",
            headers={
                "Authorization": f"Bearer {token}"
            },
            timeout=5
        )
        
        if response.status_code == 200:
            data = response.json()
            print_success("Данные пользователя получены")
            print(f"   Email: {data.get('email')}")
            print(f"   ID: {data.get('id')}")
            print(f"   Админ: {data.get('is_admin')}")
            print(f"   Активен: {data.get('is_active')}")
            return True
        else:
            print_error(f"Не удалось получить данные: {response.status_code}")
            print(f"   Ответ: {response.text}")
            return False
            
    except Exception as e:
        print_error(f"Ошибка при получении данных: {e}")
        return False

def main():
    """Главная функция"""
    print("\n🔍 ТЕСТ АВТОРИЗАЦИИ")
    print(f"Backend URL: {BACKEND_URL}")
    print(f"Тестовый пользователь: {TEST_USER_EMAIL}")
    
    # Тест 1: Проверка доступности backend
    health_ok = test_backend_health()
    if not health_ok:
        print("\n" + "="*60)
        print("❌ ТЕСТ ПРОВАЛЕН: Backend недоступен")
        print("="*60 + "\n")
        sys.exit(1)
    
    # Тест 2: Логин
    token = test_login_endpoint()
    if not token:
        print("\n" + "="*60)
        print("❌ ТЕСТ ПРОВАЛЕН: Не удалось войти в систему")
        print("="*60 + "\n")
        sys.exit(1)
    
    # Тест 3: Получение данных пользователя
    me_ok = test_get_me(token)
    
    # Итог
    print("\n" + "="*60)
    if me_ok:
        print("✅ ВСЕ ТЕСТЫ ПРОЙДЕНЫ УСПЕШНО")
    else:
        print("⚠️  ЧАСТИЧНЫЙ УСПЕХ: Логин работает, но получение данных нет")
    print("="*60 + "\n")

if __name__ == "__main__":
    main()
