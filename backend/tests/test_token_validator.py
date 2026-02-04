"""
Юнит-тесты для token_validator

Тестирует валидацию формата токена, проверку дубликатов и прав.
"""

import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from app.utils.token_validator import (
    get_token_hash,
    validate_token_format,
    check_duplicate_token,
    TokenValidationError,
)


class TestGetTokenHash:
    """Тесты для get_token_hash"""
    
    def test_consistent_hash(self):
        """Одинаковые токены дают одинаковый хеш"""
        token = "test_api_token_12345"
        hash1 = get_token_hash(token)
        hash2 = get_token_hash(token)
        assert hash1 == hash2
    
    def test_different_tokens_different_hash(self):
        """Разные токены дают разные хеши"""
        hash1 = get_token_hash("token1")
        hash2 = get_token_hash("token2")
        assert hash1 != hash2
    
    def test_hash_is_sha256(self):
        """Хеш имеет правильную длину SHA-256"""
        token = "test_token"
        token_hash = get_token_hash(token)
        assert len(token_hash) == 64  # SHA-256 = 64 hex characters


class TestValidateTokenFormat:
    """Тесты для validate_token_format"""
    
    def test_empty_token_raises(self):
        """Пустой токен вызывает ошибку"""
        with pytest.raises(TokenValidationError) as exc_info:
            validate_token_format("")
        assert exc_info.value.code == "EMPTY_TOKEN"
    
    def test_short_token_raises(self):
        """Слишком короткий токен вызывает ошибку"""
        with pytest.raises(TokenValidationError) as exc_info:
            validate_token_format("short")
        assert exc_info.value.code == "TOKEN_TOO_SHORT"
    
    def test_whitespace_token_raises(self):
        """Токен с пробелами вызывает ошибку"""
        long_token = "a" * 100
        with pytest.raises(TokenValidationError) as exc_info:
            validate_token_format(f" {long_token} ")
        assert exc_info.value.code == "TOKEN_WHITESPACE"
    
    def test_invalid_characters_raises(self):
        """Токен с недопустимыми символами вызывает ошибку"""
        token_with_special = "a" * 50 + "!@#$%"
        with pytest.raises(TokenValidationError) as exc_info:
            validate_token_format(token_with_special)
        assert exc_info.value.code == "INVALID_CHARACTERS"
    
    def test_valid_token_passes(self):
        """Валидный токен проходит проверку"""
        valid_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0"
        result = validate_token_format(valid_token)
        assert result is True
    
    def test_jwt_like_token_passes(self):
        """JWT-подобный токен проходит проверку"""
        jwt_token = "eyJhbGciOiJFUzI1NiIsInR.eyJhY2Nlc3NJZCI6IjEyMzQ1Njc4OTAifQ.signature_here"
        result = validate_token_format(jwt_token)
        assert result is True


class TestCheckDuplicateToken:
    """Тесты для check_duplicate_token"""
    
    def test_no_duplicates_returns_none(self):
        """Если нет дубликатов, возвращает None"""
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.all.return_value = []
        
        result = check_duplicate_token(mock_db, user_id=1, api_key="new_token")
        assert result is None
    
    def test_duplicate_raises_error(self):
        """Дубликат вызывает ошибку"""
        from app.utils.encryption import encrypt_token
        
        test_token = "test_api_token_for_duplicate_check_12345678901234567890"
        encrypted = encrypt_token(test_token)
        
        mock_account = MagicMock()
        mock_account.id = 1
        mock_account.api_key = encrypted
        
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.all.return_value = [mock_account]
        
        with pytest.raises(TokenValidationError) as exc_info:
            check_duplicate_token(mock_db, user_id=1, api_key=test_token)
        assert exc_info.value.code == "DUPLICATE_TOKEN"


class TestTokenValidationError:
    """Тесты для TokenValidationError"""
    
    def test_error_has_message_and_code(self):
        """Ошибка содержит сообщение и код"""
        error = TokenValidationError("Test message", code="TEST_CODE")
        assert str(error) == "Test message"
        assert error.code == "TEST_CODE"
    
    def test_default_code(self):
        """Код по умолчанию"""
        error = TokenValidationError("Test message")
        assert error.code == "VALIDATION_ERROR"
