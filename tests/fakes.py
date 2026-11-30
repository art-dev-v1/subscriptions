from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.methods import TelegramMethod
from aiogram.types import Chat, ChatInviteLink, Message, Update, User


class FakeSession(BaseSession):
    """Сессия бота без сети: запоминает вызовы и отдаёт заготовленные ответы.

    Нужна, чтобы прогонять события через настоящий Dispatcher и проверять,
    что бот отправил пользователю, не обращаясь к Telegram.
    """

    def __init__(self) -> None:
        super().__init__()
        self.requests: list[TelegramMethod[Any]] = []
        # Ответы по имени метода: без них бот получит True вместо объекта.
        self.responses: dict[str, Any] = {
            'CreateChatInviteLink': ChatInviteLink(
                invite_link='https://t.me/+test-invite',
                creator=User(id=1, is_bot=True, first_name='Bot'),
                creates_join_request=False,
                is_primary=False,
                is_revoked=False,
            ),
        }

    async def make_request(
        self, bot: Bot, method: TelegramMethod[Any], timeout: int | None = None
    ) -> Any:
        self.requests.append(method)
        name = type(method).__name__
        if name in self.responses:
            response = self.responses[name]
            if isinstance(response, Exception):
                raise response
            return response
        return True

    async def stream_content(
        self,
        url: str,
        headers: dict[str, Any] | None = None,
        timeout: int = 30,
        chunk_size: int = 65536,
        raise_for_status: bool = True,
    ) -> AsyncIterator[bytes]:
        """Потоковая загрузка в тестах не используется."""
        yield b''

    async def close(self) -> None:
        """Закрывать нечего: сети нет."""
        return None

    def methods(self, name: str) -> list[TelegramMethod[Any]]:
        """Все вызовы указанного метода в порядке отправки."""
        return [request for request in self.requests if type(request).__name__ == name]


def make_user(user_id: int = 10, username: str | None = 'art') -> User:
    """Пользователь Telegram."""
    return User(id=user_id, is_bot=False, first_name='Art', username=username)


def make_chat(chat_id: int = 10) -> Chat:
    """Приватный чат пользователя."""
    return Chat(id=chat_id, type='private')


def make_message(
    text: str = '/start',
    user_id: int = 10,
    message_id: int = 1,
    **kwargs: Any,
) -> Message:
    """Входящее сообщение от пользователя."""
    return Message(
        message_id=message_id,
        date=datetime.now(UTC),
        chat=make_chat(user_id),
        from_user=make_user(user_id),
        text=text,
        **kwargs,
    )


def make_update_message(message: Message) -> Update:
    """Update с сообщением."""
    return Update(update_id=1, message=message)
