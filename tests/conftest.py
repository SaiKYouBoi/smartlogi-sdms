"""Use test-only settings before importing application modules."""

import os
import secrets

# Never load development database credentials or contact the configured chatbot.
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "sqlite://")
os.environ["JWT_SECRET_KEY"] = secrets.token_urlsafe(48)
os.environ["CHATBOT_ENABLED"] = "false"
