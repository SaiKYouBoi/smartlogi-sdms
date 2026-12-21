from typing import Annotated

from fastapi import Depends, Request

from app.modules.chatbot.client import ChatbotClient
from app.modules.chatbot.errors import ChatbotUnavailableError
from app.modules.chatbot.service import ChatbotService


async def get_chatbot_service(request: Request) -> ChatbotService:
    client: ChatbotClient | None = getattr(
        request.app.state, "chatbot_client", None,
    )
    if client is None:
        raise ChatbotUnavailableError("Support chat is currently unavailable.")
    return ChatbotService(client)


ChatbotServiceDep = Annotated[ChatbotService, Depends(get_chatbot_service)]
