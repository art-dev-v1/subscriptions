from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.subscriptions import SubscriptionRepository
from app.repositories.users import UserRepository


async def test_extend_creates_subscription_from_now(session: AsyncSession) -> None:
    """Без подписки срок считается от текущего момента."""
    repository = SubscriptionRepository(session)
    before = datetime.now(UTC)

    subscription = await repository.extend_subscription(10, 30)

    assert subscription.user_id == 10
    assert subscription.notified is False
    assert subscription.expires_at >= before + timedelta(days=30)
    assert subscription.expires_at <= datetime.now(UTC) + timedelta(days=30)


async def test_extend_adds_term_to_active_subscription(session: AsyncSession) -> None:
    """Оплаченные дни не сгорают: срок прибавляется к действующему."""
    repository = SubscriptionRepository(session)
    first = await repository.extend_subscription(10, 30)
    first_expires = first.expires_at

    second = await repository.extend_subscription(10, 10)

    assert second.expires_at == first_expires + timedelta(days=10)


async def test_extend_from_now_when_expired(session: AsyncSession) -> None:
    """Истёкшая подписка продлевается от текущего момента."""
    repository = SubscriptionRepository(session)
    subscription = await repository.extend_subscription(10, 1)
    subscription.expires_at = datetime.now(UTC) - timedelta(days=5)
    await session.flush()

    renewed = await repository.extend_subscription(10, 30)

    assert renewed.expires_at > datetime.now(UTC) + timedelta(days=29)


async def test_extend_resets_notified_flag(session: AsyncSession) -> None:
    """Продление сбрасывает флаг напоминания."""
    repository = SubscriptionRepository(session)
    await repository.extend_subscription(10, 30)
    await repository.mark_notified(10)

    renewed = await repository.extend_subscription(10, 30)

    assert renewed.notified is False


async def test_extend_works_with_naive_datetime_from_sqlite(
    session: AsyncSession,
) -> None:
    """Регрессия: SQLite отдаёт naive expires_at, продление не должно падать."""
    repository = SubscriptionRepository(session)
    subscription = await repository.extend_subscription(10, 30)
    subscription.expires_at = subscription.expires_at.replace(tzinfo=None)
    await session.flush()

    renewed = await repository.extend_subscription(10, 10)

    assert renewed.expires_at > datetime.now(UTC)


async def test_extend_naive_expired_counts_from_now(session: AsyncSession) -> None:
    """Регрессия: naive-срок в прошлом тоже считается от текущего момента."""
    repository = SubscriptionRepository(session)
    subscription = await repository.extend_subscription(10, 1)
    subscription.expires_at = (
        datetime.now(UTC) - timedelta(days=5)
    ).replace(tzinfo=None)
    await session.flush()

    renewed = await repository.extend_subscription(10, 30)

    assert renewed.expires_at > datetime.now(UTC) + timedelta(days=29)


async def test_active_subscribers_expires_at_is_aware(session: AsyncSession) -> None:
    """Регрессия: в список админа срок отдаётся с таймзоной."""
    users = UserRepository(session)
    subscriptions = SubscriptionRepository(session)
    await users.upsert_user(1, 'art', 'Art Dev')
    await subscriptions.extend_subscription(1, 30)

    result = await subscriptions.get_active_subscribers()

    assert result[0].expires_at.tzinfo is not None


async def test_get_subscription_returns_none_for_unknown_user(
    session: AsyncSession,
) -> None:
    """Неизвестный пользователь даёт None."""
    repository = SubscriptionRepository(session)

    assert await repository.get_subscription(999) is None


async def test_get_expiring_returns_only_window(session: AsyncSession) -> None:
    """В выборку попадают только подписки внутри окна и без отметки."""
    repository = SubscriptionRepository(session)
    now = datetime.now(UTC)

    soon = await repository.extend_subscription(1, 1)
    soon.expires_at = now + timedelta(hours=2)
    later = await repository.extend_subscription(2, 1)
    later.expires_at = now + timedelta(hours=48)
    expired = await repository.extend_subscription(3, 1)
    expired.expires_at = now - timedelta(hours=1)
    await session.flush()

    result = await repository.get_expiring_subscriptions(24)

    assert [item.user_id for item in result] == [1]


async def test_get_expiring_skips_notified(session: AsyncSession) -> None:
    """Уже отмеченные подписки в выборку не попадают."""
    repository = SubscriptionRepository(session)
    subscription = await repository.extend_subscription(1, 1)
    subscription.expires_at = datetime.now(UTC) + timedelta(hours=2)
    await session.flush()
    await repository.mark_notified(1)

    assert await repository.get_expiring_subscriptions(24) == []


async def test_get_expiring_orders_by_expires_at(session: AsyncSession) -> None:
    """Ближайшие к концу идут первыми."""
    repository = SubscriptionRepository(session)
    now = datetime.now(UTC)
    first = await repository.extend_subscription(1, 1)
    first.expires_at = now + timedelta(hours=5)
    second = await repository.extend_subscription(2, 1)
    second.expires_at = now + timedelta(hours=1)
    await session.flush()

    result = await repository.get_expiring_subscriptions(24)

    assert [item.user_id for item in result] == [2, 1]


async def test_mark_notified_sets_flag(session: AsyncSession) -> None:
    """Отметка выставляется в True."""
    repository = SubscriptionRepository(session)
    await repository.extend_subscription(10, 30)

    await repository.mark_notified(10)
    subscription = await repository.get_subscription(10)

    assert subscription is not None
    assert subscription.notified is True


async def test_mark_notified_unknown_user_does_nothing(session: AsyncSession) -> None:
    """Отметка для неизвестного пользователя не падает."""
    repository = SubscriptionRepository(session)

    await repository.mark_notified(999)

    assert await repository.get_subscription(999) is None


async def test_get_active_subscribers_joins_names(session: AsyncSession) -> None:
    """Список активных подписчиков содержит имена из users."""
    users = UserRepository(session)
    subscriptions = SubscriptionRepository(session)
    await users.upsert_user(1, 'art', 'Art Dev')
    await subscriptions.extend_subscription(1, 30)

    result = await subscriptions.get_active_subscribers()

    assert len(result) == 1
    assert result[0].user_id == 1
    assert result[0].username == 'art'
    assert result[0].full_name == 'Art Dev'


async def test_get_active_subscribers_skips_expired(session: AsyncSession) -> None:
    """Истёкшие подписки в список не попадают."""
    users = UserRepository(session)
    subscriptions = SubscriptionRepository(session)
    await users.upsert_user(1, 'art', 'Art Dev')
    subscription = await subscriptions.extend_subscription(1, 1)
    subscription.expires_at = datetime.now(UTC) - timedelta(days=1)
    await session.flush()

    assert await subscriptions.get_active_subscribers() == []


async def test_get_active_subscribers_orders_by_expires_at(
    session: AsyncSession,
) -> None:
    """Ближайшие к концу подписки идут первыми."""
    users = UserRepository(session)
    subscriptions = SubscriptionRepository(session)
    now = datetime.now(UTC)
    await users.upsert_user(1, 'a', 'A')
    await users.upsert_user(2, 'b', 'B')
    first = await subscriptions.extend_subscription(1, 1)
    first.expires_at = now + timedelta(days=10)
    second = await subscriptions.extend_subscription(2, 1)
    second.expires_at = now + timedelta(days=2)
    await session.flush()

    result = await subscriptions.get_active_subscribers()

    assert [item.user_id for item in result] == [2, 1]
