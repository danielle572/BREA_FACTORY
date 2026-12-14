"""ARCHITECT: a planning desk. Dee hands it a spec (text she picked in the File room, e.g. an EMPIRE_COMMAND doc);
it proposes jobs for the right lanes, and each becomes a job that waits for approval (factory-made). Later changes
attach to a job that is still queued; once a job is on a bench its box is locked and a change becomes a new job
(benches.add_change). It builds nothing itself.

The Anthropic API is used only with the ARCHITECT switch on AND a monthly cap above what's been spent this month
(setting architect_monthly_cap_usd, default 0 = no calls at all). Model: claude-opus-5-5 ($4 in / $20 out per MTok),
with Anthropic's server-side refusal fallback turned on. The vault, keys and file contents outside the spec Dee
hands it are never sent."""
import json
from datetime import datetime, timezone

from app import activity, benches, hardrule, switches

MODEL = "claude-opus-5-5"
SONNET = "claude-sonnet-5-5"
# USD per million tokens: in, out, cache write (5 min), cache read. Official pricing page, checked Dec 13, 2026.
PRICES = {MODEL: (4.00, 20.00, 5.00, 0.20), SONNET: (2.00, 10.00, 2.50, 0.10)}
PRICE_IN, PRICE_OUT = PRICES[MODEL][:2]
WARN_AT = 0.80                                # "We're at $x of $y" once a month
MAX_SPEC_CHARS = 200_000

SYSTEM = (
    "YOUR TASK NOW: turn a spec into Claude Code jobs. You never build anything yourself; every job waits for Danny's "
    "approval. Answer ONLY with JSON: {\"jobs\": [{\"lane\": one of the lane keys given, \"title\": short, \"prompt\": what the "
    "bench should do, complete and self-contained, \"expected_artifact\": a file path inside that lane the job must "
    "write}]}. Keep jobs small and independent. Never mention .env, keys, tokens, passwords or credential files."
)


class ArchitectError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def month() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def cap_usd(conn) -> float:
    row = conn.execute("SELECT value FROM settings WHERE key = 'architect_monthly_cap_usd'").fetchone()
    try:
        return float(row["value"]) if row else 0.0
    except (TypeError, ValueError):
        return 0.0


def spent_usd(conn) -> float:
    row = conn.execute("SELECT usd FROM architect_spend WHERE month = %s", (month(),)).fetchone()
    return float(row["usd"]) if row else 0.0


def set_cap(conn, usd: float, actor: str) -> None:
    usd = max(0.0, min(float(usd), 500.0))
    conn.execute("INSERT INTO settings (key, value) VALUES ('architect_monthly_cap_usd', %s)"
                 " ON CONFLICT (key) DO UPDATE SET value = excluded.value", (json.dumps(usd),))
    activity.log(conn, actor, "architect.cap", "setting:architect_monthly_cap_usd", usd=usd)


def reserve_usd(conn) -> float:
    """Held back for support chats (Dee, Dec 13: $10 of the $40), so a customer is never met with silence."""
    row = conn.execute("SELECT value FROM settings WHERE key = 'support_reserve_usd'").fetchone()
    try:
        return max(0.0, float(row["value"])) if row else 0.0
    except (TypeError, ValueError):
        return 0.0


def talk_limit_usd(conn) -> float:
    """What Dee's own talk (and planning) may spend this month: the cap less the support reserve."""
    return max(0.0, cap_usd(conn) - reserve_usd(conn))


def add_spend(conn, usd: float, kind: str) -> float:
    usd = max(0.0, float(usd))
    conn.execute("INSERT INTO architect_spend (month, usd) VALUES (%s, %s) ON CONFLICT (month)"
                 " DO UPDATE SET usd = architect_spend.usd + excluded.usd", (month(), usd))
    conn.execute("INSERT INTO spend_by_kind (month, kind, usd) VALUES (%s, %s, %s) ON CONFLICT (month, kind)"
                 " DO UPDATE SET usd = spend_by_kind.usd + excluded.usd", (month(), kind[:20], usd))
    return usd


def model_cost(resp, model: str = MODEL) -> float:
    usage = getattr(resp, "usage", None)
    p_in, p_out, p_write, p_read = PRICES.get(model, PRICES[MODEL])
    n = lambda k: getattr(usage, k, 0) or 0
    return (n("input_tokens") * p_in + n("output_tokens") * p_out + n("cache_creation_input_tokens") * p_write
            + n("cache_read_input_tokens") * p_read) / 1e6


def record_cost(conn, resp, model: str = MODEL, kind: str = "plan") -> float:
    return add_spend(conn, model_cost(resp, model), kind)


def by_kind(conn) -> dict:
    rows = conn.execute("SELECT kind, usd FROM spend_by_kind WHERE month = %s", (month(),)).fetchall()
    return {r["kind"]: round(float(r["usd"]), 4) for r in rows}


