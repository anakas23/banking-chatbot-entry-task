"""Administracija nagradne igre "Najbrži prst".

Pokretanje unutar API kontejnera (REDIS_URL je tamo već postavljen):

    docker compose exec -T api uv run python bot/tools/giveaway_admin.py status
    docker compose exec -T api uv run python bot/tools/giveaway_admin.py winners
    docker compose exec -T api uv run python bot/tools/giveaway_admin.py winners --format csv > dobitnici.csv
    docker compose exec -T api uv run python bot/tools/giveaway_admin.py events
    docker compose exec -T api uv run python bot/tools/giveaway_admin.py reset --yes

game_id se čita iz bot/routes.yaml (ruta giveaway_entry), a može se zadati i s --game-id.
Nova igra pokreće se promjenom game_id u routes.yaml (stara ostaje u Redisu za reviziju);
reset briše ključeve zadane igre i namijenjen je testiranju.
"""

import argparse
import csv
import json
import os
import sys
from pathlib import Path

import redis

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))


def configured_game_id() -> str:
    from core.config_loader import load_bot_config

    route = load_bot_config(str(PROJECT_ROOT / "bot")).get_route("giveaway_entry")
    return str(route.on_enter.config["game_id"])


def keys(game_id: str) -> dict[str, str]:
    base = f"giveaway:{{{game_id}}}"
    return {name: f"{base}:{name}" for name in ("prizes", "entries", "winners", "events")}


def client() -> redis.Redis:
    return redis.Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"), decode_responses=True)


def cmd_status(r: redis.Redis, k: dict[str, str], game_id: str) -> None:
    prizes_raw = r.get(k["prizes"])
    prizes = json.loads(prizes_raw) if prizes_raw else []
    awarded = r.llen(k["winners"])
    print(json.dumps({
        "game_id": game_id,
        "started": prizes_raw is not None,
        "prizes_total": len(prizes),
        "prizes_awarded": awarded,
        "prizes_remaining": max(len(prizes) - awarded, 0),
        "attempts_logged": r.xlen(k["events"]),
    }, indent=2))


def cmd_winners(r: redis.Redis, k: dict[str, str], fmt: str) -> None:
    winners = [json.loads(item) for item in r.lrange(k["winners"], 0, -1)]
    if fmt == "json":
        print(json.dumps(winners, indent=2, ensure_ascii=False))
        return
    fields = ["position", "participant", "prize_id", "prize_name", "awarded_at", "conversation_id"]
    writer = csv.DictWriter(sys.stdout, fieldnames=fields)
    writer.writeheader()
    for w in winners:
        writer.writerow({f: w.get(f) for f in fields})


def cmd_events(r: redis.Redis, k: dict[str, str]) -> None:
    for event_id, fields in r.xrange(k["events"]):
        print(json.dumps({"event_id": event_id, **fields}, ensure_ascii=False))


def cmd_reset(r: redis.Redis, k: dict[str, str], game_id: str, yes: bool) -> None:
    if not yes:
        sys.exit(f"Igra '{game_id}' nije obrisana: za potvrdu dodaj --yes.")
    deleted = r.delete(*k.values())
    print(f"Obrisano {deleted} ključeva igre '{game_id}'.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--game-id", default=None, help="zadano: game_id iz routes.yaml")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    w = sub.add_parser("winners")
    w.add_argument("--format", choices=["json", "csv"], default="json")
    sub.add_parser("events")
    rs = sub.add_parser("reset")
    rs.add_argument("--yes", action="store_true")
    args = parser.parse_args()

    game_id = args.game_id or configured_game_id()
    r = client()
    k = keys(game_id)

    if args.command == "status":
        cmd_status(r, k, game_id)
    elif args.command == "winners":
        cmd_winners(r, k, args.format)
    elif args.command == "events":
        cmd_events(r, k)
    elif args.command == "reset":
        cmd_reset(r, k, game_id, args.yes)


if __name__ == "__main__":
    main()
