from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.tables.subscriptions import Subscription
from app.tables.users import User


def as_utc(value: datetime) -> datetime:
    """Приводит время из базы к aware-UTC.

    SQLite не хранит таймзону и возвращает naive datetime, хотя колонка
    объявлена как DateTime(timezone=True). Без приведения сравнение с
    datetime.now(UTC) падает с TypeError.
    """
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


@dataclass(frozen=True, slots=True)
class ActiveSubscriber:
    """Строка списка активных подписчиков для админа."""

    user_id: int
    username: str | None
    full_name: str
    expires_at: datetime


class SubscriptionRepository:
    """Доступ к таблице подписок."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def extend_subscription(self, user_id: int, term: int) -> Subscription:
        """Продлевает подписку на term дней.

        Если подписки нет — создаёт её от текущего момента. Если есть и ещё
        действует — прибавляет срок к expires_at, чтобы оплаченные дни не
        сгорали. Если срок уже истёк — считает от текущего момента.
        """
        now = datetime.now(UTC)
        subscription = await self.get_subscription(user_id)
        if subscription is None:
            subscription = Subscription(
                user_id=user_id, expires_at=now + timedelta(days=term)
            )
            self._session.add(subscription)
            await self._session.flush()
            return subscription

        base = as_utc(subscription.expires_at)
        if base <= now:
            base = now
        subscription.expires_at = base + timedelta(days=term)
        # Срок сдвинулся — напоминание снова актуально.
        subscription.notified = False
        await self._session.flush()
        return subscription

    async def get_subscription(self, user_id: int) -> Subscription | None:
        """Возвращает подписку пользователя или None."""
        result = await self._session.execute(
            select(Subscription).where(Subscription.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_expiring_subscriptions(self, hours: int) -> list[Subscription]:
        """Возвращает подписки, истекающие в ближайшие hours часов.

        Уже истёкшие и уже отмеченные подписки не попадают в выборку: первым
        напоминать не о чем, вторым уже напомнили.
        """
        now = datetime.now(UTC)
        result = await self._session.execute(
            select(Subscription)
            .where(Subscription.expires_at > now)
            .where(Subscription.expires_at <= now + timedelta(hours=hours))
            .where(Subscription.notified.is_(False))
            .order_by(Subscription.expires_at)
        )
        return list(result.scalars().all())

    async def mark_notified(self, user_id: int) -> None:
        """Отмечает, что напоминание пользователю отправлено."""
        subscription = await self.get_subscription(user_id)
        if subscription is None:
            return
        subscription.notified = True
        await self._session.flush()

    async def get_active_subscribers(self) -> list[ActiveSubscriber]:
        """Возвращает действующие подписки с именами, ближайшие к концу — первыми."""
        now = datetime.now(UTC)
        result = await self._session.execute(
            select(Subscription, User)
            .join(User, User.user_id == Subscription.user_id)
            .where(Subscription.expires_at > now)
            .order_by(Subscription.expires_at)
        )
        return [
            ActiveSubscriber(
                user_id=subscription.user_id,
                username=user.username,
                full_name=user.full_name,
                expires_at=as_utc(subscription.expires_at),
            )
            for subscription, user in result.all()
        ]
