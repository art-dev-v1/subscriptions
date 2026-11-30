# subscriptions

Бот платных подписок на Telegram-канал за звёзды. Polling, один процесс, SQLite.

Админ создаёт тарифы, пользователь платит звёздами и получает одноразовую ссылку
в закрытый канал на срок подписки. Бот сам напоминает об окончании и снимает
доступ, когда срок вышел. Платежи выгружаются в xlsx.

## Возможности

- Тарифы с ценой в звёздах и сроком в днях.
- Оплата звёздами Telegram, выдача одноразовой ссылки в канал.
- Автоматическое снятие доступа по истечении срока.
- Напоминания об окончании подписки по крону.
- Админ-панель: тарифы, подписчики, платежи.
- Выгрузка платежей в xlsx.

## Стек

- Python 3.14, aiogram 3
- SQLAlchemy 2 (async) + SQLite (aiosqlite)
- Alembic для миграций
- pydantic-settings для конфига
- openpyxl для выгрузки платежей

## Запуск

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python main.py
```

Бот должен быть админом канала с правом приглашать пользователей.

## Настройка

| Переменная | Описание |
|---|---|
| `BOT_TOKEN` | Токен бота от @BotFather |
| `ADMIN_ID` | Telegram ID администратора |
| `CHANNEL_ID` | ID закрытого канала |
| `START_MESSAGE_TEXT` | Текст приветствия |
| `INVITE_LINK_TTL_HOURS` | Сколько живёт ссылка-приглашение |
| `EXPIRING_NOTICE_HOURS` | За сколько часов предупреждать об окончании |
| `DEBUG` | `true` для подробных логов |

## Напоминания об окончании подписки

Скрипт `scripts/notify_expiring.py` рассылает предупреждения тем, у кого подписка
истекает в ближайшие `EXPIRING_NOTICE_HOURS` часов. Флаг `notified` в таблице
`subscriptions` не даёт написать одному человеку дважды; при продлении флаг
сбрасывается.

Запуск по крону раз в час:

```cron
0 * * * * cd /home/art-dev/dev/subscriptions && .venv/bin/python scripts/notify_expiring.py >> data/notify.log 2>&1
```

## Тесты

```bash
.venv/bin/pytest
```

## Структура

- `app/core` — конфиг, логирование, база, UnitOfWork
- `app/tables` — модели SQLAlchemy
- `app/repositories` — доступ к данным
- `app/services` — выгрузка платежей в xlsx
- `app/middlewares` — uow, синхронизация пользователя, только приватный чат, троттлинг, ретраи
- `app/handlers` — админские и пользовательские хендлеры
- `scripts` — крон-скрипты
