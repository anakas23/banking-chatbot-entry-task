"""End-to-end provjera Zadatka 2 ("Najbrži prst") kroz pokrenuti API.

Poruke idu kroz isti API kao chat sučelje (vidljive su na ekranu History), a nakon
svakog koraka rezultat akcije uspoređuje se sa stvarnim stanjem u Redisu.

Scenariji (CANDIDATE_GUIDE.md -> Zadatak 2 -> "Što je potrebno provjeriti"):
  1  anonimni korisnik pokušava sudjelovati
  2  prvi poznati korisnik osvaja prvu nagradu
  3  isti korisnik ponovno, u istom razgovoru
  4  isti korisnik iz novog razgovora
  5  različiti korisnici redom osvajaju preostale nagrade
  6  sedmi korisnik nakon iscrpljenja fonda
  7  ActionResult odgovara stvarnom stanju u Redisu
  8  pitanje o pravilima ne prijavljuje korisnika; postojeće rute i dalje rade
  9  različite formulacije prijave (šalju ih novi korisnici NAKON iscrpljenja fonda)

Skripta koristi igru iz routes.yaml, pa je na početku mora resetirati:

    docker compose exec -T api uv run python bot/tests/task2_check.py --reset-game > bot/tests/task2_rezultati.md

Nakon testa: docker compose down && git restore data/app.db
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

import redis  # noqa: E402

from core.config_loader import load_bot_config  # noqa: E402

API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
ENTRY = "I want to enter the giveaway"
EXPECTED_PRIZES = ["car", "laptop", "mobile_phone", "keychain", "keychain", "keychain"]

results: list[dict] = []


def post(path: str, body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"{API_URL}{path}", data=data, method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(resp.read())


def wait_for_api(max_wait_seconds: int = 300) -> None:
    start = time.time()
    while True:
        try:
            with urllib.request.urlopen(f"{API_URL}/health", timeout=5) as resp:
                if resp.status == 200:
                    return
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            pass
        waited = int(time.time() - start)
        if waited >= max_wait_seconds:
            sys.exit(f"API na {API_URL} nije odgovorio ni nakon {max_wait_seconds} s. "
                     "Provjeri: docker compose logs --tail 50 api")
        print(f"Čekam da se API pokrene... ({waited} s)", file=sys.stderr)
        time.sleep(5)


def new_conversation(user_id: str | None) -> str:
    body = {"user_id": user_id, "username": user_id} if user_id else None
    return post("/api/conversations", body)["conversation_id"]


def say(conversation_id: str, message: str) -> dict:
    resp = post(f"/api/conversations/{conversation_id}/messages", {"message": message})
    msg = resp["assistant_message"]
    action = msg.get("action_result") or {}
    return {
        "route": msg["detected_route_id"],
        "reply": re.sub(r"\s+", " ", msg["content"]).strip(),
        "ok": action.get("ok"),
        "vars": action.get("variables") or {},
        "has_action": bool(action),
    }


def record(scenario: str, step: str, passed: bool, detail: str) -> None:
    results.append({"scenario": scenario, "step": step, "ok": passed, "detail": detail})
    print(f"{'ok  ' if passed else 'FAIL'} [{scenario}] {step} — {detail}", file=sys.stderr)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset-game", action="store_true",
                        help="obriši stanje igre iz routes.yaml prije testa (obavezno)")
    args = parser.parse_args()

    config = load_bot_config(str(PROJECT_ROOT / "bot"))
    game_id = str(config.get_route("giveaway_entry").on_enter.config["game_id"])
    base = f"giveaway:{{{game_id}}}"
    k = {n: f"{base}:{n}" for n in ("prizes", "entries", "winners", "events")}
    r = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"), decode_responses=True)

    if r.exists(*k.values()) and not args.reset_game:
        sys.exit(f"Igra '{game_id}' već ima stanje u Redisu. Pokreni s --reset-game.")
    if args.reset_game:
        r.delete(*k.values())

    wait_for_api()
    run = uuid.uuid4().hex[:6]
    user = lambda name: f"qa-{run}-{name}"  # noqa: E731

    # 1 anonimni korisnik
    res = say(new_conversation(None), ENTRY)
    v = res["vars"]
    record("1", "anonimni korisnik", res["route"] == "giveaway_entry" and v.get("outcome") == "rejected_anonymous"
           and v.get("prize_awarded") is False and "known" in res["reply"].lower(),
           f"ruta={res['route']}, outcome={v.get('outcome')}, odgovor: {res['reply'][:120]}")
    record("1", "anonimni pokušaj nije zapisan u Redis", r.exists(k["prizes"]) == 0, "nema ključeva igre")

    # 2 prvi poznati korisnik
    conv_a = new_conversation(user("a"))
    res = say(conv_a, ENTRY)
    v = res["vars"]
    record("2", "prvi korisnik osvaja 1. nagradu", v.get("outcome") == "won" and v.get("position") == 1
           and v.get("prize_id") == "car" and "passenger car" in res["reply"],
           f"outcome={v.get('outcome')}, position={v.get('position')}, prize={v.get('prize_id')}")

    # 3 isti korisnik, isti razgovor
    res = say(conv_a, ENTRY)
    v = res["vars"]
    record("3", "isti korisnik, isti razgovor", v.get("outcome") == "duplicate" and v.get("prize_awarded") is False
           and v.get("original_prize_id") == "car", f"outcome={v.get('outcome')}, original={v.get('original_prize_id')}")

    # 4 isti korisnik, novi razgovor
    res = say(new_conversation(user("a")), ENTRY)
    v = res["vars"]
    record("4", "isti korisnik, novi razgovor", v.get("outcome") == "duplicate" and v.get("original_position") == 1,
           f"outcome={v.get('outcome')}, original_position={v.get('original_position')}")

    # 5 nagrade 2-6
    for i, name in enumerate(["b", "c", "d", "e", "f"], start=2):
        res = say(new_conversation(user(name)), ENTRY)
        v = res["vars"]
        record("5", f"korisnik {name} osvaja {i}. nagradu", v.get("outcome") == "won" and v.get("position") == i
               and v.get("prize_id") == EXPECTED_PRIZES[i - 1],
               f"position={v.get('position')}, prize={v.get('prize_id')}, preostalo={v.get('prizes_remaining')}")

    # 6 sedmi korisnik
    res = say(new_conversation(user("g")), ENTRY)
    v = res["vars"]
    record("6", "sedmi korisnik — fond iscrpljen", v.get("outcome") == "exhausted" and v.get("prize_awarded") is False
           and v.get("prizes_remaining") == 0 and "exhausted" in res["reply"],
           f"outcome={v.get('outcome')}, odgovor: {res['reply'][:120]}")

    # 7 ActionResult == Redis
    winners = [json.loads(x) for x in r.lrange(k["winners"], 0, -1)]
    record("7", "Redis: točno 6 dobitnika, točan redoslijed nagrada",
           [w["prize_id"] for w in winners] == EXPECTED_PRIZES,
           f"{[w['prize_id'] for w in winners]}")
    record("7", "Redis: dobitnici su korisnici a-f tim redom",
           [w["participant"] for w in winners] == [f"user:{user(n)}" for n in "abcdef"],
           f"{[w['participant'].split('-')[-1] for w in winners]}")
    events = [e["outcome"] for _, e in r.xrange(k["events"])]
    record("7", "Redis: log pokušaja (6 won, 2 duplicate, 1 exhausted)",
           events.count("won") == 6 and events.count("duplicate") == 2 and events.count("exhausted") == 1, f"{events}")

    # 8 pravila ne prijavljuju korisnika + postojeće rute
    conv_h = new_conversation(user("h"))
    res = say(conv_h, "What prizes can I win in the fastest finger game?")
    record("8", "pitanje o pravilima → giveaway_rules, bez prijave",
           res["route"] == "giveaway_rules" and not res["has_action"] and r.hget(k["entries"], f"user:{user('h')}") is None,
           f"ruta={res['route']}")
    for message, expected in [
        ("I lost my debit card.", "card_blocking"),
        ("What is the interest rate for a personal loan?", "loan_info"),
        ("How much does an international transfer cost?", "payments_transfers"),
        ("What's today's GBP rate?", "exchange_rates"),
        ("What is my current account balance?", "account_balance"),
        ("Hello!", "small_talk"),
        ("I want to talk to a human", "agent_handoff"),
        ("What's the best recipe for pancakes?", "fallback"),
    ]:
        res = say(new_conversation(user("x")), message)
        record("8", f"postojeća ruta: {message}", res["route"] == expected, f"očekivano {expected}, dobiveno {res['route']}")

    # 9 različite formulacije prijave (fond je iscrpljen, pa novi korisnici ništa ne mijenjaju)
    for i, message in enumerate([
        "Please enter me into the prize game",
        "I'd like to take part in the Najbrži prst giveaway",
        "Can I join the fastest finger competition?",
        "Sign me up for the giveaway please",
    ]):
        res = say(new_conversation(user(f"p{i}")), message)
        v = res["vars"]
        record("9", f"formulacija: {message}", res["route"] == "giveaway_entry" and v.get("outcome") == "exhausted",
               f"ruta={res['route']}, outcome={v.get('outcome')}")
    record("9", "Redis: i dalje točno 6 dobitnika", r.llen(k["winners"]) == 6, f"{r.llen(k['winners'])}")

    passed = sum(x["ok"] for x in results)
    print("# Rezultati provjere Zadatka 2\n")
    print(f"Igra `{game_id}`, testni korisnici `qa-{run}-*` · ukupno {passed}/{len(results)} prolazi\n")
    print("| | Scenarij | Korak | Detalji |")
    print("|---|---|---|---|")
    for x in results:
        print(f"| {'✅' if x['ok'] else '❌'} | {x['scenario']} | {x['step']} | {x['detail']} |")
    print("\nRezultati jedinica: `bot/tests/test_giveaway.py` (konkurentnost, nedostupan Redis).")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
