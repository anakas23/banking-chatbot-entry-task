"""Reproducible analysis of the conversation history (Task 3).

Reads data/app.db directly (the same data that History > Export Excel exports),
pairs every user message with the assistant reply that follows it, adds a manual
intent annotation (see INTENT_ANNOTATION), computes metrics and writes:

    analysis/output/turns.csv          one row per user turn (message + reply + annotation)
    analysis/output/metrics.json       headline metrics used in the report
    analysis/figures/*.png             charts used in the report

    python analysis/analyze.py
"""

import json
import sqlite3
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "app.db"
OUT = ROOT / "analysis" / "output"
FIG = ROOT / "analysis" / "figures"

# --- Manual annotation -----------------------------------------------------
# The dataset has no ground truth. The 28 distinct user messages were labelled by
# hand with the route that SHOULD have handled them given the bot's current scope.
# "UNCOVERED:<topic>" = legitimate banking request with no matching route.
# This is the analyst's interpretation, not a fact from the data.
INTENT_ANNOTATION = {
    "What documents do I need for a home loan?": "loan_info",
    "I would like information about a personal loan.": "loan_info",
    "What documents do I need?": "loan_info",  # follow-up inside a personal-loan conversation
    "Can I apply for a personal loan?": "loan_info",
    "How do you decide if I am eligible for a loan?": "loan_info",
    "What is the interest rate on a car loan?": "loan_info",
    "My card was stolen, block it now!": "card_blocking",
    "I lost my debit card.": "card_blocking",
    "Someone stole my credit card.": "card_blocking",
    "There are transactions on my card that I did not make.": "card_blocking",
    "What is my current account balance?": "account_balance",
    "Did my salary arrive today?": "account_balance",
    "Show my five latest transactions.": "account_balance",
    "Hello!": "small_talk",
    "Who are you?": "small_talk",
    "Thanks for your help.": "small_talk",
    "Goodbye and thank you.": "small_talk",
    "I need to speak to a human agent.": "agent_handoff",
    "This bot is not helping. Connect me to support.": "agent_handoff",
    "Can a bank employee call me?": "agent_handoff",
    "I want a real person, please.": "agent_handoff",
    "Increment my Redis demo counter and tell me its value.": "redis_counter",
    "What is the weather in Zagreb?": "weather_lookup",
    "How much does an international transfer cost?": "UNCOVERED:international_transfer_fees",
    "Do you support instant SEPA payments?": "UNCOVERED:sepa_instant",
    "How do I change my standing order?": "UNCOVERED:standing_order",
    "What is the daily ATM withdrawal limit?": "UNCOVERED:atm_limit",
    "Can I open a savings account for my child?": "UNCOVERED:child_savings",
}

# Replies on the correct route whose content is still wrong or misleading
# (analyst judgement after reading every distinct reply).
BAD_CONTENT_ON_CORRECT_ROUTE = {
    "Wait until tomorrow and check whether the card appears before contacting support.":
        "harmful advice for unauthorised card transactions",
}

OUTCOME_LABELS = {
    "ok": "Ispravna ruta, primjeren odgovor",
    "bad_content": "Ispravna ruta, pogrešan sadržaj",
    "action_mismatch": "Ispravna ruta, odgovor ≠ rezultat akcije",
    "misroute": "Pogrešna ruta",
    "false_fallback": "Fallback na podržanoj temi",
    "uncovered": "Fallback, tema nije podržana",
}
OK_OUTCOMES = {"ok"}

BLUE, ORANGE, GRAY = "#257de0", "#f47230", "#b3b3b3"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    con = sqlite3.connect(DB)
    msgs = pd.read_sql(
        """
        select m.*, cv.status as conversation_status, u.username, u.external_user_id
        from chatmessage m
        join conversation cv on cv.id = m.conversation_id
        left join userprofile u on u.id = cv.user_profile_id
        """,
        con,
    )
    convs = pd.read_sql("select * from conversation", con)
    msgs["created_at"] = pd.to_datetime(msgs["created_at"], format="mixed")
    msgs = msgs.sort_values(["conversation_id", "created_at"]).reset_index(drop=True)
    return msgs, convs


