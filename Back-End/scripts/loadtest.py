"""Load test: many customers chatting with a bot through the public website-widget API at the same time.

    python scripts/loadtest.py --base http://127.0.0.1:8000 --bot <BOT_ID> --users 50 --messages 8

Each virtual customer opens the chat, then answers like a real person: taps a suggested button or types text.
Run it against a server whose THROTTLE_PUBLIC_CHAT is raised (one IP sends everything), and with the bot's
website widget enabled and the bot published.
"""
from __future__ import annotations

import argparse
import random
import statistics
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

TEXTS = ["Привет!", "Сколько стоит?", "Где вы находитесь?", "Хочу записаться", "Есть доставка?", "Hello", "Prices?"]


def customer(base: str, bot: str, messages: int, seed: int) -> list[tuple[float, int]]:
    rng = random.Random(seed)
    results = []
    url = f"{base}/api/v1/public/bots/{bot}/chat/"
    with httpx.Client(timeout=30) as client:
        session_id, buttons = "", []
        for step in range(messages + 1):
            if step == 0:
                body = {"start": True}
            elif buttons and rng.random() < 0.7:
                body = {"session_id": session_id, "button": rng.choice(buttons)}
            else:
                body = {"session_id": session_id, "text": rng.choice(TEXTS)}
            started = time.perf_counter()
            try:
                response = client.post(url, json=body)
                code = response.status_code
            except httpx.HTTPError:
                code = 0
                response = None
            results.append((time.perf_counter() - started, code))
            if response is not None and code == 200:
                data = response.json()
                session_id = data.get("session_id", session_id)
                buttons = [b["id"] for m in data.get("messages", []) for b in (m.get("buttons") or [])]
            time.sleep(rng.uniform(0.05, 0.3))  # people need a moment to read
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--bot", required=True)
    parser.add_argument("--users", type=int, default=50)
    parser.add_argument("--messages", type=int, default=8)
    args = parser.parse_args()

    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.users) as pool:
        runs = list(pool.map(lambda i: customer(args.base, args.bot, args.messages, i), range(args.users)))
    elapsed = time.perf_counter() - started
    samples = [r for run in runs for r in run]
    latencies = sorted(t * 1000 for t, code in samples if code == 200)
    errors = [code for _, code in samples if code != 200]
    pct = lambda p: latencies[min(len(latencies) - 1, int(len(latencies) * p))] if latencies else 0  # noqa: E731
    print(f"customers: {args.users} concurrent · requests: {len(samples)} · duration: {elapsed:.1f}s")
    print(f"throughput: {len(samples) / elapsed:.1f} req/s · success: {len(latencies)} · errors: {len(errors)} {sorted(set(errors))}")
    if latencies:
        print(f"latency ms: median {statistics.median(latencies):.0f} · p95 {pct(0.95):.0f} · p99 {pct(0.99):.0f} · max {latencies[-1]:.0f}")


if __name__ == "__main__":
    main()
