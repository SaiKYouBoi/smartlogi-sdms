from fastapi import APIRouter

from app.core.actors import ActorDep
from app.core.schemas import ErrorResponse
from app.modules.chatbot.dependencies import ChatbotServiceDep
from app.modules.chatbot.schemas import ChatAnswer, ChatMessage


router = APIRouter(responses={
    code: {"model": ErrorResponse} for code in (401, 422, 500, 502, 503, 504)
})


@router.post("/messages", response_model=ChatAnswer)
async def send_message(
    data: ChatMessage, actor: ActorDep, service: ChatbotServiceDep,
) -> ChatAnswer:
    # ActorDep authenticates every role; no role restriction or provider forwarding.
    return await service.reply(data)