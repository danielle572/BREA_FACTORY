"""BREA SAYS WHEN SOMETHING IS OFF (overnight Stage A, Dee Dec 15).

Brea's short summary gets every switch's state in plain words, and the parts that need a plug-in or an outside account
say whether they are connected yet (watchdog, support button, Buffer, Brea 3 doorway). Silence from something that is
switched off or not connected is NOT an all-clear, so:
  - summary_lines(): the facts she reads every time (added to brea.SUMMARY_SOURCES);
  - guard(): after she answers, if Dee asked about something that is off / not connected and the reply doesn't say so
    plainly, a plain line is put FIRST ("The watchdog is switched off, so it isn't watching anything."). Code, not
    hope: a reply like "nothing to report" can never stand alone for a part that isn't running.
"Connected" means the Factory has seen real evidence, never a guess: a watchdog report from an app, a customer arriving
through an app's Support button, Buffer's two settings present on Railway (names only, never values), a signed item
through Brea 3's doorway."""
import os
import re

from app import switches

# Every switch, in Dee's words. Order = how Brea lists them.
PLAIN = {
    "ARCHITECT": "Brea's brain here (talking with you)",
    "BREA_SEES_ALL": "Brea reading the Review room, status board, calendar and switches",
    "KEYS_ROOM": "Keys and connections (where outside keys are pasted once)",
    "BREA_VOICE": "talking to Brea by voice",
    "REVIEW": "the Review room (your one inbox)",
    "STATUS_BOARD": "the status board, Command room, calendar, nudges and idea pad",
    "DESIGN_ROOM": "the design room",
    "MARKETING": "marketing (Brea writing the week's posts)",
    "MARKETING_BUFFER": "sending approved posts to Buffer",
    "SUPPORT": "support cases",
    "SUPPORT_CHAT": "the support chat for customers (the Support button and the support page)",
    "SUPPORT_EMAIL": "the support email line",
    "WATCHDOG": "the watchdog (catching errors in the apps)",
    "FALLBACK_ALERTS": "urgent texts and emails to you when Brea 3 isn't answering",
    "ALERTS_TO_BREA": "alerts to Brea 3",
    "DOOR_BREA3": "Brea 3's doorway",
    "DOOR_BOSS_REBUILD": "The BOSS's doorway",
    "DOOR_BREA_EXECUTIVE": "the Brea Executive doorway",
    "BENCHES": "the benches (build jobs on the Aurora)",
    "INTAKE": "intake (new work arriving from the apps)",
    "FILE_ROOM": "the file room",
    "LAUNCHERS": "the launchers",
    "VAULT": "the vault",
    "NIGHT_BACKUP": "the night backup",
    "NIGHT_CLEANUP": "the night cleanup",
}

# What Dee might call each one in a question (lower case).
ASKED = {
    "WATCHDOG": r"watch ?dog|errors?|crash(es|ed)?|bugs?",
    "SUPPORT_CHAT": r"support (chat|button|page)|customers? (chat|support)",
    "SUPPORT_EMAIL": r"support e-?mails?|email line",
    "SUPPORT": r"support cases?|\bcases?\b|support",
    "MARKETING_BUFFER": r"buffer|post(ed|ing)? to instagram|instagram",
    "MARKETING": r"marketing|(this )?week'?s posts|\bposts?\b",
    "DOOR_BREA3": r"brea ?3'?s? (door(way)?)|doorway",
    "DOOR_BOSS_REBUILD": r"(the )?boss'?s? door(way)?",
    "DOOR_BREA_EXECUTIVE": r"(brea executive|askbrea)'?s? door(way)?",
    "ALERTS_TO_BREA": r"alerts? to brea|brea 3 alerts?",
    "FALLBACK_ALERTS": r"fallback|urgent texts?",
    "STATUS_BOARD": r"status board|command room|calendar|nudges?|idea pad|\bboard\b",
    "REVIEW": r"review room|inbox|approvals?",
    "BENCHES": r"bench(es)?|build jobs?",
    "DESIGN_ROOM": r"design room",
    "INTAKE": r"intake",
    "FILE_ROOM": r"file room",
    "LAUNCHERS": r"launchers?",
    "VAULT": r"\bvault\b",
    "NIGHT_BACKUP": r"backups?",
    "NIGHT_CLEANUP": r"clean ?up",
    "BREA_VOICE": r"\bvoice\b|\bmic\b",
    "BREA_SEES_ALL": r"(can|could) (brea|you) (see|read)|what (brea|you) (can )?(see|read)",
    "KEYS_ROOM": r"keys? (and|&) connections|keys? page|where (do|does) (the|my) keys?",
}
SAYS_SO = re.compile(r"switched off|turned off|is off\b|are off\b|not connected|isn'?t connected|aren'?t connected", re.I)
MAX_FIRST_LINES = 3


