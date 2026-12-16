"""Scenario tests for the "Najbrži prst" giveaway action.

Runs the action exactly as the chat engine does (separate Python process via
core.actions.RouteActionRunner, JSON over stdin/stdout) against a real Redis.
Each run uses a fresh, random game_id, so it never touches real giveaway data.

    docker compose exec -T api uv run python bot/tests/test_giveaway.py
"""

import json
import os
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

import redis  # noqa: E402

from core.actions import RouteActionError, RouteActionRunner  # noqa: E402
from core.config_loader import load_bot_config  # noqa: E402
from core.models import ActionUserContext, ChatRuntimeContext  # noqa: E402

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
os.environ["REDIS_URL"] = REDIS_URL

config = load_bot_config(str(PROJECT_ROOT / "bot"))
base_route = config.get_route("giveaway_entry")
runner = RouteActionRunner(bot_dir=config.bot_dir)
passed = 0


def route_for_game(game_id: str):
    route = base_route.model_copy(deep=True)
    route.on_enter.config["game_id"] = game_id
    return route


def enter(route, user_id: str | None, conversation_id: str | None = None):
    ctx = ChatRuntimeContext(
        conversation_id=conversation_id or str(uuid.uuid4()),
        user=ActionUserContext(user_id=user_id, username=user_id, is_anonymous=user_id is None),
    )
    return runner.run_on_enter(route=route, user_message="I want to enter the giveaway", runtime_context=ctx)


def check(name: str, condition: bool, detail=None) -> None:
    global passed
    if not condition:
        print(f"FAIL  {name}\n      {detail}")
        sys.exit(1)
    passed += 1
    print(f"ok    {name}")


def keys(game_id: str) -> dict[str, str]:
    base = f"giveaway:{{{game_id}}}"
    return {n: f"{base}:{n}" for n in ("prizes", "entries", "winners", "events")}


def cleanup(r: redis.Redis, game_id: str) -> None:
    r.delete(*keys(game_id).values())


def sequential_scenarios(r: redis.Redis) -> None:
    game = f"test_{uuid.uuid4().hex[:8]}"
    route = route_for_game(game)
    expected = ["car", "laptop", "mobile_phone", "keychain", "keychain", "keychain"]

    res = enter(route, None)
    v = res.variables
    check("anonymous user is rejected", v["outcome"] == "rejected_anonymous" and not v["prize_awarded"], v)
    check("anonymous rejection explains why", "known" in res.assistant_message_override.lower())
    check("anonymous attempt does not touch Redis", r.exists(keys(game)["prizes"]) == 0)

    conv = str(uuid.uuid4())
    res = enter(route, "u1", conv)
    v = res.variables
    check("first known user wins the car", v["outcome"] == "won" and v["position"] == 1 and v["prize_id"] == "car", v)
    check("win message names the prize", "passenger car" in res.assistant_message_override)

    res = enter(route, "u1", conv)
    v = res.variables
    check("same user, same conversation -> duplicate", v["outcome"] == "duplicate" and not v["prize_awarded"], v)
    check("duplicate reports the original prize", v["original_prize_id"] == "car" and v["original_position"] == 1, v)

    res = enter(route, "u1")
    check("same user, new conversation -> duplicate", res.variables["outcome"] == "duplicate", res.variables)

    for i in range(2, 7):
        res = enter(route, f"u{i}")
        v = res.variables
        check(f"user u{i} wins prize #{i} ({expected[i - 1]})",
              v["outcome"] == "won" and v["position"] == i and v["prize_id"] == expected[i - 1], v)

    res = enter(route, "u7")
    v = res.variables
    check("7th user -> prize fund exhausted", v["outcome"] == "exhausted" and v["prizes_remaining"] == 0, v)
    check("exhausted message is clear", "exhausted" in res.assistant_message_override)

    res = enter(route, "u3")
    check("earlier winner still gets duplicate after exhaustion",
          res.variables["outcome"] == "duplicate" and res.variables["original_prize_id"] == "mobile_phone")

    winners = [json.loads(x) for x in r.lrange(keys(game)["winners"], 0, -1)]
    check("Redis winners list matches award order",
          [w["prize_id"] for w in winners] == expected and [w["participant"] for w in winners] == [f"user:u{i}" for i in range(1, 7)])
    outcomes = [e["outcome"] for _, e in r.xrange(keys(game)["events"])]
    check("event stream logs every attempt that reached Redis",
          outcomes.count("won") == 6 and outcomes.count("duplicate") == 3 and outcomes.count("exhausted") == 1, outcomes)

    cleanup(r, game)


