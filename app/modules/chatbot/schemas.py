from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints


MessageText = Annotated[
    str, StringConstraints(
        strict=True, strip_whitespace=True, min_length=1, max_length=2000,
    ),
]
AnswerText = Annotated[
    str, StringConstraints(
        strict=True, strip_whitespace=True, min_length=1, max_length=8000,
    ),
]


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: MessageText


class ChatAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: AnswerText