def build_turns(msgs: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for cid, group in msgs.groupby("conversation_id", sort=False):
        group = group.reset_index(drop=True)
        turn_no = 0
        for i, msg in group.iterrows():
            if msg.role != "user" or i + 1 >= len(group):
                continue
            turn_no += 1
            reply = group.loc[i + 1]
            action = json.loads(reply.action_result) if reply.action_result and reply.action_result != "null" else None
            docs = json.loads(reply.retrieved_documents) if reply.retrieved_documents else []
            rows.append({
                "conversation_id": cid,
                "turn_no": turn_no,
                "turns_in_conversation": None,
                "user_type": "anonymous" if pd.isna(msg.username) else "known",
                "username": msg.username,
                "user_message": msg.content,
                "detected_route": reply.detected_route_id,
                "reply": reply.content,
                "rating": reply.user_rating,
                "handoff_requested": bool(reply.handoff_requested),
                "handed_to_agent": bool(reply.handed_to_agent),
                "rag_sources": ";".join(sorted({d.get("source", "") for d in docs})),
                "rag_chunks": len(docs),
                "action_ok": action.get("ok") if action else None,
                "action_variables": json.dumps(action.get("variables")) if action else None,
                "action_error": action.get("error") if action else None,
                "user_at": msg.created_at,
                "reply_at": reply.created_at,
            })
    turns = pd.DataFrame(rows)
    turns["turns_in_conversation"] = turns.groupby("conversation_id")["turn_no"].transform("max")
    turns["expected_route"] = turns["user_message"].map(INTENT_ANNOTATION)
    assert turns["expected_route"].notna().all(), "unannotated user message"
    turns["outcome"] = turns.apply(classify, axis=1)
    turns["outcome_label"] = turns["outcome"].map(OUTCOME_LABELS)
    turns["rated"] = turns["rating"].notna()
    return turns


def classify(t: pd.Series) -> str:
    expected, got = t.expected_route, t.detected_route
    if expected.startswith("UNCOVERED:"):
        return "uncovered" if got == "fallback" else "misroute"
    if got == "fallback":
        return "false_fallback"
    if got != expected:
        return "misroute"
    if t.reply in BAD_CONTENT_ON_CORRECT_ROUTE:
        return "bad_content"
    if got == "redis_counter" and t.action_variables:
        value = json.loads(t.action_variables).get("counter_value")
        if str(value) not in t.reply.split():
            if f"{value}." not in t.reply:
                return "action_mismatch"
    return "ok"


def redis_counter_check(turns: pd.DataFrame) -> pd.DataFrame:
    r = turns[turns.detected_route == "redis_counter"].sort_values("reply_at").copy()
    r["redis_key"] = r.action_variables.map(lambda v: json.loads(v)["redis_key"])
    r["counter_value"] = r.action_variables.map(lambda v: json.loads(v)["counter_value"])
    r["value_in_reply"] = r.reply.str.extract(r"(\d+)").astype(int)[0]
    r["calls_on_same_key_so_far"] = r.groupby("redis_key").cumcount() + 1
    return r[["reply_at", "user_type", "redis_key", "calls_on_same_key_so_far", "counter_value", "value_in_reply", "rating"]]


def style(ax) -> None:
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=TEXT2, length=0)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def fig_outcomes_by_intent(turns: pd.DataFrame) -> None:
    t = turns.copy()
    t["intent"] = t.expected_route.str.replace("UNCOVERED:", "nije podržano: ", regex=False)
    t["good"] = t.outcome.isin(OK_OUTCOMES)
    agg = t.groupby("intent").agg(good=("good", "sum"), total=("good", "size"))
    agg["bad"] = agg.total - agg.good
    agg = agg.sort_values(["bad", "total"], ascending=[True, True])

    fig, ax = plt.subplots(figsize=(9, 5.6), dpi=150)
    y = range(len(agg))
    ax.barh(y, agg.good, color=BLUE, height=0.62, label="Ispravno obrađeno")
    ax.barh(y, agg.bad, left=agg.good, color=ORANGE, height=0.62, label="Neispravno obrađeno",
            edgecolor="white", linewidth=2)
    for i, (good, bad, total) in enumerate(zip(agg.good, agg.bad, agg.total)):
        ax.text(total + 0.3, i, f"{good}/{total}", va="center", fontsize=9, color=TEXT)
    ax.set_yticks(list(y), agg.index, fontsize=9, color=TEXT)
    ax.set_xlabel("Broj korisničkih poruka", color=TEXT2, fontsize=9)
    ax.set_xlim(0, agg.total.max() + 3)
    style(ax)
    ax.legend(loc="lower right", frameon=False, fontsize=9)
    ax.set_title("Obrada po korisničkoj namjeri (ručna anotacija, 110 korisničkih poruka)",
                 loc="left", fontsize=11, color=TEXT)
    fig.tight_layout()
    fig.savefig(FIG / "01_outcome_by_intent.png")
    plt.close(fig)


