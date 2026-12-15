"""Fixtures for Kaufland-Angebote-Regional tests."""

from __future__ import annotations

import asyncio
import sys
import types

import pytest
import pytest_socket

# Mock fcntl on Windows so Home Assistant test helpers can be imported.
if sys.platform == "win32":
    fcntl = types.ModuleType("fcntl")
    fcntl.fcntl = lambda *args, **kwargs: 0  # type: ignore[attr-defined]
    fcntl.ioctl = lambda *args, **kwargs: 0  # type: ignore[attr-defined]
    sys.modules["fcntl"] = fcntl
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# Home Assistant's test plugin disables sockets during tests. The event loop
# needs a local socketpair on Windows, so keep sockets available in this suite.
pytest_socket.disable_socket = lambda *args, **kwargs: None
pytest_socket.enable_socket()


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable loading custom integrations in all tests."""
    yield
