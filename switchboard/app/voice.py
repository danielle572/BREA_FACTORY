"""BREA'S VOICE IN THE FACTORY (Stage 1, switch BREA_VOICE, born OFF). Reuses Brea 3's voice setup, read-only copy of
its choices (BREA3/app/voice/stt.py + tts.py):
  - Listening: Deepgram Flux (flux-general-en on wss://api.deepgram.com/v2/listen), raw 16 kHz linear16, keyterm
    "Brea". Push-to-talk: the page streams the mic while Dee holds the button; letting go sends ForceEndTurn. Her words
    show as she speaks ("heard"), then "final". The Deepgram key stays on the server; it never reaches the page.
  - Her voice: Fish Audio s2.1-pro, latency "balanced", mp3, her private reference voice. One sentence per request, so
    the page shows each sentence as it's spoken. Her voice reads only her own reply, never a file aloud.
Railway variables (names only): DEEPGRAM_API_KEY, FISH_API_KEY, FISH_REFERENCE_ID.
Costs go into the one monthly cap: listening $0.0065/min + keyterms $0.0013/min (deepgram.com/pricing, Dec 13, promo
price), voice $15 per million bytes of text (docs.fish.audio, Dec 13). Nothing is called when the cap is reached.
No audio and no words are ever stored or logged."""
import asyncio
import json
import logging
import os
from urllib.parse import urlencode

import httpx

from app import activity, architect, switches

log = logging.getLogger("switchboard.voice")

FLUX_URL = "wss://api.deepgram.com/v2/listen"
FLUX_MODEL = "flux-general-en"
FLUX_PARAMS = {"model": FLUX_MODEL, "encoding": "linear16", "sample_rate": "16000", "eot_timeout_ms": "1500"}
KEYTERMS = ("Brea", "Hey Brea", "Danny", "Factory", "Review room")
BYTES_PER_SECOND = 32_000
MAX_LISTEN_S = 90.0
FINISH_GRACE_S = 2.0
CONNECT_TIMEOUT_S = 6.0
LISTEN_PER_MIN = 0.0065 + 0.0013
FISH_URL = "https://api.fish.audio/v1/tts"
FISH_MODEL = "s2.1-pro"
FISH_PER_BYTE = 15.0 / 1_000_000
MAX_SPEAK = 600                                           # one sentence at a time

MESSAGES = {
    "voice_off": "Voice is off right now (BREA_VOICE). Typing works.",
    "brain_off": "My brain switch is off right now. Typing tells you the same.",
    "capped": "I've hit this month's cap, so my ears and voice are resting. Typing still gets the free answers.",
    "not_set_up": "Hearing you isn't set up yet (DEEPGRAM_API_KEY). Typing works.",
    "refused": "My ears wouldn't connect (the speech service refused). Typing works.",
    "no_credit": "My ears wouldn't connect (the speech service account needs attention). Typing works.",
    "unreachable": "I couldn't reach my ears just now. Typing works.",
    "dropped": "I lost you partway through. Try again, or type it.",
    "error": "Something went wrong with hearing you. Typing works.",
}


class VoiceError(Exception):
    def __init__(self, code: int, kind: str, message: str | None = None):
        super().__init__(kind)
        self.code, self.kind, self.message = code, kind, message or MESSAGES.get(kind, "Voice didn't work just now.")


def keys() -> dict:
    """Read at use time (names in ENV_VARIABLES.md); never logged, never sent to the page."""
    return {"deepgram": os.environ.get("DEEPGRAM_API_KEY", "").strip(), "fish": os.environ.get("FISH_API_KEY", "").strip(),
            "voice": os.environ.get("FISH_REFERENCE_ID", "").strip()}


def gate(conn) -> None:
    """Voice needs BREA_VOICE and ARCHITECT on, and room under the cap. Raises VoiceError otherwise."""
    if not switches.is_on(conn, "BREA_VOICE"):
        raise VoiceError(409, "voice_off")
    if not switches.is_on(conn, "ARCHITECT"):
        raise VoiceError(409, "brain_off")
    if not architect.talk_allowed(conn)[0]:
        raise VoiceError(402, "capped")


def flux_url() -> str:
    return FLUX_URL + "?" + urlencode(list(FLUX_PARAMS.items()) + [("keyterm", k) for k in KEYTERMS])


def deepgram_connector(api_key: str):
    from websockets.asyncio.client import connect

    def open_session():
        return connect(flux_url(), additional_headers={"Authorization": f"Token {api_key}"},
                       open_timeout=CONNECT_TIMEOUT_S, ping_interval=20, max_size=2 ** 20)
    return open_session


def _connect_kind(exc: Exception) -> str:
    status = getattr(getattr(exc, "response", None), "status_code", None)
    return "refused" if status in (401, 403) else "no_credit" if status == 402 else "unreachable"


