import asyncio
import json
import logging
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field

from app.modules.chatbot.config import ChatbotSettings
from app.modules.chatbot.errors import (
    ChatbotInvalidResponseError,
    ChatbotTimeoutError,
    ChatbotUnavailableError,
)
from app.modules.chatbot.schemas import AnswerText


logger = logging.getLogger(__name__)
MAX_PROVIDER_BYTES = 64 * 1024


class ProviderMessage(BaseModel):
    model_config = ConfigDict(extra="ignore")
    role: Literal["assistant"]
    content: AnswerText


class ProviderChoice(BaseModel):
    model_config = ConfigDict(extra="ignore")
    message: ProviderMessage
    finish_reason: Literal["stop", "length"]


class ProviderAnswer(BaseModel):
    # The request asks for one non-streaming answer, with no tools.
    model_config = ConfigDict(extra="ignore")
    choices: list[ProviderChoice] = Field(min_length=1, max_length=1)


class ChatbotClient:
    def __init__(self, http: httpx.AsyncClient, config: ChatbotSettings) -> None:
        self.http = http
        self.config = config

    async def answer(self, *, message: str, context: str) -> str:
        if not self.config.enabled or self.config.base_url is None:
            raise ChatbotUnavailableError("Support chat is currently unavailable.")

        payload = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": context},
                {"role": "user", "content": message},
            ],
            "max_tokens": self.config.max_tokens,
            "temperature": 0,
            "n": 1,
            "stream": False,
        }
        headers = {"Accept": "application/json", "Accept-Encoding": "identity"}
        if self.config.auth_mode == "bearer":
            if self.config.api_key is None:
                raise ChatbotUnavailableError("Support chat is currently unavailable.")
            headers["Authorization"] = (
                f"Bearer {self.config.api_key.get_secret_value()}"
            )

        try:
            # Covers pool acquisition, request, and receiving the whole response.
            async with asyncio.timeout(self.config.timeout_seconds):
                async with self.http.stream(
                    "POST", str(self.config.base_url), json=payload,
                    headers=headers,
                ) as response:
                    status = response.status_code
                    if status in (401, 403, 408, 429) or status >= 500:
                        logger.warning("chatbot_provider_failure status=%s", status)
                        raise ChatbotUnavailableError(
                            "Support chat is temporarily unavailable. Try again later."
                        )
                    if status != 200:
                        logger.warning("chatbot_provider_contract status=%s", status)
                        raise ChatbotInvalidResponseError(
                            "Support chat could not produce a valid answer."
                        )
                    media_type = response.headers.get("content-type", "")
                    media_type = media_type.split(";", 1)[0].strip().lower()
                    encoding = response.headers.get("content-encoding", "identity")
                    if media_type != "application/json" or encoding.lower() != "identity":
                        raise ChatbotInvalidResponseError(
                            "Support chat could not produce a valid answer."
                        )
                    body = bytearray()
                    async for chunk in response.aiter_bytes():
                        if len(body) + len(chunk) > MAX_PROVIDER_BYTES:
                            raise ChatbotInvalidResponseError(
                                "Support chat could not produce a valid answer."
                            )
                        body.extend(chunk)
        except httpx.PoolTimeout:
            logger.warning("chatbot_provider_failure category=pool_exhausted")
            raise ChatbotUnavailableError(
                "Support chat is busy. Try again later."
            ) from None
        except (httpx.TimeoutException, TimeoutError):
            logger.warning("chatbot_provider_failure category=timeout")
            raise ChatbotTimeoutError(
                "Support chat took too long to respond. Try again later."
            ) from None
        except httpx.RequestError:
            logger.warning("chatbot_provider_failure category=transport")
            raise ChatbotUnavailableError(
                "Support chat is temporarily unavailable. Try again later."
            ) from None

        try:
            data = json.loads(body)
            return ProviderAnswer.model_validate(data).choices[0].message.content
        except (ValueError, RecursionError):
            logger.warning("chatbot_provider_failure category=invalid_payload")
            raise ChatbotInvalidResponseError(
                "Support chat could not produce a valid answer."
            ) from None
