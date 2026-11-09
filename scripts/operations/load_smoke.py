"""Bounded HTTP load for an explicitly isolated loopback GovFlow."""

import argparse
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from math import ceil
from time import perf_counter
from urllib.parse import urlsplit

import httpx


def percentile(values, fraction):
    return round(values[max(0, ceil(len(values) * fraction) - 1)] * 1000, 2)


def measure(base, routes, users, requests):
    limits = httpx.Limits(max_connections=users, max_keepalive_connections=users)
    with httpx.Client(base_url=base, trust_env=False, limits=limits, timeout=25) as client:
        def request(route):
            started = perf_counter()
            try:
                status = str(client.get(route).status_code)
            except httpx.HTTPError as error:
                status = type(error).__name__
            return status, perf_counter() - started

        started = perf_counter()
        with ThreadPoolExecutor(max_workers=users) as pool:
            results = list(pool.map(request, (routes[index % len(routes)]
                                             for index in range(requests))))
        duration = perf_counter() - started
    statuses = Counter(status for status, _ in results)
    samples = sorted(elapsed for _, elapsed in results)
    return {
        "users": users, "requests": requests,
        "p50_ms": percentile(samples, 0.50), "p95_ms": percentile(samples, 0.95),
        "p99_ms": percentile(samples, 0.99), "rps": round(requests / duration, 2),
        "errors": requests - statuses["200"], "statuses": dict(statuses),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("routes", nargs="+")
    parser.add_argument("--requests", type=int, default=100, choices=range(1, 501))
    args = parser.parse_args()
    endpoint = urlsplit(args.base)
    if (
        endpoint.scheme != "http" or endpoint.hostname not in {"127.0.0.1", "::1"}
        or endpoint.username or endpoint.password or endpoint.path not in {"", "/"}
        or endpoint.query or endpoint.fragment
        or any(not route.startswith("/") or route.startswith("//") for route in args.routes)
    ):
        parser.error("Use um servidor HTTP sintético em loopback e rotas relativas.")
    failed = False
    for users in (10, 25, 50, 100):
        result = measure(args.base, args.routes, users, args.requests)
        print(json.dumps(result), flush=True)
        failed = failed or bool(result["errors"])
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