async def listen(page, open_session, max_s: float = MAX_LISTEN_S, grace_s: float = FINISH_GRACE_S) -> dict:
    """One push-to-talk turn between the page (a Starlette WebSocket, already accepted) and Deepgram.
    Page -> server: binary audio; {"type": "finish"} when Dee lets go; {"type": "cancel"}.
    Server -> page: {"type": "ready"} · {"type": "heard", "transcript"} · {"type": "final", "transcript"} ·
    {"type": "error", "kind", "message"}. Returns {"transcript", "seconds", "outcome"}; nothing is stored."""
    sent, heard, outcome = 0, "", "error"

    async def tell(msg):
        try:
            await page.send_json(msg)
        except Exception:
            pass

    try:
        session = open_session()
        try:
            dg = await asyncio.wait_for(session.__aenter__(), timeout=CONNECT_TIMEOUT_S + 1)
        except asyncio.TimeoutError:
            raise VoiceError(503, "unreachable") from None
        except Exception as e:
            raise VoiceError(503, _connect_kind(e)) from None
        try:
            await tell({"type": "ready"})
            final = asyncio.get_running_loop().create_future()

            async def from_page():
                nonlocal sent
                while True:
                    msg = await page.receive()
                    if msg["type"] == "websocket.disconnect":
                        return "gone"
                    if msg.get("bytes"):
                        sent += len(msg["bytes"])
                        await dg.send(msg["bytes"])
                    elif msg.get("text"):
                        try:
                            kind = json.loads(msg["text"]).get("type")
                        except ValueError:
                            continue
                        if kind == "finish":
                            await dg.send(json.dumps({"type": "ForceEndTurn"}))
                            return "finish"
                        if kind == "cancel":
                            return "cancel"

            async def from_deepgram():
                nonlocal heard
                async for raw in dg:
                    if isinstance(raw, bytes):
                        continue
                    data = json.loads(raw)
                    if data.get("type") == "TurnInfo":
                        heard = data.get("transcript") or heard
                        if data.get("event") == "EndOfTurn":
                            if not final.done():
                                final.set_result(data.get("transcript") or heard)
                            return
                        await tell({"type": "heard", "transcript": heard})
                    elif data.get("type") == "Error":
                        raise VoiceError(502, "error")
                if not final.done():
                    raise VoiceError(502, "dropped")

            up, down = asyncio.create_task(from_page()), asyncio.create_task(from_deepgram())
            try:
                done, _ = await asyncio.wait({up, down}, timeout=max_s, return_when=asyncio.FIRST_COMPLETED)
                if down in done:
                    down.result()
                    transcript, outcome = final.result(), "end_of_turn"
                elif up in done and up.result() in ("cancel", "gone"):
                    outcome = "cancelled" if up.result() == "cancel" else "page_gone"
                    await tell({"type": "cancelled"})
                    return {"transcript": "", "seconds": sent / BYTES_PER_SECOND, "outcome": outcome}
                else:
                    if up not in done:
                        await dg.send(json.dumps({"type": "ForceEndTurn"}))
                    try:
                        transcript = await asyncio.wait_for(asyncio.shield(final), grace_s)
                    except asyncio.TimeoutError:
                        transcript = heard
                    outcome = "let_go" if up in done else "time_limit"
            finally:
                for t in (up, down):
                    t.cancel()
                await asyncio.gather(up, down, return_exceptions=True)
            await tell({"type": "final", "transcript": transcript})
            return {"transcript": transcript, "seconds": sent / BYTES_PER_SECOND, "outcome": outcome}
        finally:
            try:
                await session.__aexit__(None, None, None)
            except Exception:
                pass
    except VoiceError as e:
        await tell({"type": "error", "kind": e.kind, "message": e.message})
        return {"transcript": "", "seconds": sent / BYTES_PER_SECOND, "outcome": e.kind}
    except Exception as e:
        kind = "dropped" if type(e).__name__.startswith("ConnectionClosed") else "error"
        log.warning("listening ended: %s", type(e).__name__)
        await tell({"type": "error", "kind": kind, "message": MESSAGES[kind]})
        return {"transcript": "", "seconds": sent / BYTES_PER_SECOND, "outcome": kind}


def record_listen(conn, seconds: float, outcome: str) -> float:
    usd = architect.add_spend(conn, seconds / 60 * LISTEN_PER_MIN, "listen") if seconds > 0 else 0.0
    activity.log(conn, "dee", "brea.listened", "brea", seconds=round(seconds, 1), outcome=outcome, usd=round(usd, 5))
    return usd


def speak(conn, text: str, transport: httpx.BaseTransport | None = None) -> bytes:
    """One sentence of her own reply, as mp3. Counted in the cap before the call is made."""
    gate(conn)
    text = (text or "").strip()[:MAX_SPEAK]
    if not text:
        raise VoiceError(400, "empty", "Nothing to say.")
    k = keys()
    if not (k["fish"] and k["voice"]):
        raise VoiceError(503, "not_set_up", "My voice isn't set up yet (FISH_API_KEY / FISH_REFERENCE_ID). The words "
                                            "are on the screen.")
    body = {"text": text, "reference_id": k["voice"], "format": "mp3", "mp3_bitrate": 128, "latency": "balanced",
            "normalize": True}
    headers = {"Authorization": f"Bearer {k['fish']}", "model": FISH_MODEL, "content-type": "application/json"}
    try:
        with httpx.Client(timeout=httpx.Timeout(connect=5.0, read=20.0, write=10.0, pool=5.0), transport=transport) as c:
            r = c.post(FISH_URL, json=body, headers=headers)
    except httpx.HTTPError as e:
        raise VoiceError(503, "unreachable", "I couldn't reach my voice just now. The words are on the screen.") from None
    if r.status_code != 200 or not r.content:
        raise VoiceError(502, "voice_failed", f"My voice didn't come through (the voice service said {r.status_code}). "
                                              "The words are on the screen.")
    usd = architect.add_spend(conn, len(text.encode("utf-8")) * FISH_PER_BYTE, "voice")
    activity.log(conn, "brea", "brea.spoke", "brea", chars=len(text), usd=round(usd, 5))        # never the words
    return r.content
