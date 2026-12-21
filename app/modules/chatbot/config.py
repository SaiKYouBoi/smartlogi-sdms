from typing import Literal, Self

from pydantic import Field, HttpUrl, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ChatbotSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="CHATBOT_", extra="ignore",
        hide_input_in_errors=True,
    )

    enabled: bool = False
    base_url: HttpUrl | None = None
    allow_local_http: bool = False
    auth_mode: Literal["bearer", "none"] = "bearer"
    api_key: SecretStr | None = None
    model: str = Field(default="support-chatbot", min_length=1, max_length=200)
    max_tokens: int = Field(default=128, ge=1, le=512)
    timeout_seconds: float = Field(default=15.0, ge=1.0, le=60.0)

    @model_validator(mode="after")
    def validate_provider(self) -> Self:
        if not self.enabled:
            return self
        if self.base_url is None:
            raise ValueError("CHATBOT_BASE_URL is required when enabled.")
        url = self.base_url
        local_http = (
            self.allow_local_http
            and url.scheme == "http"
            and url.host in {"127.0.0.1", "vllm"}
        )
        if url.scheme != "https" and not local_http:
            raise ValueError("Use HTTPS, or explicitly enable HTTP for 127.0.0.1 or vllm.")
        if url.username or url.password or url.query or url.fragment:
            raise ValueError("Provider URL must not contain credentials, query, or fragment.")
        if self.auth_mode == "bearer":
            key = self.api_key.get_secret_value() if self.api_key else ""
            if not key.strip() or any(character.isspace() for character in key):
                raise ValueError("A nonblank, whitespace-free CHATBOT_API_KEY is required.")
        if not self.model.strip():
            raise ValueError("CHATBOT_MODEL cannot be blank.")
        return self
