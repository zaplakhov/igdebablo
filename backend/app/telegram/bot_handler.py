"""
Обработчик команд Telegram бота для привязки аккаунтов
"""
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from app.config import settings
from app.database import SessionLocal
from app.models.user import User
import logging
import asyncio

logger = logging.getLogger(__name__)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    await update.message.reply_text(
        "👋 Привет! Я бот для привязки Telegram аккаунта к приложению 'И где бабло?'.\n\n"
        "Чтобы привязать аккаунт:\n"
        "1. Откройте настройки в приложении\n"
        "2. Нажмите 'Привязать Telegram'\n"
        "3. Отправьте мне полученный код\n\n"
        "Или просто отправьте мне код привязки прямо сейчас!"
    )


async def handle_code_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик сообщений с кодом привязки"""
    message_text = update.message.text.strip().upper()
    
    # Проверяем, похоже ли сообщение на код (6 символов)
    if len(message_text) == 6 and message_text.isalnum():
        try:
            # Получаем chat_id пользователя
            chat_id = str(update.message.chat_id)
            
            # Ищем код в базе данных
            from app.models.telegram_binding import TelegramBindingCode
            from datetime import datetime, timezone
            
            db = SessionLocal()
            try:
                # Ищем код (без учета регистра для надежности)
                binding_code = db.query(TelegramBindingCode).filter(
                    TelegramBindingCode.code.ilike(message_text)
                ).first()
                
                if not binding_code:
                    await update.message.reply_text(
                        "❌ Код не найден. Убедитесь, что вы скопировали код правильно.\n\n"
                        "Код действителен 5 минут с момента генерации."
                    )
                    return
                
                # Проверяем срок действия
                if datetime.now(timezone.utc) > binding_code.expires_at:
                    db.delete(binding_code)
                    db.commit()
                    await update.message.reply_text(
                        "❌ Код истек. Пожалуйста, сгенерируйте новый код в приложении."
                    )
                    return
                
                user_id = binding_code.user_id
                
                # Проверяем, не занят ли telegram_id
                existing_user = db.query(User).filter(
                    User.telegram_id == chat_id,
                    User.id != user_id
                ).first()
                
                if existing_user:
                    await update.message.reply_text(
                        "❌ Этот Telegram аккаунт уже привязан к другому пользователю."
                    )
                    return
                
                # Обновляем пользователя
                user = db.query(User).filter(User.id == user_id).first()
                if user:
                    user.telegram_id = chat_id
                    db.delete(binding_code)  # Удаляем использованный код
                    db.commit()
                    
                    await update.message.reply_text(
                        f"✅ Отлично! Ваш Telegram аккаунт успешно привязан!\n\n"
                        f"Теперь вы будете получать уведомления в этом чате."
                    )
                else:
                    await update.message.reply_text(
                        "❌ Пользователь не найден. Обратитесь в поддержку."
                    )
            finally:
                db.close()
        except Exception as e:
            logger.error(f"Ошибка при привязке Telegram: {e}")
            await update.message.reply_text(
                "❌ Произошла ошибка при привязке аккаунта. Попробуйте позже или обратитесь в поддержку."
            )
    else:
        await update.message.reply_text(
            "Отправьте мне код привязки (6 символов), который вы получили в приложении.\n\n"
            "Или используйте команду /start для получения инструкций."
        )


def setup_bot():
    """Настройка и запуск Telegram бота"""
    if not settings.TELEGRAM_BOT_TOKEN:
        logger.warning("TELEGRAM_BOT_TOKEN не установлен, бот не будет запущен")
        return None
    
    application = Application.builder().token(settings.TELEGRAM_BOT_TOKEN).build()
    
    # Регистрируем обработчики
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_code_message))
    
    return application


async def run_bot():
    """Запуск бота (для использования в отдельном процессе)"""
    application = setup_bot()
    if application:
        await application.initialize()
        await application.start()
        await application.updater.start_polling()
        logger.info("Telegram бот запущен и ожидает сообщения")
        
        # Ожидаем остановки
        try:
            await asyncio.Event().wait()
        except KeyboardInterrupt:
            logger.info("Получен сигнал остановки")
        finally:
            await application.updater.stop()
            await application.stop()
            await application.shutdown()
            logger.info("Telegram бот остановлен")
    else:
        logger.error("Не удалось запустить Telegram бот: токен не установлен")
        raise ValueError("TELEGRAM_BOT_TOKEN не установлен")

