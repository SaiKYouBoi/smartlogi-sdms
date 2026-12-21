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


