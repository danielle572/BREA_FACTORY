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
PRICE_IN, PRICE_OUT = 4.00, 20.00            # USD per million tokens (cached 2026-11-03)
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


def record_cost(conn, resp) -> float:
    usage = getattr(resp, "usage", None)
    cost = ((getattr(usage, "input_tokens", 0) or 0) * PRICE_IN + (getattr(usage, "output_tokens", 0) or 0) * PRICE_OUT) / 1e6
    conn.execute("INSERT INTO architect_spend (month, usd) VALUES (%s, %s) ON CONFLICT (month)"
                 " DO UPDATE SET usd = architect_spend.usd + excluded.usd", (month(), cost))
    return cost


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
    if cap <= 0 or spent >= cap:
        raise ArchitectError(402, f"Monthly cap reached (${spent:.2f} of ${cap:.2f}). Raise the cap to plan more.")
    if not cfg.anthropic_api_key and caller is None:
        raise ArchitectError(503, "ANTHROPIC_API_KEY isn't set on the switchboard.")
    lanes = conn.execute("SELECT key, name FROM lanes WHERE unlocked AND state = 'open' ORDER BY key").fetchall()
    resp = (caller or _call)(cfg.anthropic_api_key, spec, lanes)
    cost = record_cost(conn, resp)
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
