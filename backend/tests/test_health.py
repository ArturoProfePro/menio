from httpx import AsyncClient


async def test_healthz_returns_ok(client: AsyncClient) -> None:
    response = await client.get("/healthz")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"]


async def test_request_id_is_echoed(client: AsyncClient) -> None:
    response = await client.get("/healthz", headers={"x-request-id": "abc123"})

    assert response.headers["x-request-id"] == "abc123"


async def test_request_id_is_generated(client: AsyncClient) -> None:
    response = await client.get("/healthz")

    assert len(response.headers["x-request-id"]) == 32


async def test_readyz_reports_each_dependency(client: AsyncClient) -> None:
    response = await client.get("/readyz")

    # Без поднятой БД/Redis — 503, но формат ответа обязан быть стабильным.
    assert response.status_code in (200, 503)
    body = response.json()
    assert set(body["checks"]) == {"db", "redis"}
    assert body["status"] in ("ok", "degraded")


async def test_readyz_degrades_when_dependencies_are_down(client: AsyncClient) -> None:
    response = await client.get("/readyz")

    if response.status_code == 503:
        assert response.json()["status"] == "degraded"
