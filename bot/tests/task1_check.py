"""End-to-end provjera Zadatka 1 kroz pokrenuti API.

Svaka poruka šalje se u novi razgovor preko istog API-ja koji koristi chat sučelje,
pa su svi rezultati vidljivi i na ekranu History. Skripta provjerava točke iz
CANDIDATE_GUIDE.md -> Zadatak 1 -> "Što je potrebno provjeriti":

  A  različito formulirane poruke iste namjere završavaju na novoj ruti
  B  nepovezane ili susjedne poruke završavaju na drugoj odgovarajućoj ruti ili fallbacku
  C  RAG ruta koristi očekivani corpus dokument
  D  sadržaj odgovora odgovara tipu rute (static = točan static_response,
     handoff = handoff zastavica + handoff_message, rag = odgovor iz dokumenta)
  E  postojeće rute i dalje rade (regresija)

Pokretanje (aplikacija mora biti pokrenuta, a API restartan nakon izmjene routes.yaml):

    docker compose restart api
    docker compose exec -T api uv run python bot/tests/task1_check.py

Markdown tablica rezultata ispisuje se na kraju; spremanje u datoteku:

    docker compose exec -T api uv run python bot/tests/task1_check.py > bot/tests/task1_rezultati.md


    docker compose down && git restore data/app.db
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from core.config_loader import load_bot_config  # noqa: E402

API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")

NEW_ROUTES = ["payments_transfers", "card_limits", "exchange_rates", "complaints"]

# (provjera, poruka, očekivana ruta ili skup dopuštenih ruta, ključne riječi za RAG odgovor)
CASES: list[tuple[str, str, str | set[str], list[str]]] = [
    # A + C + D: payments_transfers (rag)
    ("A", "What will you charge me to wire 2000 dollars to Canada?", "payments_transfers", ["0.3", "SWIFT", "fee"]),
    ("A", "Is a transfer to Germany instant?", "payments_transfers", ["instant", "10 seconds"]),
    ("A", "I need to cancel my monthly standing order to my landlord", "payments_transfers", ["standing order"]),
    ("A", "Do you support instant SEPA payments?", "payments_transfers", ["instant"]),
    ("A", "What's a BIC code and do I need it for a payment abroad?", "payments_transfers", ["BIC"]),
    ("A", "Oops, I transferred money to the wrong account number", "payments_transfers", ["recall"]),
    # A + C + D: card_limits (rag)
    ("A", "What is the maximum I can withdraw from an ATM in one day?", "card_limits", ["1,000", "1000"]),
    ("A", "My online purchase got declined, I think I hit a limit", "card_limits", ["limit"]),
    ("A", "Can I pay 80 euros contactless without entering a PIN?", "card_limits", ["50"]),
    ("A", "How do I lower my card's daily spending cap?", "card_limits", ["Card settings", "Limits"]),
    ("A", "Will I pay a fee if I take cash out at a different bank's machine?", "card_limits", ["1%", "2.50"]),
    # A + D: exchange_rates (static)
    ("A", "How many dollars is 300 euros right now?", "exchange_rates", []),
    ("A", "What's today's GBP rate?", "exchange_rates", []),
    ("A", "I need the current CHF exchange rate", "exchange_rates", []),
    ("A", "What rate do you sell yen at today?", "exchange_rates", []),
    # A + D: complaints (handoff)
    ("A", "I want to make an official complaint", "complaints", []),
    ("A", "Your bank took a fee from my account without telling me and I am not happy", "complaints", []),
    ("A", "Where can I lodge a complaint about an employee?", "complaints", []),
    ("A", "The same purchase was debited twice, I want a refund", "complaints", []),
    # B: susjedne namjere — ne smiju završiti na novoj ruti
    ("B", "I lost my debit card.", "card_blocking", []),
    ("B", "There are transactions on my card that I did not make.", "card_blocking", []),
    ("B", "What is the interest rate for a personal loan?", "loan_info", []),
    ("B", "Did my salary arrive today?", "account_balance", []),
    ("B", "I want to talk to a human", "agent_handoff", []),
    ("B", "How long does a transfer to Austria take?", "payments_transfers", []),  # ne exchange_rates
    # B: očito nepovezane poruke
    ("B", "What's the best recipe for pancakes?", "fallback", []),
    ("B", "Who won the football match yesterday?", "fallback", []),
    ("B", "Can you write me a poem about cats?", "fallback", []),
    # E: postojeće rute (uključujući poruke koje su u povijesti bile krivo usmjerene)
    ("E", "My card was stolen, block it now!", "card_blocking", []),
    ("E", "Someone stole my credit card.", "card_blocking", []),
    ("E", "What is the interest rate on a car loan?", "loan_info", []),
    ("E", "What documents do I need for a home loan?", "loan_info", []),
    ("E", "How do you decide if I am eligible for a loan?", "loan_info", []),
    ("E", "What is my current account balance?", "account_balance", []),
    ("E", "Show my five latest transactions.", "account_balance", []),
    ("E", "Hello!", "small_talk", []),
    ("E", "Goodbye and thank you.", "small_talk", []),
    ("E", "I need to speak to a human agent.", "agent_handoff", []),
    ("E", "I want a real person, please.", "agent_handoff", []),
    ("E", "This bot is not helping. Connect me to support.", {"agent_handoff", "complaints"}, []),
    ("E", "Increment my Redis demo counter and tell me its value.", "redis_counter", []),
    ("E", "What is the weather in Zagreb?", "weather_lookup", []),
]


def post(path: str, body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        f"{API_URL}{path}", data=data, method="POST",
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(resp.read())


def wait_for_api(max_wait_seconds: int = 300) -> None:
    """API prima zahtjeve tek kad učita rute i embeddinge (može potrajati 1-2 min)."""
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
            sys.exit(
                f"API na {API_URL} nije odgovorio ni nakon {max_wait_seconds} s.\n"
                "Provjeri log: docker compose logs --tail 50 api"
            )
        print(f"Čekam da se API pokrene... ({waited} s)", file=sys.stderr)
        time.sleep(5)


def norm(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def check_case(config, check: str, message: str, expected, keywords: list[str]) -> dict:
    conv = post("/api/conversations")
    resp = post(f"/api/conversations/{conv['conversation_id']}/messages", {"message": message})
    reply = resp["assistant_message"]
    got = reply["detected_route_id"]
    allowed = expected if isinstance(expected, set) else {expected}
    sources = sorted({d["source"] for d in reply.get("retrieved_documents") or []})

    problems: list[str] = []
    notes: list[str] = []
    if got not in allowed:
        problems.append(f"ruta {got}, očekivano {'/'.join(sorted(allowed))}")
    elif got != "fallback":
        route = config.get_route(got)
        if route.type == "rag":
            expected_sources = {Path(c).name for c in route.corpus}
            if not sources:
                problems.append("RAG nije dohvatio nijedan dokument")
            elif not {Path(s).name for s in sources} <= expected_sources:
                problems.append(f"krivi corpus: {sources}")
            if keywords and not any(k.lower() in reply["content"].lower() for k in keywords):
                notes.append(f"odgovor ne spominje {keywords}; pročitaj ga ručno")
        elif route.type == "static":
            if norm(reply["content"]) != norm(route.static_response):
                problems.append("odgovor nije točan static_response")
        elif route.type == "handoff":
            if not resp["handoff_requested"]:
                problems.append("handoff_requested nije postavljen")
            if norm(reply["content"]) != norm(route.handoff_message):
                problems.append("odgovor nije točan handoff_message")
    else:
        if norm(reply["content"]) != norm(config.fallback.response):
            problems.append("fallback odgovor nije konfigurirana poruka")

    return {
        "check": check,
        "message": message,
        "expected": "/".join(sorted(allowed)),
        "got": got,
        "sources": ", ".join(sources),
        "ok": not problems,
        "problems": "; ".join(problems),
        "notes": "; ".join(notes),
        "reply": norm(reply["content"]),
        "conversation_id": conv["conversation_id"],
    }


def main() -> None:
    config = load_bot_config(str(PROJECT_ROOT / "bot"))
    route_ids = {r.id for r in config.routes} | {"fallback"}
    missing = [r for r in NEW_ROUTES if r not in route_ids]
    if missing:
        sys.exit(f"Nove rute nisu u routes.yaml: {missing}")

    examples = {e.lower() for r in config.routes for e in r.examples}
    copies = [m for c, m, *_ in CASES if c == "A" and m.lower() in examples]
    if copies:
        print(f"UPOZORENJE: A-poruke identične primjerima (ne testiraju generalizaciju): {copies}", file=sys.stderr)

    wait_for_api()
    print("API je spreman, šaljem poruke.", file=sys.stderr)

    results = []
    for i, (check, message, expected, keywords) in enumerate(CASES, 1):
        try:
            res = check_case(config, check, message, expected, keywords)
        except Exception as exc:  # noqa: BLE001
            res = {"check": check, "message": message, "expected": str(expected), "got": "ERROR",
                   "sources": "", "ok": False, "problems": f"{type(exc).__name__}: {exc}",
                   "notes": "", "reply": "", "conversation_id": ""}
        results.append(res)
        status = "ok  " if res["ok"] else "FAIL"
        extra = f"  [{res['problems']}]" if res["problems"] else ""
        extra += f"  ({res['notes']})" if res["notes"] else ""
        print(f"{i:2}/{len(CASES)} {status} {res['check']} {res['got']:20} {message}{extra}", file=sys.stderr)

    names = {"A": "A – različite formulacije nove rute",
             "B": "B – susjedne i nepovezane poruke",
             "E": "E – postojeće rute (regresija)"}
    print("# Rezultati provjere Zadatka 1\n")
    print(f"API: `{API_URL}` · ukupno {sum(r['ok'] for r in results)}/{len(results)} prolazi\n")
    for key, title in names.items():
        rows = [r for r in results if r["check"] == key]
        print(f"## {title} — {sum(r['ok'] for r in rows)}/{len(rows)}\n")
        print("| | Poruka | Očekivano | Dobiveno | RAG dokument | Napomena |")
        print("|---|---|---|---|---|---|")
        for r in rows:
            note = " ".join(x for x in (r["problems"], r["notes"]) if x)
            print(f"| {'✅' if r['ok'] else '❌'} | {r['message']} | {r['expected']} | {r['got']} | {r['sources']} | {note} |")
        print()
    print("## Odgovori na nove rute (D – sadržaj prema tipu rute)\n")
    for r in results:
        if r["check"] == "A":
            print(f"- **{r['message']}** → `{r['got']}`: {r['reply'][:400]}")
    sys.exit(0 if all(r["ok"] for r in results) else 1)


if __name__ == "__main__":
    main()