def _seen(conn, sql: str, args=()) -> bool:
    try:
        return conn.execute(sql, args).fetchone() is not None
    except Exception:
        return False


def connections(conn) -> dict:
    """{switch key: (connected?, plain reason when not)} for the parts that need a plug-in or an outside account."""
    buffer_set = bool(os.environ.get("BUFFER_ACCESS_TOKEN", "").strip() and os.environ.get("BUFFER_CHANNEL_ID", "").strip())
    return {
        "WATCHDOG": (_seen(conn, "SELECT 1 FROM problems LIMIT 1"),
                     "no app has sent it a report yet (the support plug-in isn't merged into any app yet)"),
        "SUPPORT_CHAT": (_seen(conn, "SELECT 1 FROM activity_log WHERE kind = 'support.signed_in'"
                                     " AND detail->>'way' = 'app button' LIMIT 1"),
                         "no customer has come in through an app's Support button yet (the plug-in isn't merged yet)"),
        "MARKETING_BUFFER": (buffer_set, "Buffer isn't connected: its access settings aren't on Railway yet"),
        "DOOR_BREA3": (_seen(conn, "SELECT 1 FROM activity_log WHERE kind = 'door.item_in' AND detail->>'lane' = 'BREA3'"
                                   " LIMIT 1"),
                       "nothing has come through it yet (Brea 3's plug-in branch isn't merged yet)"),
    }


def _name(key: str) -> str:
    return PLAIN.get(key, key)


def summary_lines(conn) -> list[str]:
    st = switches.all_states(conn)
    on = [k for k in PLAIN if st.get(k, {}).get("on")]
    off = [k for k in PLAIN if k in st and not st[k]["on"]]
    out = ["Switches ON: " + ("; ".join(f"{k} = {_name(k)}" for k in on) or "none"),
           "Switches OFF (when Danny asks about one of these, say plainly \"that's switched off\"; never \"nothing\" or "
           "anything that sounds like an all-clear): " + ("; ".join(f"{k} = {_name(k)}" for k in off) or "none")]
    for k, (ok, why) in connections(conn).items():
        if not ok:
            out.append(f"NOT CONNECTED YET: {_name(k)} ({k}, switch {'on' if st.get(k, {}).get('on') else 'off'}): {why}."
                       " Say \"that's not connected yet\"; no news from it is not an all-clear.")
    return out


def _state_line(key: str, on: bool, connected: tuple | None) -> str | None:
    name = _name(key)
    name = name[0].upper() + name[1:]
    if not on:
        return f"{name}: that's switched off, so it isn't doing anything right now. No news from it isn't an all-clear."
    if connected and not connected[0]:
        return f"{name}: that's not connected yet ({connected[1]}). No news from it isn't an all-clear."
    return None


def guard(conn, message: str, reply: str) -> str:
    """If the question is about something off / not connected and the reply doesn't say so, say it first."""
    if SAYS_SO.search(reply or ""):
        return reply
    msg = (message or "").lower()
    st, conns, first = switches.all_states(conn), None, []
    for key, pat in ASKED.items():
        if key not in st or not re.search(pat, msg):
            continue
        if conns is None:
            conns = connections(conn)
        line = _state_line(key, st[key]["on"], conns.get(key))
        if line:
            first.append(line)
        if len(first) >= MAX_FIRST_LINES:
            break
    return ("\n".join(first) + "\n\n" + reply) if first else reply
