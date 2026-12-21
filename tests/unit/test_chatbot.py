"""Offline chatbot contract, API, and lifecycle checks; no model or DB needed.

Run with: python -m pytest tests/unit/test_chatbot.py
"""

import asyncio
import json
import os
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

import httpx
from fastapi import FastAPI
from pydantic import ValidationError

from app.core.actors import CurrentActor, get_current_actor
from app.main import create_app, lifespan
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.docs import get_docs_user
from app.modules.auth.schemas import CurrentUser
from app.modules.auth.roles import Role
from app.modules.chatbot.client import ChatbotClient
from app.modules.chatbot.config import ChatbotSettings
from app.modules.chatbot.errors import (
    ChatbotInvalidResponseError,
    ChatbotTimeoutError,
    ChatbotUnavailableError,
)
from app.modules.chatbot.service import SUPPORT_CONTEXT


RealAsyncClient = httpx.AsyncClient


def settings(**overrides) -> ChatbotSettings:
    values = {
        "enabled": True,
        "base_url": "https://provider.example.invalid/v1/chat/completions",
        "auth_mode": "none",
        "model": "support-chatbot",
        "max_tokens": 128,
        "timeout_seconds": 1,
    }
    with patch.dict(os.environ, {}, clear=True):
        return ChatbotSettings(_env_file=None, **(values | overrides))


def completion(content="In transit means transport is in progress.") -> dict:
    return {
        "model": "support-chatbot",
        "choices": [{
            "message": {"role": "assistant", "content": content},
            "finish_reason": "stop",
        }],
        "usage": {"completion_tokens": 12},
    }


class ChatbotSettingsTests(unittest.TestCase):
    def test_loopback_http_requires_explicit_opt_in(self):
        url = "http://127.0.0.1:8001/v1/chat/completions"
        with self.assertRaises(ValidationError):
            settings(base_url=url)
        self.assertEqual(
            settings(base_url=url, allow_local_http=True).base_url.host,
            "127.0.0.1",
        )

    def test_opt_in_does_not_allow_remote_http_or_url_credentials(self):
        for url in (
            "http://provider.example.invalid/chat",
            "http://127.0.0.1.example.invalid/chat",
            "https://user:secret@provider.example.invalid/chat",
            "https://provider.example.invalid/chat?key=secret",
            "https://provider.example.invalid/chat#fragment",
        ):
            with self.subTest(url=url), self.assertRaises(ValidationError):
                settings(base_url=url, allow_local_http=True)

    def test_invalid_settings_fail(self):
        for overrides in (
            {"base_url": None}, {"model": " "}, {"model": None},
            {"max_tokens": 0}, {"max_tokens": 513},
            {"timeout_seconds": 0}, {"timeout_seconds": 61},
            {"auth_mode": "bearer", "api_key": None},
            {"auth_mode": "bearer", "api_key": "contains whitespace"},
        ):
            with self.subTest(fields=list(overrides)), self.assertRaises(ValidationError):
                settings(**overrides)

    def test_disabled_needs_no_provider_configuration(self):
        with patch.dict(os.environ, {}, clear=True):
            config = ChatbotSettings(_env_file=None)
        self.assertFalse(config.enabled)
        self.assertIsNone(config.base_url)


class ChatbotClientTests(unittest.IsolatedAsyncioTestCase):
    async def invoke(self, handler, **overrides) -> str:
        async with RealAsyncClient(
            transport=httpx.MockTransport(handler), follow_redirects=False,
        ) as http:
            return await ChatbotClient(http, settings(**overrides)).answer(
                message="Explain transit", context="Approved context",
            )

    async def test_vllm_request_and_response_mapping(self):
        requests = []

        def handler(request):
            requests.append(request)
            self.assertEqual(request.method, "POST")
            self.assertEqual(request.url.path, "/v1/chat/completions")
            self.assertNotIn("authorization", request.headers)
            self.assertEqual(json.loads(request.content), {
                "model": "support-chatbot",
                "messages": [
                    {"role": "system", "content": "Approved context"},
                    {"role": "user", "content": "Explain transit"},
                ],
                "max_tokens": 64, "temperature": 0, "n": 1, "stream": False,
            })
            return httpx.Response(200, json=completion("  A useful answer.  "))

        self.assertEqual(await self.invoke(handler, max_tokens=64), "A useful answer.")
        self.assertEqual(len(requests), 1)

    async def test_provider_auth_uses_server_credential(self):
        def handler(request):
            self.assertEqual(request.headers["authorization"], "Bearer provider-test-key")
            return httpx.Response(200, json=completion())

        await self.invoke(handler, auth_mode="bearer", api_key="provider-test-key")

    async def test_http_failures_are_mapped_without_retry_or_body_leak(self):
        for status, expected in (
            (401, ChatbotUnavailableError), (403, ChatbotUnavailableError),
            (429, ChatbotUnavailableError), (500, ChatbotUnavailableError),
            (503, ChatbotUnavailableError), (400, ChatbotInvalidResponseError),
            (302, ChatbotInvalidResponseError),
        ):
            calls = []

            def handler(request):
                calls.append(request)
                return httpx.Response(status, text="private provider diagnostic")

            with self.subTest(status=status), self.assertRaises(expected) as raised:
                await self.invoke(handler)
            self.assertEqual(len(calls), 1)
            self.assertNotIn("private provider diagnostic", str(raised.exception))

    async def test_transport_errors_and_timeouts(self):
        for failure, expected in (
            (httpx.ConnectError, ChatbotUnavailableError),
            (httpx.PoolTimeout, ChatbotUnavailableError),
            (httpx.ReadTimeout, ChatbotTimeoutError),
        ):
            def handler(request):
                raise failure("private transport detail", request=request)

            with self.subTest(failure=failure), self.assertRaises(expected):
                await self.invoke(handler)

    async def test_total_deadline_is_enforced(self):
        async def handler(request):
            await asyncio.sleep(2)
            return httpx.Response(200, json=completion())

        with self.assertRaises(ChatbotTimeoutError):
            await self.invoke(handler)

    async def test_invalid_response_shapes_and_size(self):
        bad_role = completion()
        bad_role["choices"][0]["message"]["role"] = "user"
        tool_call = completion()
        tool_call["choices"][0]["finish_reason"] = "tool_calls"
        payloads = [
            {}, [], {"answer": "Old provider format"}, {"choices": []},
            {"choices": [{"message": {}}]}, completion(None), completion(123),
            completion(" "), completion("x" * 8001), bad_role, tool_call,
            completion() | {"metadata": "x" * 65536},
        ]
        for payload in payloads:
            with self.subTest(payload_type=type(payload).__name__):
                with self.assertRaises(ChatbotInvalidResponseError):
                    await self.invoke(lambda request: httpx.Response(200, json=payload))

    async def test_invalid_json_and_content_type(self):
        for content, content_type in ((b"{", "application/json"), (b"ok", "text/plain")):
            with self.subTest(content_type=content_type):
                with self.assertRaises(ChatbotInvalidResponseError):
                    await self.invoke(lambda request: httpx.Response(
                        200, content=content, headers={"content-type": content_type},
                    ))

    async def test_disabled_does_not_call_provider(self):
        def handler(request):
            self.fail("Disabled chat contacted the provider.")

        with self.assertRaises(ChatbotUnavailableError):
            await self.invoke(handler, enabled=False)




