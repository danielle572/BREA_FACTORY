"""BREA IN THE FACTORY (her bubble, 2026-12-01). A chat with the factory's brain, the architect, as Brea.

- ARCHITECT off (the default): she says so politely and offers the Approval desk or today's summary. No model is called,
  nothing is stored.
- ARCHITECT on: one Anthropic call per message, inside the same hard monthly cap as planning. She plans, never builds:
  the chat can't create, approve or run anything. "Turn this into jobs" is the architect's plan, and each job waits for
  Dee's approval. The chat is not saved. The persona is brea_persona.md."""
import re
from pathlib import Path

from app import activity, alerts, architect, hardrule, switches

PERSONA_FILE = Path(__file__).with_name("brea_persona.md")
MAX_MESSAGE, MAX_TURNS = 4000, 12
OFF_REPLY = ("My planning switch is off right now, Danny, so I can't think things through with you here yet. "
             "I can take you to the Approval desk, or show you today's summary.")


def persona() -> str:
    return re.sub(r"<!--.*?-->", "", PERSONA_FILE.read_text(encoding="utf-8"), flags=re.S).strip()


def _call(api_key: str, system: str, messages: list[dict]):
    import anthropic                                        # loaded only when the switch is on and a call is allowed
    client = anthropic.Anthropic(api_key=api_key)
    return client.beta.messages.create(
        model=architect.MODEL, max_tokens=4000, system=system, betas=["server-side-fallback-2026-07-01"],
        extra_body={"fallbacks": "default"}, output_config={"effort": "low"}, messages=messages)


def turns(history, message: str) -> list[dict]:
    """Only plain user / assistant text, strictly alternating, starting with Danny, ending with the new message."""
    out: list[dict] = []
    for h in (history or [])[-MAX_TURNS:]:
        role = h.get("role") if isinstance(h, dict) else None
        text = str(h.get("text") or "").strip()[:MAX_MESSAGE] if role in ("user", "assistant") else ""
        if text and (out or role == "user"):
            if out and out[-1]["role"] == role:
                out[-1]["content"] += "\n" + text
            else:
                out.append({"role": role, "content": text})
    if out and out[-1]["role"] == "user":
        out.pop()
    return out + [{"role": "user", "content": message}]


def chat(conn, cfg, message: str, history, actor: str, caller=None) -> dict:
    if not switches.is_on(conn, "ARCHITECT"):
        return {"off": True, "reply": OFF_REPLY, "offers": ["approvals", "summary"]}
    message = (message or "").strip()
    if not message:
        raise architect.ArchitectError(400, "Type something first.")
    if len(message) > MAX_MESSAGE:
        raise architect.ArchitectError(413, "That's long for a chat. Hand it to me on the Architect desk as a spec.")
    msgs = turns(history, message)
    if hardrule.is_forbidden([m["content"] for m in msgs if m["role"] == "user"])[0]:
        return {"off": False, "offers": [], "reply": "That mentions a key, a password or a .env file, Danny. I don't touch "
                "those and I didn't send it anywhere. Say it without that part."}
    cap, spent = architect.cap_usd(conn), architect.spent_usd(conn)
    if cap <= 0 or spent >= cap:
        return {"off": False, "offers": ["approvals", "summary"], "reply": f"I've hit this month's cap (${spent:.2f} of "
                f"${cap:.2f}), Danny. Raise it on the Architect desk if you want me to keep going."}
    if not cfg.anthropic_api_key and caller is None:
        raise architect.ArchitectError(503, "ANTHROPIC_API_KEY isn't set on the switchboard.")
    facts = "\n".join("- " + l for l in alerts.daily_summary(conn)["lines"])
    system = persona() + "\n\n**The Factory's records right now (facts you may use)**\n" + facts
    resp = (caller or _call)(cfg.anthropic_api_key, system, msgs)
    cost = architect.record_cost(conn, resp)
    text = "".join(getattr(b, "text", "") for b in resp.content if getattr(b, "type", "") == "text").strip()
    if getattr(resp, "stop_reason", None) == "refusal" or not text:
        text = "I can't help with that one, Danny."
    activity.log(conn, actor, "brea.chat", "brea", usd=round(cost, 4))      # never the words
    return {"off": False, "reply": text, "offers": [], "usd": round(cost, 4)}
