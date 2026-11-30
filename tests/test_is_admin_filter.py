from types import SimpleNamespace

from app.filters.is_admin import IsAdminFilter


async def test_admin_passes(admin_id: int) -> None:
    """Событие от админа проходит фильтр."""
    event = SimpleNamespace(from_user=SimpleNamespace(id=admin_id))

    assert await IsAdminFilter()(event) is True


async def test_other_user_rejected(admin_id: int) -> None:
    """Событие от постороннего не проходит."""
    event = SimpleNamespace(from_user=SimpleNamespace(id=admin_id + 1))

    assert await IsAdminFilter()(event) is False


async def test_event_without_user_rejected() -> None:
    """Событие без from_user не проходит."""
    event = SimpleNamespace(from_user=None)

    assert await IsAdminFilter()(event) is False


async def test_event_without_attribute_rejected() -> None:
    """Объект без from_user не проходит."""
    assert await IsAdminFilter()(SimpleNamespace()) is False
