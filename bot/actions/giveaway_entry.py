"""Entry action for the "Najbrži prst" (fastest finger) giveaway.

Design
------
All shared state lives in Redis under one namespace per giveaway instance:

    giveaway:{<game_id>}:prizes    STRING  prize list (JSON), frozen on first entry
    giveaway:{<game_id>}:entries   HASH    participant_key -> winning record (JSON)
    giveaway:{<game_id>}:winners   LIST    winning records in award order (audit / export)
    giveaway:{<game_id>}:events    STREAM  every attempt that reached Redis (won / duplicate / exhausted)

The `{<game_id>}` part is a Redis Cluster hash tag, so all keys of one game would
live on the same shard and the Lua script stays valid in a cluster.

The decision "is this user new, which prize is next, record it" is made by a
single Lua script. Redis executes a script atomically, so two near-simultaneous
entries can never read the same "next position" and never receive the same prize,
and the same user can never be recorded twice.

Every outcome returns a fixed `assistant_message_override`, so the LLM is never
asked to phrase (and possibly invent) a prize. If the action fails in any way,
the route's `static_response` tells the user that no prize was assigned.
"""

import json
import os
from datetime import datetime, timezone

import redis

from core.actions_sdk import ActionInput, ActionResult, run_action


DEFAULT_PRIZES = [
    {"id": "car", "name": "a passenger car"},
    {"id": "laptop", "name": "a laptop"},
    {"id": "mobile_phone", "name": "a mobile phone"},
    {"id": "keychain", "name": "a keychain"},
    {"id": "keychain", "name": "a keychain"},
    {"id": "keychain", "name": "a keychain"},
]

# KEYS[1] prizes, KEYS[2] entries, KEYS[3] winners, KEYS[4] events
# ARGV[1] participant_key, ARGV[2] prizes JSON (used only if the game has no prizes yet),
# ARGV[3] conversation_id
ENTRY_SCRIPT = """
local now = redis.call('TIME')
local ts = now[1] .. '.' .. string.format('%06d', tonumber(now[2]))

redis.call('SET', KEYS[1], ARGV[2], 'NX')
local prizes = cjson.decode(redis.call('GET', KEYS[1]))
local total = #prizes

local existing = redis.call('HGET', KEYS[2], ARGV[1])
if existing then
    redis.call('XADD', KEYS[4], '*', 'outcome', 'duplicate', 'participant', ARGV[1],
               'conversation_id', ARGV[3], 'ts', ts)
    return {'duplicate', existing, redis.call('LLEN', KEYS[3]), total}
end

local position = redis.call('LLEN', KEYS[3]) + 1
if position > total then
    redis.call('XADD', KEYS[4], '*', 'outcome', 'exhausted', 'participant', ARGV[1],
               'conversation_id', ARGV[3], 'ts', ts)
    return {'exhausted', '', total, total}
end

local prize = prizes[position]
local record = cjson.encode({
    position = position,
    participant = ARGV[1],
    prize_id = prize['id'],
    prize_name = prize['name'],
    awarded_at = ts,
    conversation_id = ARGV[3],
})
redis.call('HSET', KEYS[2], ARGV[1], record)
redis.call('RPUSH', KEYS[3], record)
redis.call('XADD', KEYS[4], '*', 'outcome', 'won', 'participant', ARGV[1],
           'position', position, 'prize_id', prize['id'], 'conversation_id', ARGV[3], 'ts', ts)
return {'won', record, position, total}
"""


def game_keys(game_id: str) -> dict[str, str]:
    base = f"giveaway:{{{game_id}}}"
    return {
        "prizes": f"{base}:prizes",
        "entries": f"{base}:entries",
        "winners": f"{base}:winners",
        "events": f"{base}:events",
    }


def get_client() -> redis.Redis:
    # Short socket timeouts so a Redis outage fails fast with a clear message
    # instead of hitting the framework's action timeout.
    return redis.Redis.from_url(
        os.getenv("REDIS_URL", "redis://localhost:6379/0"),
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
    )


def to_iso(redis_ts: str) -> str:
    return datetime.fromtimestamp(float(redis_ts), tz=timezone.utc).isoformat()


def participant_key(action_input: ActionInput) -> str | None:
    user = action_input.user
    if user.is_anonymous:
        return None
    if user.user_id:
        return f"user:{user.user_id}"
    if user.username:
        return f"username:{user.username}"
    return None


