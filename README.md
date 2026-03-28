# 💅 Manicure Bot — Telegram-бот онлайн-записи к мастеру Инге

Коммерческая замена телефонной записи и ручных таблиц.
Клиент выбирает услугу и свободный слот прямо в Telegram.
Все записи синхронизируются в Google Sheets в реальном времени.

---

## Возможности

- **Запись** — 4-шаговый FSM: услуга → дата → время → подтверждение
- **Личный кабинет** — просмотр, отмена и перенос активных записей
- **Напоминания** — за 24 ч и за 1 ч до визита с кнопками «Отменить» / «Перенести»
- **Портфолио** — медиагруппа с работами мастера
- **FAQ** — цены, адрес, часы приёма, подготовка к визиту
- **Отзывы** — оценка 1–5 звёзд + комментарий (только после посещения)
- **Уведомления мастеру** — каждое событие (запись, отмена, перенос, отзыв)

---

## Технический стек

| Компонент | Версия |
|-----------|--------|
| Python | 3.11+ |
| aiogram | 3.7.0 |
| APScheduler | 3.10.4 |
| gspread | 6.1.2 |
| google-auth | 2.29.0 |
| python-dotenv | 1.0.1 |
| loguru | 0.7.2 |

---

## Установка и запуск

### 1. Клонировать репозиторий

```bash
git clone https://github.com/Kiberars/Manicure_bot_8-Inga-.git
cd Manicure_bot_8-Inga-
```

### 2. Создать виртуальное окружение и установить зависимости

```bash
python -m venv venv
source venv/bin/activate        # Linux / macOS
# venv\Scripts\activate         # Windows

pip install -r requirements.txt
```

### 3. Настроить переменные окружения

```bash
cp .env.example .env
```

Откройте `.env` и заполните все значения (см. раздел «Переменные окружения»).

### 4. Настроить Google Sheets

1. Перейдите в [Google Cloud Console](https://console.cloud.google.com/).
2. Создайте проект и включите **Google Sheets API** и **Google Drive API**.
3. Создайте сервисный аккаунт, скачайте JSON-ключ, сохраните как `credentials.json`.
4. Создайте Google Spreadsheet с двумя листами:
   - Лист 1 (индекс 0) — **«Записи»** с заголовками:
     `telegram_id | username | name | service | date | time | status | created_at | job_ids`
   - Лист 2 (индекс 1) — **«Отзывы»** с заголовками:
     `telegram_id | username | date | rating | comment`
5. Откройте доступ к таблице для email сервисного аккаунта (роль «Редактор»).
6. Скопируйте ID таблицы из URL (часть между `/d/` и `/edit`) в `SPREADSHEET_ID`.

### 5. Настроить Telegram-бота

1. Создайте бота через [@BotFather](https://t.me/BotFather), получите токен.
2. Укажите `BOT_TOKEN` в `.env`.
3. Узнайте свой `MASTER_CHAT_ID` — напишите боту [@userinfobot](https://t.me/userinfobot).

### 6. Создать папку для логов и запустить

```bash
mkdir -p logs
python bot.py
```

---

## Переменные окружения

| Переменная | Описание | Пример |
|------------|----------|--------|
| `BOT_TOKEN` | Токен Telegram-бота от BotFather | `7123456789:AAF...` |
| `MASTER_CHAT_ID` | Telegram ID мастера для уведомлений | `123456789` |
| `SPREADSHEET_ID` | ID Google Spreadsheet | `1BxiMV...` |
| `GOOGLE_CREDENTIALS_JSON` | Путь к JSON-ключу сервисного аккаунта | `credentials.json` |
| `WORK_START_HOUR` | Начало рабочего дня (часы) | `10` |
| `WORK_END_HOUR` | Конец рабочего дня (часы) | `20` |
| `SLOT_DURATION_MINUTES` | Длительность слота в минутах | `90` |
| `WORK_DAYS` | Рабочие дни (0=пн, 6=вс) | `0,1,2,3,4,5` |
| `PORTFOLIO_FILE_IDS` | file_id фотографий через запятую | `AgACAgIA...,AgACAgIA...` |

---

## Как добавить фото в портфолио

Telegram не принимает URL — нужны `file_id`. Получить их можно так:

1. Перешлите фото боту или отправьте фото в группу с ботом-администратором.
2. Используйте [@RawDataBot](https://t.me/RawDataBot) — он покажет `file_id` любого медиафайла.
3. Скопируйте `file_id` в `.env` в переменную `PORTFOLIO_FILE_IDS` через запятую.

---

## Как изменить услуги и цены

Откройте `config.py`, найдите словарь `SERVICES` и отредактируйте:

```python
SERVICES: dict[str, str] = {
    "💅 Маникюр классический": "1 500 ₽",
    "✨ Маникюр с гель-лаком": "2 200 ₽",
    # ... добавьте или измените строки
}
```

Изменения вступят в силу после перезапуска бота.

---

## Как изменить тексты FAQ

В `config.py` найдите словарь `FAQ_SECTIONS`:

```python
FAQ_SECTIONS: dict[str, str] = {
    "💰 Цены": "...",
    "📍 Адрес": "...",
    # ...
}
```

Ключ словаря — название кнопки, значение — текст ответа (поддерживает HTML).

---

## Структура проекта

```
manicure_bot/
├── bot.py                  # Точка входа
├── config.py               # Все константы и тексты
├── .env.example            # Шаблон переменных окружения
├── requirements.txt
├── README.md
│
├── handlers/               # FSM-хэндлеры и маршрутизация
│   ├── start.py            # /start, главное меню
│   ├── booking.py          # Запись (4 шага)
│   ├── profile.py          # Личный кабинет
│   ├── portfolio.py        # Галерея работ
│   ├── faq.py              # Часто задаваемые вопросы
│   └── reviews.py          # Сбор отзывов
│
├── keyboards/              # InlineKeyboard-фабрики
│   ├── main_menu.py
│   ├── booking_kb.py
│   ├── profile_kb.py
│   └── faq_kb.py
│
├── states/                 # FSM StatesGroup
│   └── states.py
│
├── services/               # Бизнес-логика
│   ├── sheets.py           # CRUD Google Sheets
│   ├── scheduler.py        # APScheduler
│   └── notifications.py    # Уведомления мастеру
│
└── utils/
    └── formatters.py       # Форматирование дат и карточек
```

---

## Схема Google Sheets

### Лист «Записи» (индекс 0)

| A | B | C | D | E | F | G | H | I |
|---|---|---|---|---|---|---|---|---|
| telegram_id | username | name | service | date | time | status | created_at | job_ids |

**Статусы:** `Подтверждено` · `Отменено` · `Перенесено` · `Выполнено`

Колонка `job_ids` — JSON-список ID задач APScheduler, например: `["uuid1", "uuid2"]`

### Лист «Отзывы» (индекс 1)

| A | B | C | D | E |
|---|---|---|---|---|
| telegram_id | username | date | rating | comment |


## Логирование

Логи пишутся в консоль и в файл `logs/bot.log` (ротация по 10 МБ, хранение 30 дней).
Уровень: `INFO`. Для отладки временно установите `DEBUG` в `bot.py`.

---
## 🤝 Автор
- Сокращение ручной обработки популярных вопросов на 40–60%
- Увеличение конверсии за счёт автоматизации общения
- Увеличение скорости работы за счет автоматизации постоянных запросов

