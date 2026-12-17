"""Unit tests for domain-agnostic hex_fastapi_core.core primitives."""

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from hex_fastapi_core.core import (
    LibraryConfig,
    NotFoundError,
    register_exception_handlers,
)


def test_library_config_defaults_and_validation() -> None:
    cfg = LibraryConfig()
    assert cfg.default_page_size == 50
    assert cfg.max_page_size == 200

    with pytest.raises(ValueError, match="default_page_size cannot exceed max_page_size"):
        LibraryConfig(default_page_size=250, max_page_size=200)


async def test_register_exception_handlers_maps_library_error() -> None:
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/missing")
    async def missing() -> None:
        raise NotFoundError("Resource missing")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/missing")

    assert resp.status_code == 404
    assert resp.json() == {"detail": "Resource missing"}