def load_prizes(config: dict) -> list[dict]:
    prizes = config.get("prizes") or DEFAULT_PRIZES
    normalized = []
    for prize in prizes:
        if not isinstance(prize, dict) or not prize.get("id") or not prize.get("name"):
            raise ValueError("Each prize in the route config needs an 'id' and a 'name'.")
        normalized.append({"id": str(prize["id"]), "name": str(prize["name"])})
    if not normalized:
        raise ValueError("The giveaway has no prizes configured.")
    return normalized


def handle(action_input: ActionInput) -> ActionResult:
    config = action_input.config
    game_id = str(config.get("game_id", "najbrzi_prst"))

    base_variables = {
        "game_id": game_id,
        "event_type": "giveaway_entry",
    }

    key = participant_key(action_input)

    if key is None:
        return ActionResult(
            ok=True,
            variables={
                **base_variables,
                "outcome": "rejected_anonymous",
                "entry_recorded": False,
                "prize_awarded": False,
            },
            assistant_message_override=(
                "Only signed-in (known) users can take part in the \"Najbrži prst\" giveaway, "
                "because each participant must be identifiable and may enter only once. "
                "Please start a new conversation as a known user and ask to enter again."
            ),
        )

    try:
        prizes = load_prizes(config)
        client = get_client()
        keys = game_keys(game_id)
        script = client.register_script(ENTRY_SCRIPT)
        outcome, record_json, awarded_count, total = script(
            keys=[keys["prizes"], keys["entries"], keys["winners"], keys["events"]],
            args=[key, json.dumps(prizes), action_input.conversation.conversation_id or ""],
        )
        awarded_count = int(awarded_count)
        total = int(total)
    except (redis.RedisError, ValueError) as exc:
        return ActionResult(
            ok=False,
            variables={
                **base_variables,
                "outcome": "technical_error",
                "entry_recorded": False,
                "prize_awarded": False,
                "error_type": type(exc).__name__,
            },
            assistant_message_override=(
                "Sorry, I could not process your giveaway entry right now because of a technical problem. "
                "Your entry was not confirmed and no prize has been assigned. Please try again in a few minutes."
            ),
            error=f"Giveaway entry failed: {type(exc).__name__}",
        )

    common = {
        **base_variables,
        "outcome": outcome,
        "prizes_total": total,
        "prizes_awarded_total": awarded_count,
        "prizes_remaining": max(total - awarded_count, 0),
    }

    if outcome == "won":
        record = json.loads(record_json)
        return ActionResult(
            ok=True,
            variables={
                **common,
                "entry_recorded": True,
                "prize_awarded": True,
                "position": record["position"],
                "prize_id": record["prize_id"],
                "prize_name": record["prize_name"],
                "awarded_at": to_iso(record["awarded_at"]),
            },
            assistant_message_override=(
                f"Congratulations! Your entry has been recorded as number {record['position']} "
                f"and you have won {record['prize_name']}. "
                "Each participant can win only one prize, so further entries will not change this result."
            ),
        )

    if outcome == "duplicate":
        record = json.loads(record_json)
        return ActionResult(
            ok=True,
            variables={
                **common,
                "entry_recorded": False,
                "prize_awarded": False,
                "already_entered": True,
                "original_position": record["position"],
                "original_prize_id": record["prize_id"],
                "original_awarded_at": to_iso(record["awarded_at"]),
            },
            assistant_message_override=(
                "You have already entered the \"Najbrži prst\" giveaway. "
                f"Your entry was recorded as number {record['position']} and your prize is {record['prize_name']}. "
                "Each participant can enter only once, so this attempt was not counted as a new entry."
            ),
        )

    if outcome == "exhausted":
        return ActionResult(
            ok=True,
            variables={
                **common,
                "entry_recorded": False,
                "prize_awarded": False,
            },
            assistant_message_override=(
                "Thank you for your interest, but all prizes in the \"Najbrži prst\" giveaway "
                "have already been awarded. The prize fund is exhausted, so new entries can no longer win a prize."
            ),
        )

    raise RuntimeError(f"Unexpected giveaway outcome: {outcome}")


if __name__ == "__main__":
    run_action(handle)
