# HR Screening Bot

Telegram-бот для автоматического скрининга кандидатов на позиции AI/ML инженеров с использованием LLM для оценки ответов.

## 🚀 Возможности

- **Автоматический скрининг**: Бот задает 6 вопросов кандидатам через Telegram
- **AI-оценка**: Использует OpenRouter API для оценки ответов по 3 критериям:
  - AI мышление (0-10)
  - Практический опыт (0-10)
  - Коммуникация (0-10)
- **Сохранение в Google Sheets**: Все ответы и оценки автоматически сохраняются
- **Админ-режим**: Команды `/stats` и `/top` для просмотра статистики
- **100% кнопочная навигация**: Удобный интерфейс без необходимости ввода команд

## 📋 Требования

- Python 3.8+
- Telegram Bot Token
- OpenRouter API Key (бесплатные модели доступны)
- Google Sheets API credentials (service account)
- Google Sheet ID

## 🔧 Установка

### 1. Клонирование и настройка окружения

```powershell
# Создайте виртуальное окружение
python -m venv venv

# Активируйте виртуальное окружение
.\venv\Scripts\Activate.ps1

# Установите зависимости
pip install -r requirements.txt
```

### 2. Настройка Google Sheets API

1. Перейдите в [Google Cloud Console](https://console.cloud.google.com/)
2. Создайте новый проект или выберите существующий
3. Включите **Google Sheets API** и **Google Drive API**
4. Создайте Service Account:
   - Перейдите в **IAM & Admin** → **Service Accounts**
   - Нажмите **Create Service Account**
   - Дайте имя (например, `hr-screening-bot`)
   - Нажмите **Create and Continue**
   - Пропустите опциональные шаги и нажмите **Done**
5. Создайте ключ:
   - Откройте созданный Service Account
   - Перейдите на вкладку **Keys**
   - Нажмите **Add Key** → **Create new key**
   - Выберите **JSON** формат
   - Скачайте файл и сохраните как `credentials.json` в корне проекта
6. Создайте Google Sheet:
   - Создайте новую таблицу в Google Sheets
   - Поделитесь ею с email из `credentials.json` (найдите в файле поле `client_email`)
   - Дайте права **Редактор**
   - Скопируйте ID таблицы из URL (между `/d/` и `/edit`)

### 3. Настройка Telegram бота

1. Найдите [@BotFather](https://t.me/botfather) в Telegram
2. Отправьте `/newbot` и следуйте инструкциям
3. Скопируйте полученный токен (формат: `123456789:ABCdefGHIjklMNOpqrsTUVwxyz`)

### 4. Настройка OpenRouter API

1. Перейдите на [OpenRouter.ai](https://openrouter.ai/)
2. Зарегистрируйтесь или войдите
3. Перейдите в [API Keys](https://openrouter.ai/keys)
4. Создайте новый API ключ
5. Скопируйте ключ (формат: `sk-or-v1-...`)

### 5. Настройка переменных окружения

Создайте файл `.env` в корне проекта:

```env
# Telegram Bot
BOT_TOKEN=ваш_telegram_bot_token

# OpenRouter API
OPENROUTER_API_KEY=ваш_openrouter_api_key
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_MODEL=meta-llama/llama-3.1-8b-instruct

# Google Sheets
SHEET_ID=ваш_google_sheet_id

# Admin (ваш Telegram chat_id для админ-команд)
ADMIN_CHAT_ID=ваш_telegram_chat_id

# Provider (опционально, по умолчанию openrouter)
LLM_PROVIDER=openrouter
```

**Как получить ADMIN_CHAT_ID:**
1. Запустите бота
2. Отправьте боту команду `/chatid`
3. Скопируйте полученный ID в `.env`

## 🏃 Запуск

### Запуск бота

```powershell
# Активируйте виртуальное окружение (если еще не активировано)
.\venv\Scripts\Activate.ps1

# Запустите бота
python bot.py
```

### Тестирование LLM скоринга

```powershell
python test_llm.py
```

Этот скрипт проверит:
- Подключение к OpenRouter API
- Парсинг JSON ответов
- Корректность возвращаемых оценок

## 📖 Использование

### Для кандидатов

1. Найдите вашего бота в Telegram
2. Отправьте `/start`
3. Нажмите **✅ Начать** для начала собеседования
4. Отвечайте на вопросы последовательно
5. Используйте кнопки для навигации:
   - **⏭ Пропустить** - пропустить вопрос
   - **➡️ Далее** - перейти к следующему вопросу
   - **⛔ Завершить** - прервать собеседование

### Для администратора

**Команда `/stats`** - показывает статистику:
- Общее количество кандидатов
- Средний балл
- Количество hot кандидатов

**Команда `/top`** - показывает топ-3 кандидата:
- Сортировка по общему баллу
- Показывает username, балл и ссылку

**Важно:** Команды `/stats` и `/top` доступны только администратору (ADMIN_CHAT_ID)

## 📊 Структура данных в Google Sheets

Таблица автоматически создает следующие колонки:

| Колонка | Описание |
|---------|----------|
| `ts_utc` | Время ответа (UTC) |
| `tg_user_id` | Telegram User ID |
| `tg_username` | Telegram Username |
| `answers` | Все ответы кандидата |
| `link` | Ссылка на AI проект (если указана) |
| `score_total` | Общий балл (0-10) |
| `score_ai_thinking` | Балл за AI мышление (0-10) |
| `score_practical_experience` | Балл за практический опыт (0-10) |
| `score_communication` | Балл за коммуникацию (0-10) |
| `hot_candidate` | TRUE/FALSE (hot если total≥8.5, ai_thinking≥8, practical_experience≥7) |
| `explanation` | Краткое объяснение оценки |
| `raw_response` | Статус: "completed" или "failed" |

## 🔧 Настройка модели OpenRouter

Вы можете изменить модель в `.env`:

```env
OPENROUTER_MODEL=meta-llama/llama-3.1-8b-instruct
```

**Доступные бесплатные модели:**
- `meta-llama/llama-3.1-8b-instruct` (рекомендуется)
- `google/gemini-2.0-flash-exp:free`
- `mistralai/mistral-7b-instruct:free`

Полный список моделей: https://openrouter.ai/models

## 📁 Структура проекта

```
hr-screening-bot/
├── bot.py                 # Основной файл бота
├── services/
│   ├── llm.py            # LLM сервис (OpenRouter)
│   └── sheets.py         # Google Sheets интеграция
├── data/
│   └── questions.py      # Вопросы для собеседования
├── logs/
│   └── app.log           # Логи приложения
├── credentials.json      # Google Service Account (не коммитить!)
├── .env                   # Переменные окружения (не коммитить!)
├── .env.example          # Пример .env файла
├── requirements.txt      # Зависимости Python
├── test_llm.py          # Тест LLM скоринга
└── README.md            # Этот файл
```

## 🐛 Решение проблем

### Бот не отвечает

1. Проверьте, что `BOT_TOKEN` правильный в `.env`
2. Убедитесь, что бот запущен (`python bot.py`)
3. Проверьте логи в `logs/app.log`

### Ошибка "No LLM provider available"

1. Проверьте, что `OPENROUTER_API_KEY` установлен в `.env`
2. Убедитесь, что ключ валидный (проверьте на https://openrouter.ai/keys)
3. Запустите `python test_llm.py` для диагностики

### Ошибка при записи в Google Sheets

1. Проверьте, что `credentials.json` находится в корне проекта
2. Убедитесь, что Service Account имеет доступ к таблице
3. Проверьте правильность `SHEET_ID` в `.env`

### Ошибка 429 (квота исчерпана)

1. Проверьте баланс на https://openrouter.ai/activity
2. Подождите обновления квоты (обычно несколько минут)
3. Пополните баланс при необходимости

### Ошибка 404 (модель не найдена)

1. Проверьте правильность `OPENROUTER_MODEL` в `.env`
2. Убедитесь, что модель доступна: https://openrouter.ai/models
3. Попробуйте другую модель из списка бесплатных

## 📝 Логирование

Логи сохраняются в `logs/app.log`:
- Информация о запуске бота
- Ошибки при скоринге
- Ошибки при сохранении в Sheets
- Информация о провайдерах

## 🔒 Безопасность

**Важно:**
- ❌ НЕ коммитьте `.env` в Git
- ❌ НЕ коммитьте `credentials.json` в Git
- ✅ Используйте `.gitignore` для исключения этих файлов
- ✅ Храните API ключи в секрете

## 📞 Поддержка

При возникновении проблем:
1. Проверьте логи в `logs/app.log`
2. Запустите `python test_llm.py` для диагностики
3. Проверьте настройки в `.env`

## 📄 Лицензия

Этот проект создан для внутреннего использования.

---

**Удачного использования! 🚀**