def talk_allowed(conn) -> tuple[bool, str]:
    """(ok, Brea's plain sentence when not). Dee's talk stops at the cap less the support reserve."""
    cap, spent, limit = cap_usd(conn), spent_usd(conn), talk_limit_usd(conn)
    if cap <= 0:
        return False, "My monthly cap is set to $0, Danny, so I can't spend anything. Set it on the Architect desk."
    if spent >= limit:
        held = f" (${reserve_usd(conn):.0f} of it is kept for support)" if reserve_usd(conn) else ""
        return False, (f"I've hit this month's cap (${spent:.2f} of ${cap:.2f}){held}. Raise it if you want me to keep "
                       "talking. The board, the pings and your idea pad still work.")
    return True, ""


def warning_once(conn) -> str:
    """Once a month, at 80% of what Dee's talk may spend: one plain line. Empty otherwise."""
    limit, spent = talk_limit_usd(conn), spent_usd(conn)
    if limit <= 0 or spent < WARN_AT * limit:
        return ""
    if not conn.execute("INSERT INTO cap_warnings (month) VALUES (%s) ON CONFLICT DO NOTHING RETURNING month",
                        (month(),)).fetchone():
        return ""
    activity.log(conn, "brea", "cap.warned", "setting:architect_monthly_cap_usd", spent=round(spent, 2), limit=limit)
    return (f"Heads up: we're at ${spent:.2f} of the ${limit:.0f} I can use for talk this month "
            f"(${reserve_usd(conn):.0f} more is kept for support), Danny.")


def system_prompt() -> str:
    from app import brea                                    # Brea's persona (brea_persona.md), then the task
    return brea.persona() + "\n\n" + SYSTEM


def _call(api_key: str, spec: str, lanes: list[dict]):
    import anthropic                                        # loaded only when the switch is on and a call is allowed
    client = anthropic.Anthropic(api_key=api_key)
    lane_text = "\n".join(f"- {l['key']}: {l['name']}" for l in lanes)
    return client.beta.messages.create(
        model=MODEL, max_tokens=16000, system=system_prompt(),
        betas=["server-side-fallback-2026-07-01"],
        extra_body={"fallbacks": "default"},
        output_config={"effort": "medium"},
        messages=[{"role": "user", "content": f"Unlocked lanes:\n{lane_text}\n\nSPEC:\n{spec}"}],
    )


def plan(conn, cfg, spec: str, actor: str, caller=None) -> dict:
    switches.require(conn, "ARCHITECT")
    spec = (spec or "").strip()
    if not spec:
        raise ArchitectError(400, "Pick a spec first.")
    if len(spec) > MAX_SPEC_CHARS:
        raise ArchitectError(413, "That spec is too long for one plan. Split it, or hand over one section.")
    forbidden, reason = hardrule.is_forbidden(spec)
    if forbidden:
        raise ArchitectError(403, reason)
    cap, spent = cap_usd(conn), spent_usd(conn)
    if cap <= 0 or spent >= talk_limit_usd(conn):
        raise ArchitectError(402, f"Monthly cap reached (${spent:.2f} of ${cap:.2f}, ${reserve_usd(conn):.0f} kept for "
                                  "support). Raise the cap to plan more.")
    if not cfg.anthropic_api_key and caller is None:
        raise ArchitectError(503, "ANTHROPIC_API_KEY isn't set on the switchboard.")
    lanes = conn.execute("SELECT key, name FROM lanes WHERE unlocked AND state = 'open' ORDER BY key").fetchall()
    resp = (caller or _call)(cfg.anthropic_api_key, spec, lanes)
    cost = record_cost(conn, resp, MODEL, "plan")
    if getattr(resp, "stop_reason", None) == "refusal":
        activity.log(conn, actor, "architect.refused", "architect", usd=round(cost, 4))
        raise ArchitectError(422, "The model declined this spec. Nothing was queued.")
    text = "".join(getattr(b, "text", "") for b in resp.content if getattr(b, "type", "") == "text")
    try:
        proposed = json.loads(text[text.find("{"): text.rfind("}") + 1]).get("jobs", [])
    except (ValueError, AttributeError):
        raise ArchitectError(502, "The plan didn't come back as jobs. Nothing was queued.")
    made, skipped = [], []
    allowed = {l["key"] for l in lanes}
    for j in proposed[:20]:
        if not isinstance(j, dict) or j.get("lane") not in allowed:
            skipped.append({"job": j, "why": "lane not unlocked"})
            continue
        try:
            job = benches.create_job(conn, j["lane"], j.get("title", ""), j.get("prompt", ""),
                                     j.get("expected_artifact", ""), "architect", "architect")
            made.append(job["id"])
        except benches.BenchError as e:
            skipped.append({"job": j.get("title"), "why": e.message})
    activity.log(conn, actor, "architect.planned", "architect", jobs=len(made), skipped=len(skipped), usd=round(cost, 4))
    return {"jobs": made, "skipped": skipped, "usd": round(cost, 4), "spent_this_month": round(spent + cost, 4)}