def fig_rating_by_outcome(turns: pd.DataFrame) -> None:
    order = ["ok", "bad_content", "action_mismatch", "misroute", "false_fallback", "uncovered"]
    agg = turns.groupby("outcome").agg(
        pos=("rating", lambda s: (s == 1).sum()),
        neg=("rating", lambda s: (s == 0).sum()),
        none=("rating", lambda s: s.isna().sum()),
    ).reindex(order).dropna()
    agg["total"] = agg[["pos", "neg", "none"]].sum(axis=1)

    fig, ax = plt.subplots(figsize=(9, 4.2), dpi=150)
    y = list(range(len(agg)))
    left = [0] * len(agg)
    for col, color, label in (("pos", BLUE, "Pozitivna (1)"), ("neg", ORANGE, "Negativna (0)"), ("none", GRAY, "Bez ocjene")):
        ax.barh(y, agg[col], left=left, color=color, height=0.62, label=label, edgecolor="white", linewidth=2)
        left = [a + b for a, b in zip(left, agg[col])]
    for i, (p, n, u, tot) in enumerate(zip(agg.pos, agg.neg, agg["none"], agg.total)):
        rated = p + n
        share = f"{p / rated:.0%} pozitivnih" if rated else "nema ocjena"
        ax.text(tot + 0.8, i, f"{share} od {int(rated)} ocijenjenih", va="center", fontsize=9, color=TEXT)
    ax.set_yticks(y, [OUTCOME_LABELS[o] for o in agg.index], fontsize=9, color=TEXT)
    ax.invert_yaxis()
    ax.set_xlim(0, agg.total.max() + 32)
    ax.set_xlabel("Broj korisničkih poruka", color=TEXT2, fontsize=9)
    style(ax)
    ax.legend(loc="lower right", frameon=False, fontsize=9)
    ax.set_title("Korisničke ocjene prema ishodu obrade poruke", loc="left", fontsize=11, color=TEXT)
    fig.tight_layout()
    fig.savefig(FIG / "02_rating_by_outcome.png")
    plt.close(fig)