def concurrency_scenario(r: redis.Redis) -> None:
    """Many near-simultaneous entries must never break the game rules.

    Every action runs as a separate Python process. On a loaded machine (e.g. Docker
    Desktop with Ollama running) starting many processes at once can exceed the route's
    5 s timeout. That is a speed problem, not a correctness problem, so this test gives
    the action more time, and treats a timed-out action as a valid outcome. The rules
    are then checked on the real state in Redis.
    """
    game = f"test_{uuid.uuid4().hex[:8]}"
    route = route_for_game(game)
    route.on_enter.timeout_seconds = 60
    # 30 different users plus 10 repeated attempts from the same user, all at once
    users = [f"c{i}" for i in range(30)] + ["c0"] * 10

    def attempt(u: str):
        try:
            return u, enter(route, u)
        except RouteActionError:
            return u, None  # action timed out; the user would see the safe static_response

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(attempt, users))

    timed_out = sum(1 for _, res in results if res is None)
    won = [(u, res.variables) for u, res in results if res is not None and res.variables["outcome"] == "won"]
    winners = [json.loads(x) for x in r.lrange(keys(game)["winners"], 0, -1)]
    entries = r.hgetall(keys(game)["entries"])

    print(f"      ({len(results)} attempts, {timed_out} timed out)")
    expected_order = ["car", "laptop", "mobile_phone", "keychain", "keychain", "keychain"]
    if timed_out == 0:
        check("concurrent: Redis holds exactly 6 winners", len(winners) == 6, len(winners))
    else:
        # a killed process may never reach Redis, so fewer prizes may be awarded - never more
        check("concurrent: Redis holds at most 6 winners", len(winners) <= 6, len(winners))
    check("concurrent: positions 1..n each awarded exactly once (no gaps, no duplicates)",
          sorted(w["position"] for w in winners) == list(range(1, len(winners) + 1)), winners)
    check("concurrent: prizes awarded in the correct order",
          [w["prize_id"] for w in sorted(winners, key=lambda w: w["position"])] == expected_order[:len(winners)])
    check("concurrent: no user won twice (Redis)", len({w["participant"] for w in winners}) == len(winners))
    check("concurrent: entries hash matches winners list", len(entries) == len(winners))
    check("concurrent: user c0 (11 attempts) recorded at most once",
          sum(1 for w in winners if w["participant"] == "user:c0") <= 1)
    check("concurrent: no action reported a prize that is not in Redis",
          all(f"user:{u}" in entries and json.loads(entries[f"user:{u}"])["position"] == v["position"]
              for u, v in won), won)
    check("concurrent: no action reported a second prize for the same user",
          len({u for u, _ in won}) == len(won))
    cleanup(r, game)


def redis_down_scenario() -> None:
    os.environ["REDIS_URL"] = "redis://127.0.0.1:1/0"  # nothing listens here
    try:
        res = enter(route_for_game("test_down"), "u1")
    finally:
        os.environ["REDIS_URL"] = REDIS_URL
    v = res.variables
    check("Redis unavailable -> ok=False, technical_error", res.ok is False and v["outcome"] == "technical_error", v)
    check("Redis unavailable -> no prize promised",
          v["prize_awarded"] is False and "no prize has been assigned" in res.assistant_message_override)


def static_fallback_message() -> None:
    text = base_route.static_response.lower()
    check("route static_response (used if the action crashes or times out) promises nothing",
          "no prize has been assigned" in text and "congratulations" not in text)


if __name__ == "__main__":
    r = redis.Redis.from_url(REDIS_URL, decode_responses=True)
    r.ping()
    sequential_scenarios(r)
    concurrency_scenario(r)
    redis_down_scenario()
    static_fallback_message()
    print(f"\nAll {passed} checks passed.")
