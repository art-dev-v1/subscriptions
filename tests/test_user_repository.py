from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.users import UserRepository


async def test_upsert_user_creates_row(session: AsyncSession) -> None:
    """Новый пользователь создаётся с именем и username."""
    repository = UserRepository(session)

    user = await repository.upsert_user(10, 'art', 'Art Dev')

    assert user.user_id == 10
    assert user.username == 'art'
    assert user.full_name == 'Art Dev'


async def test_upsert_user_updates_existing_row(session: AsyncSession) -> None:
    """Повторный вызов обновляет имя и username, а не создаёт дубль."""
    repository = UserRepository(session)
    await repository.upsert_user(10, 'art', 'Art Dev')

    user = await repository.upsert_user(10, 'art_new', 'Art Dev New')

    assert user.username == 'art_new'
    assert user.full_name == 'Art Dev New'
    assert await repository.get_user(10) is not None


async def test_upsert_user_accepts_missing_username(session: AsyncSession) -> None:
    """Пользователь без username сохраняется с NULL."""
    repository = UserRepository(session)

    user = await repository.upsert_user(11, None, 'No Username')

    assert user.username is None


async def test_get_user_returns_none_for_unknown_id(session: AsyncSession) -> None:
    """Неизвестный id даёт None."""
    repository = UserRepository(session)

    assert await repository.get_user(999) is None


async def test_upsert_user_keeps_single_row(session: AsyncSession) -> None:
    """Повторные upsert не плодят строки."""
    repository = UserRepository(session)
    for _ in range(3):
        await repository.upsert_user(10, 'art', 'Art Dev')

    user = await repository.get_user(10)

    assert user is not None
    assert user.full_name == 'Art Dev'
