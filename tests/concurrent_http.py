"""Bounded concurrency test of the original sample library on localhost."""

import collections
import concurrent.futures as cf
import statistics
import time

import httpx


def run():
    with httpx.Client(base_url="http://127.0.0.1:8000", timeout=120) as c:

        def probe(i):
            start = time.monotonic()
            if i < 4:
                r = c.post("/sync-drive")
            elif i % 3 == 0:
                r = c.get("/library")
                assert (
                    r.status_code == 200
                    and r.json()["chunks"] == 83
                    and len(r.json()["files"]) == 13
                )
            elif i % 3 == 1:
                r = c.post(
                    "/ask",
                    json={
                        "query": "What is our refund policy?",
                        "doc_id": "does-not-exist",
                    },
                )
                assert r.status_code == 200 and r.json()["evidence"] == []
            else:
                r = c.post("/ask", json={"query": " " * 10})
                assert r.status_code == 422
            return (r.status_code, time.monotonic() - start)

        with cf.ThreadPoolExecutor(16) as e:
            results = list(e.map(probe, range(304)))
        print(
            collections.Counter(r for r, t in results),
            "p95(ms)",
            int(statistics.quantiles([t for r, t in results[4:]], n=20)[18] * 1000),
        )
        assert sorted(r for r, t in results[:4]) == [200, 409, 409, 409]


if __name__ == "__main__":
    run()
