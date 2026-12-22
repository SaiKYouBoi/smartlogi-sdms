from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse

from app.api import api_router
from app.core.config import settings
from app.core.database import engine
from app.core.exception_handlers import register_exception_handlers
from app.core.logging import configure_logging
from app.modules.chatbot.client import ChatbotClient
from app.modules.chatbot.config import ChatbotSettings
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.docs import get_docs_user
from app.modules.auth.router import router as auth_router
from app.modules.delivery_history.router import tracking_router


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    application.state.chatbot_client = None
    try:
        config = ChatbotSettings()
        if not config.enabled:
            yield
        else:
            timeout = httpx.Timeout(
                config.timeout_seconds,
                connect=min(5.0, config.timeout_seconds),
                pool=min(2.0, config.timeout_seconds),
            )
            async with httpx.AsyncClient(
                timeout=timeout,
                limits=httpx.Limits(
                    max_connections=20, max_keepalive_connections=10,
                ),
                follow_redirects=False,
                trust_env=False,
            ) as http:
                application.state.chatbot_client = ChatbotClient(http, config)
                try:
                    yield
                finally:
                    application.state.chatbot_client = None
    finally:
        engine.dispose()




