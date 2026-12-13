import asyncio
import os
import time

from contextlib import asynccontextmanager
from typing import Callable
from random import uniform

from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import (
    Counter,
    Histogram,
    generate_latest,
    CONTENT_TYPE_LATEST,
)


FLAKY_PROB_DELAY = float(os.getenv("WEBAPP_FLAKY_PROB_DELAY") or 0.15)
FLAKY_PROB_500 = float(os.getenv("WEBAPP_FLAKY_PROB_500") or 0.1)
MIN_DELAY_MS = int(os.getenv("WEBAPP_MIN_DELAY_MS") or 1000)
MAX_DELAY_MS = int(os.getenv("WEBAPP_MAX_DELAY_MS") or 2000)


def validate_env():
    if not 0.0 <= FLAKY_PROB_DELAY <= 1.0:
        raise ValueError("Invalid FLAKY_PROB_DELAY")
    if not 0.0 <= FLAKY_PROB_500 <= 1.0:
        raise ValueError("Invalid FLAKY_PROB_500")
    if not 0 <= MIN_DELAY_MS <= MAX_DELAY_MS:
        raise ValueError("MIN_DELAY_MS > MAX_DELAY_MS")


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_env()
    yield


app = FastAPI(title="Sample app", version="1.0.0", lifespan=lifespan)
http_requests_total = Counter(
    "http_requests_total",
    "Получено HTTP запросов",
    ["method", "status", "path"],
)
http_request_duration_seconds = Histogram(
    "http_request_duration_seconds",
    "Время ответа",
    ["method", "path"],
    buckets=[0.005, 0.01, 0.1, 0.5, 1, 1.25, 1.5, 1.75, 2, 5],
)


@app.get(path="/healthy")
async def healthy():
    return {"status": "ok"}


@app.get(path="/flaky")
async def flaky():
    if uniform(0, 1) < FLAKY_PROB_500:
        raise HTTPException(
            status_code=500,
            detail="Unknown error",
        )
    if uniform(0, 1) < FLAKY_PROB_DELAY:
        delay_seconds = uniform(MIN_DELAY_MS / 1000, MAX_DELAY_MS / 1000)
        await asyncio.sleep(delay_seconds)
    return {"status": "ok"}


@app.middleware("http")
async def prometheus_middleware(request: Request, call_next: Callable):
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
    finally:
        duration = time.perf_counter() - start
        route = request.scope.get("route")
        path = route.path if route else "unmatched"
        http_request_duration_seconds.labels(
            method=request.method,
            path=path,
        ).observe(duration)
        http_requests_total.labels(
            method=request.method,
            path=path,
            status=status,
        ).inc()
    return response


@app.get(path="/metrics")
async def metrics():
    data = generate_latest()
    return Response(content=data, media_type=CONTENT_TYPE_LATEST)
