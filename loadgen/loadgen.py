import argparse
import asyncio
import httpx
import os
import random
import signal
import sys
import logging

from time import perf_counter
from urllib.parse import urlparse


URLType = httpx.URL | str
LOG = logging.getLogger("loadgen")

DEFAULT_RPS = 5
DEFAULT_TIMEOUT = 10.0
DEFAULT_PATH = "/"
DEFAULT_SHUTDOWN_TIMEOUT = 5.0


def _split_env_list(name: str) -> list[str] | None:
    raw = os.getenv(name)
    if not raw:
        return None
    return [x for x in (p.strip() for p in raw.split(",")) if x]


def init_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="loadgen.py",
        description="Load generator",
    )
    parser.add_argument(
        "--rps",
        type=int,
        default=int(os.getenv("LOADGEN_RPS") or DEFAULT_RPS),
        help=f"requests per second (default: {DEFAULT_RPS}, env: LOADGEN_RPS)",
    )
    parser.add_argument(
        "--url",
        type=str,
        default=os.getenv("LOADGEN_URL"),
        help="base URL, e.g. http://localhost:8080 (env: LOADGEN_URL)",
    )
    parser.add_argument(
        "--paths",
        nargs="+",
        default=_split_env_list("LOADGEN_PATHS") or [DEFAULT_PATH],
        help="paths to hit, space-separated (env: LOADGEN_PATHS, comma-separated)",
    )
    _env_weights = _split_env_list("LOADGEN_WEIGHTS")
    parser.add_argument(
        "--weights",
        nargs="+",
        type=float,
        default=[float(w) for w in _env_weights] if _env_weights else None,
        help="per-path weights (env: LOADGEN_WEIGHTS, comma-separated)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=float(os.getenv("LOADGEN_TIMEOUT") or DEFAULT_TIMEOUT),
        help=f"per-request timeout in seconds (default: {DEFAULT_TIMEOUT}, env: LOADGEN_TIMEOUT)",
    )
    parser.add_argument(
        "--shutdown-timeout",
        type=float,
        default=float(os.getenv("LOADGEN_SHUTDOWN_TIMEOUT") or DEFAULT_SHUTDOWN_TIMEOUT),
        help=(
            "how long to wait for in-flight requests on shutdown, in seconds "
            f"(default: {DEFAULT_SHUTDOWN_TIMEOUT}, env: LOADGEN_SHUTDOWN_TIMEOUT)"
        ),
    )
    return parser


async def traffic_loop(
    base_url: str,
    paths: list[str],
    weights: list[float],
    rps: int,
    timeout: float = 10.0,
    shutdown_timeout: float = DEFAULT_SHUTDOWN_TIMEOUT,
):
    if not paths:
        raise ValueError("paths must not be empty")
    if rps <= 0:
        raise ValueError("rps must be positive")
    if len(weights) != len(paths):
        raise ValueError("weights count must match paths count")
    if sum(weights) <= 0:
        raise ValueError("weights must have positive sum")

    base = base_url.rstrip("/")
    urls = [f"{base}/{p.lstrip('/')}" for p in paths]
    interval = 1.0 / rps

    loop = asyncio.get_running_loop()
    stop = asyncio.Event()

    def _request_stop(*_args: object) -> None:
        loop.call_soon_threadsafe(stop.set)

    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:
            signal.signal(sig, _request_stop)

    pending: set[asyncio.Task] = set()
    sent = 0
    errors = 0
    cancelled = 0
    started_at = perf_counter()

    def _done(task: asyncio.Task) -> None:
        nonlocal errors
        pending.discard(task)
        if task.cancelled():
            return
        exc = task.exception()
        if exc is not None:
            errors += 1
            LOG.debug("request failed: %r", exc)

    limits = httpx.Limits(
        max_connections=rps * 2,
        max_keepalive_connections=rps,
    )

    async def _drain() -> None:
        """Wait for in-flight requests while the client is still open."""
        nonlocal cancelled
        remaining = list(pending)
        if not remaining:
            return
        LOG.info(
            "shutting down, waiting up to %.1fs for %d in-flight requests",
            shutdown_timeout, len(remaining),
        )
        _, still_pending = await asyncio.wait(
            remaining, timeout=shutdown_timeout,
        )
        if still_pending:
            LOG.info(
                "cancelling %d requests still in flight after %.1fs",
                len(still_pending), shutdown_timeout,
            )
            for task in still_pending:
                task.cancel()
            await asyncio.gather(*still_pending, return_exceptions=True)
            cancelled = len(still_pending)

    try:
        async with httpx.AsyncClient(limits=limits, timeout=timeout) as client:
            try:
                next_tick = perf_counter()
                while not stop.is_set():
                    url = random.choices(urls, weights, k=1)[0]

                    task = asyncio.create_task(client.get(url))
                    pending.add(task)
                    task.add_done_callback(_done)
                    sent += 1

                    next_tick += interval
                    delay = max(0.0, next_tick - perf_counter())
                    if delay > 0:
                        try:
                            await asyncio.wait_for(stop.wait(), timeout=delay)
                        except asyncio.TimeoutError:
                            pass

                    if sent % rps == 0:
                        LOG.info(
                            "sent=%d inflight=%d errors=%d elapsed=%.1fs",
                            sent, len(pending), errors,
                            perf_counter() - started_at,
                        )
            finally:
                await _drain()
    finally:
        LOG.info(
            "final: sent=%d errors=%d cancelled=%d inflight=%d elapsed=%.1fs",
            sent, errors, cancelled, len(pending),
            perf_counter() - started_at,
        )


def is_valid_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except ValueError:
        return False


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    parser = init_parser()
    args = parser.parse_args()

    if not args.url or not is_valid_url(args.url):
        print(
            "No url specified or URL invalid, please provide valid `--url` "
            "or define `LOADGEN_URL` environment variable"
        )
        return 1

    if args.rps <= 0:
        print(f"rps={args.rps} must be positive", file=sys.stderr)
        return 1

    paths = [p for p in args.paths if p]
    if not paths:
        print("paths must not be empty", file=sys.stderr)
        return 1

    weights = args.weights
    if weights is None:
        weights = [1.0] * len(paths)
    if len(weights) != len(paths):
        print(
            f"weights count ({len(weights)}) must match paths count ({len(paths)})",
            file=sys.stderr,
        )
        return 1
    if any(w < 0 for w in weights) or sum(weights) <= 0:
        print("weights must be non-negative with positive sum", file=sys.stderr)
        return 1

    if args.shutdown_timeout < 0:
        print("shutdown-timeout must be non-negative", file=sys.stderr)
        return 1

    LOG.info(
        "RPS=%d | URL=%s | paths=%s | weights=%s | timeout=%.1fs | shutdown=%.1fs",
        args.rps, args.url, paths, weights, args.timeout, args.shutdown_timeout,
    )

    asyncio.run(
        traffic_loop(
            args.url,
            paths,
            weights,
            args.rps,
            timeout=args.timeout,
            shutdown_timeout=args.shutdown_timeout,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
