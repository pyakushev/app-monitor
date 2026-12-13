import re

from pytest import MonkeyPatch
from time import perf_counter

from prometheus_client import CONTENT_TYPE_LATEST
from fastapi.testclient import TestClient

from app.main import app, FLAKY_PROB_500, FLAKY_PROB_DELAY

client = TestClient(app)


def test_healthy():
    response = client.get("/healthy")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_flaky_500(monkeypatch: MonkeyPatch):
    def patch_uniform_500(*args, **kwargs):
        return FLAKY_PROB_500 - 0.01

    monkeypatch.setattr("app.main.uniform", patch_uniform_500)

    response = client.get("/flaky")
    assert response.status_code == 500


def test_flaky_delay(monkeypatch: MonkeyPatch):
    monkeypatch.setattr("app.main.MAX_DELAY_MS", 1000)
    monkeypatch.setattr("app.main.MIN_DELAY_MS", 1000)

    def patch_uniform_delay(start, end):
        if start == 0 and end == 1:
            return FLAKY_PROB_DELAY - 0.01
        if start == 1 and end == 1:
            return 1
        raise AssertionError(f"unexpected uniform({start}, {end})")

    monkeypatch.setattr("app.main.uniform", patch_uniform_delay)

    start = perf_counter()
    response = client.get("/flaky")
    elapsed = perf_counter() - start

    assert elapsed >= 1
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_flaky_ok(monkeypatch: MonkeyPatch):
    def patch_uniform_ok(start, end):
        if start == 0 and end == 1:
            return 1.0
        return start

    monkeypatch.setattr("app.main.uniform", patch_uniform_ok)

    start = perf_counter()
    response = client.get("/flaky")
    elapsed = perf_counter() - start

    assert elapsed < 1
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def get_counter(
    content: str,
    name: str,
    method: str,
    path: str,
    status: str,
) -> float | None:
    """
    Ищет в тексте /metrics строку счётчика:

        name{method="GET",path="/healthy",status="200"} 1.0

    Возвращает значение как float или None, если строки нет.
    """
    pattern = (
        re.escape(name)
        + r'\{method="' + re.escape(method) + r'",'
        + r'path="' + re.escape(path) + r'",'
        + r'status="' + re.escape(status) + r'"\} '
        + r'(\d+(?:\.\d+)?)$'
    )
    m = re.search(pattern, content, re.MULTILINE)
    return float(m.group(1)) if m else None


def test_metrics():
    client.get("/healthy")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert response.headers["Content-Type"] == CONTENT_TYPE_LATEST
    content = response.text
    assert "http_requests_total" in content

    init_value = get_counter(content, "http_requests_total", "GET", "/healthy", "200")
    assert init_value is not None

    for _ in range(5):
        client.get("/healthy")

    response = client.get("/metrics")
    assert response.status_code == 200
    assert response.headers["Content-Type"] == CONTENT_TYPE_LATEST
    content = response.text
    assert "http_requests_total" in content

    value = get_counter(content, "http_requests_total", "GET", "/healthy", "200")
    assert value is not None
    assert value - init_value == 5


def test_404():
    client.get("/does-not-exist")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert response.headers["Content-Type"] == CONTENT_TYPE_LATEST
    content = response.text
    assert "http_requests_total" in content

    init_value = get_counter(content, "http_requests_total", "GET", "unmatched", "404")
    assert init_value is not None

    for _ in range(5):
        client.get("/does-not-exist")

    response = client.get("/metrics")
    assert response.status_code == 200
    content = response.text
    assert "http_requests_total" in content

    assert get_counter(content, "http_requests_total", "GET", "/does-not-exist", "404") is None


def test_middleware_handles_exceptions(monkeypatch: MonkeyPatch):
    def raise_exception(*args, **kwargs):
        raise RuntimeError("Hello, world!")

    monkeypatch.setattr("app.main.uniform", raise_exception)

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/metrics")
        assert response.status_code == 200
        assert response.headers["Content-Type"] == CONTENT_TYPE_LATEST
        content = response.text
        init_value = get_counter(content, "http_requests_total", "GET", "/flaky", "500")
        if init_value is None:
            init_value = 0

        response = client.get('/flaky')
        assert response.status_code == 500

        response = client.get("/metrics")
        assert response.status_code == 200
        assert response.headers["Content-Type"] == CONTENT_TYPE_LATEST
        content = response.text
        assert "http_requests_total" in content

        value = get_counter(content, "http_requests_total", "GET", "/flaky", "500")
        assert value is not None
        assert value - init_value == 1
