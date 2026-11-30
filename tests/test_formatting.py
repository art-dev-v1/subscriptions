from datetime import UTC, datetime, timedelta

from app.handlers.admin.subscribers import format_left as admin_format_left
from app.handlers.admin.subscribers import subscriber_line
from app.handlers.user.status import format_left as user_format_left
from app.repositories.subscriptions import ActiveSubscriber


def test_format_left_days() -> None:
    """Больше суток — показываются дни."""
    expires_at = datetime.now(UTC) + timedelta(days=3, hours=5)

    assert user_format_left(expires_at) == '3 дн.'


def test_format_left_hours() -> None:
    """Меньше суток — показываются часы."""
    expires_at = datetime.now(UTC) + timedelta(hours=5, minutes=30)

    assert user_format_left(expires_at) == '5 ч.'


def test_format_left_less_than_hour_shows_one() -> None:
    """Меньше часа — минимум один час, а не ноль."""
    expires_at = datetime.now(UTC) + timedelta(minutes=10)

    assert user_format_left(expires_at) == '1 ч.'


def test_format_left_expired_shows_one_hour() -> None:
    """Истёкший срок не даёт отрицательных значений."""
    expires_at = datetime.now(UTC) - timedelta(days=2)

    assert user_format_left(expires_at) == '1 ч.'


def test_admin_format_left_matches_user() -> None:
    """Форматирование в админке и у пользователя одинаковое."""
    expires_at = datetime.now(UTC) + timedelta(days=2)

    assert admin_format_left(expires_at) == user_format_left(expires_at)


def test_subscriber_line_with_username() -> None:
    """Строка подписчика содержит имя и username."""
    subscriber = ActiveSubscriber(
        user_id=1,
        username='art',
        full_name='Art Dev',
        expires_at=datetime.now(UTC) + timedelta(days=2, hours=1),
    )

    assert subscriber_line(1, subscriber) == '1. Art Dev (@art) — 2 дн.'


def test_subscriber_line_without_username() -> None:
    """Без username строка обходится без скобок."""
    subscriber = ActiveSubscriber(
        user_id=1,
        username=None,
        full_name='Art Dev',
        expires_at=datetime.now(UTC) + timedelta(hours=3, minutes=30),
    )

    assert subscriber_line(2, subscriber) == '2. Art Dev — 3 ч.'