def fig_ratings_by_route(turns: pd.DataFrame) -> None:
    agg = turns.groupby("detected_route").agg(
        pos=("rating", lambda s: (s == 1).sum()),
        neg=("rating", lambda s: (s == 0).sum()),
        none=("rating", lambda s: s.isna().sum()),
    )
    agg["total"] = agg.sum(axis=1)
    agg = agg.sort_values("total")

    fig, ax = plt.subplots(figsize=(9, 4.6), dpi=150)
    y = list(range(len(agg)))
    left = [0] * len(agg)
    for col, color, label in (("pos", BLUE, "Pozitivna (1)"), ("neg", ORANGE, "Negativna (0)"), ("none", GRAY, "Bez ocjene")):
        ax.barh(y, agg[col], left=left, color=color, height=0.62, label=label, edgecolor="white", linewidth=2)
        left = [a + b for a, b in zip(left, agg[col])]
    for i, (p, n, u, tot) in enumerate(zip(agg.pos, agg.neg, agg["none"], agg.total)):
        ax.text(tot + 0.3, i, f"+{p} / −{n} / ?{u}", va="center", fontsize=9, color=TEXT)
    ax.set_yticks(y, agg.index, fontsize=9, color=TEXT)
    ax.set_xlim(0, agg.total.max() + 6)
    ax.set_xlabel("Odgovori asistenta (bez pozdravnih poruka)", color=TEXT2, fontsize=9)
    style(ax)
    ax.legend(loc="lower right", frameon=False, fontsize=9)
    ax.set_title("Prepoznata ruta i korisnička ocjena odgovora", loc="left", fontsize=11, color=TEXT)
    fig.tight_layout()
    fig.savefig(FIG / "03_ratings_by_route.png")
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)

    msgs, convs = load()
    turns = build_turns(msgs)
    turns.to_csv(OUT / "turns.csv", index=False)

    rated = turns[turns.rated]
    latency = (turns.reply_at - turns.user_at).dt.total_seconds()
    known = turns.user_type == "known"

    metrics = {
        "conversations": int(len(convs)),
        "messages_total": int(len(msgs)),
        "welcome_messages": int((msgs.detected_route_id == "welcome").sum()),
        "user_turns": int(len(turns)),
        "conversations_by_turns": turns.groupby("conversation_id").turn_no.max().value_counts().to_dict(),
        "conversations_anonymous": int(convs.user_profile_id.isna().sum()),
        "user_profiles_total": int(msgs.username.nunique() + 0),
        "distinct_user_messages": int(turns.user_message.nunique()),
        "period": [str(msgs.created_at.min()), str(msgs.created_at.max())],
        "detected_route_counts": turns.detected_route.value_counts().to_dict(),
        "outcome_counts": turns.outcome.value_counts().to_dict(),
        "share_handled_correctly": round(turns.outcome.isin(OK_OUTCOMES).mean(), 3),
        "share_correct_route_annotated": round(
            (turns.outcome.isin({"ok", "bad_content", "action_mismatch"})).mean(), 3),
        "fallback_rate": round((turns.detected_route == "fallback").mean(), 3),
        "rating_coverage": round(turns.rated.mean(), 3),
        "positive_rate_rated": round(rated.rating.mean(), 3),
        "positive_rate_when_ok": round(rated[rated.outcome == "ok"].rating.mean(), 3),
        "positive_rate_when_not_ok": round(rated[rated.outcome != "ok"].rating.mean(), 3),
        "negative_ratings_total": int((rated.rating == 0).sum()),
        "negative_ratings_on_ok_outcome": int(((rated.rating == 0) & (rated.outcome == "ok")).sum()),
        "positive_rate_known": round(rated[known[rated.index]].rating.mean(), 3),
        "positive_rate_anonymous": round(rated[~known[rated.index]].rating.mean(), 3),
        "handled_correctly_known": round(turns[known].outcome.eq("ok").mean(), 3),
        "handled_correctly_anonymous": round(turns[~known].outcome.eq("ok").mean(), 3),
        "handoff_requests_expected": int((turns.expected_route == "agent_handoff").sum()),
        "handoff_requests_honoured": int(((turns.expected_route == "agent_handoff") & turns.handoff_requested).sum()),
        "handoff_conversations": int((convs.status == "handoff_requested").sum()),
        "rag_route_replies_without_chunks": int(
            (turns.detected_route.isin(["loan_info", "card_blocking"]) & (turns.rag_chunks == 0)).sum()),
        "followup_documents_question": turns[turns.user_message == "What documents do I need?"]
            .detected_route.value_counts().to_dict(),
        "latency_seconds": {"min": float(latency.min()), "median": float(latency.median()), "max": float(latency.max())},
    }
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=2, default=str))
    redis_counter_check(turns).to_csv(OUT / "redis_counter_check.csv", index=False)

    fig_outcomes_by_intent(turns)
    fig_rating_by_outcome(turns)
    fig_ratings_by_route(turns)

    print(json.dumps(metrics, indent=2, default=str))
    print(redis_counter_check(turns).to_string(index=False))
    print(turns.groupby(["expected_route", "detected_route", "outcome"]).size().to_string())


if __name__ == "__main__":
    main()
