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


class ChatbotApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.requests = []
        self.response = httpx.Response(200, json=completion())

        def provider(request):
            self.requests.append(request)
            return self.response

        self.provider_http = RealAsyncClient(transport=httpx.MockTransport(provider))
        self.enterContext(patch("app.main.ChatbotSettings", return_value=settings()))
        self.enterContext(patch("app.main.httpx.AsyncClient", return_value=self.provider_http))
        self.app = create_app()
        await self.enterAsyncContext(self.app.router.lifespan_context(self.app))

        async def authenticated_actor():
            return CurrentActor(subject="test-sender", role="sender", sender_client_id=1)

        self.app.dependency_overrides[get_current_actor] = authenticated_actor
        def authenticated_user():
            return CurrentUser(
                id=1, email="sender@example.com", role=Role.CLIENT_EXPEDITEUR,
                is_active=True, creation_date=datetime.now(timezone.utc),
                sender_client_id=1, courier_id=None,
            )

        self.app.dependency_overrides[get_current_user] = authenticated_user
        self.app.dependency_overrides[get_docs_user] = authenticated_user
        self.http = await self.enterAsyncContext(RealAsyncClient(
            transport=httpx.ASGITransport(app=self.app), base_url="http://test",
        ))

    async def test_full_route_service_client_flow(self):
        response = await self.http.post(
            "/api/v1/chatbot/messages", json={"message": "  Explain transit  "},
            headers={"Authorization": "Bearer application-test-token"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"answer": "In transit means transport is in progress."})
        self.assertEqual(len(self.requests), 1)
        request = self.requests[0]
        self.assertNotIn("authorization", request.headers)
        self.assertEqual(json.loads(request.content)["messages"], [
            {"role": "system", "content": SUPPORT_CONTEXT},
            {"role": "user", "content": "Explain transit"},
        ])

    async def test_every_authenticated_role_can_use_chat(self):
        for actor in (
            CurrentActor(subject="manager", role="manager"),
            CurrentActor(subject="sender", role="sender", sender_client_id=1),
            CurrentActor(subject="courier", role="courier", courier_id=1),
        ):
            async def authenticated_actor():
                return actor

            self.app.dependency_overrides[get_current_actor] = authenticated_actor
            response = await self.http.post("/api/v1/chatbot/messages", json={"message": "Hi"})
            self.assertEqual(response.status_code, 200)

    async def test_invalid_input_does_not_reach_provider(self):
        for payload in ({}, {"message": None}, {"message": 7}, {"message": " "},
                        {"message": "x" * 2001}, {"message": "Hi", "role": "system"}):
            response = await self.http.post("/api/v1/chatbot/messages", json=payload)
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.json()["error"]["code"], "VALIDATION_ERROR")
        self.assertEqual(self.requests, [])

    async def test_missing_authentication_returns_401(self):
        self.app.dependency_overrides.pop(get_current_actor)
        self.app.dependency_overrides.pop(get_current_user)
        response = await self.http.post("/api/v1/chatbot/messages", json={"message": "Hi"})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.headers["www-authenticate"], "Bearer")
        self.assertEqual(self.requests, [])

    async def test_provider_errors_use_application_envelope(self):
        self.response = httpx.Response(503, text="private diagnostic")
        response = await self.http.post("/api/v1/chatbot/messages", json={"message": "Hi"})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"]["code"], "CHATBOT_UNAVAILABLE")
        self.assertEqual(response.json()["error"]["details"], {})
        self.assertNotIn("private diagnostic", response.text)

    async def test_unavailable_client_returns_503(self):
        self.app.state.chatbot_client = None
        response = await self.http.post("/api/v1/chatbot/messages", json={"message": "Hi"})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.requests, [])

    async def test_openapi_and_existing_routes_remain_available(self):
        response = await self.http.get("/openapi.json")
        paths = response.json()["paths"]
        self.assertIn("/api/v1/chatbot/messages", paths)
        self.assertIn("/api/v1/parcels", paths)
        self.assertIn("/public/colis/{id}/statut", paths)
        self.assertIn("/health", paths)
        self.assertEqual(self.requests, [])


class ChatbotLifespanTests(unittest.IsolatedAsyncioTestCase):
    async def test_client_cleanup_including_exceptional_shutdown(self):
        for fail in (False, True):
            application = FastAPI()
            http = RealAsyncClient()
            with patch("app.main.ChatbotSettings", return_value=settings()), \
                 patch("app.main.httpx.AsyncClient", return_value=http) as factory, \
                 patch("app.main.engine.dispose") as dispose:
                try:
                    async with lifespan(application):
                        self.assertIs(application.state.chatbot_client.http, http)
                        self.assertFalse(http.is_closed)
                        if fail:
                            raise RuntimeError("test shutdown")
                except RuntimeError:
                    self.assertTrue(fail)
                self.assertTrue(http.is_closed)
                self.assertIsNone(application.state.chatbot_client)
                dispose.assert_called_once()
                factory.assert_called_once()
                self.assertFalse(factory.call_args.kwargs["follow_redirects"])

    async def test_disabled_chat_does_not_create_http_client(self):
        application = FastAPI()
        with patch("app.main.ChatbotSettings", return_value=settings(enabled=False)), \
             patch("app.main.httpx.AsyncClient") as factory, \
             patch("app.main.engine.dispose") as dispose:
            async with lifespan(application):
                self.assertIsNone(application.state.chatbot_client)
            factory.assert_not_called()
            dispose.assert_called_once()
