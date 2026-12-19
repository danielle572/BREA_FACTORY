"""PLAIN-ENGLISH EXPLANATIONS (Dee, Dec 17 "Brea knows everything"). For every switch: what turning it on does, what it
needs first, and whether it's safe to turn on NOW (checked against the Factory's real records: which settings exist
by NAME, never a value). For every kind of Review room item: what it is, why it needs Dee, and exactly what Approve,
Not now and Reject change. Used by Dee's Brea (behind BREA_SEES_ALL) and in every message to Brea 3. No AI, no cost."""
import os

from app import switches

# name -> (what turning it on does, what it needs first: [(setting NAME | switch, plain words)], extra note)
SWITCHES = {
    "ARCHITECT": ("Wakes Brea's brain here: she can talk with you (Sonnet; Opus when you ask) and plan jobs. Costs money "
                  "per chat, inside your monthly cap.", [("env:ANTHROPIC_API_KEY", "the Anthropic key on Railway")], ""),
    "BREA_VOICE": ("Lets you talk to Brea by voice (hold the mic) and hear her answer in her own voice.",
                   [("sw:ARCHITECT", "ARCHITECT on")], ""),
    "BREA_SEES_ALL": ("Lets your Brea READ everything you can see in the Factory: the Review room in full, status board, "
                      "calendar, switches, marketing posts, the empire's shared files and her 'what I already know' "
                      "summary. She can never approve or change anything. Customers' support Brea never gets it.",
                      [("sw:ARCHITECT", "ARCHITECT on, to talk with her")], ""),
    "REVIEW": ("Opens the Review room: your one inbox for everything that needs your yes.", [], ""),
    "KEYS_ROOM": ("Opens Keys and connections: you paste an outside key once (like Buffer's), it's stored locked, and "
                  "afterwards it only shows Connected. Changes need your PIN.",
                  [("env:KEYS_MASTER_KEY", "the page's own lock key (Claude Code sets it)")], ""),
    "STATUS_BOARD": ("The status board, Command room, calendar, nudges and idea pad. Free (no AI).", [], ""),
    "DESIGN_ROOM": ("The design room: specs and website designs, shown read-only.", [("sw:FILE_ROOM", "FILE_ROOM on")], ""),
    "FILE_ROOM": ("Lets the Factory open files in the lane folders on the Aurora, read-only, through the agent. Private "
                  "files (.env, keys) are never shown.", [], ""),
    "MARKETING": ("Brea writes each week's posts for @theboss.app on Tuesdays and puts them in the Review room for you. "
                  "Nothing is posted by this switch.", [("sw:ARCHITECT", "ARCHITECT on, for Brea to write")], ""),
    "MARKETING_BUFFER": ("Sends the posts you approved to Instagram through Buffer, at 7 PM Toronto. This one POSTS "
                         "for real.", [("env:BUFFER_ACCESS_TOKEN", "the Buffer key on Railway"),
                                       ("env:BUFFER_ORGANIZATION_ID", "the Buffer organization id"),
                                       ("env:BUFFER_CHANNEL_ID", "the @theboss.app channel id"),
                                       ("sw:MARKETING", "MARKETING on")],
                         "Turn it on only after the Buffer draft test (CONNECT_BUFFER_CHECKLIST.html step 8) passed."),
    "ALERTS_TO_BREA": ("Sends the Factory's messages to your Brea 3: what needs you (a bubble), what finished, the "
                       "status summary, calendar dates and the daily summary. Brea 3 can send your decisions back.",
                       [("env:BREA3_ALERT_URL", "Brea 3's door address"),
                        ("env:FACTORY_TO_BREA3_SECRET", "the shared secret")], ""),
    "FALLBACK_ALERTS": ("When Brea 3 isn't answering, urgent alerts text and email you directly (at most once an hour "
                        "per problem).", [("env:FALLBACK_EMAIL_API_KEY", "the email key"),
                                          ("env:FALLBACK_EMAIL_FROM", "the sender address"),
                                          ("env:DEE_ALERT_EMAIL", "your alert email")], ""),
    "DOOR_BREA3": ("Brea 3 can put items into the Review room and gets your answers back (signed).",
                   [("env:DOOR_SECRET_BREA3", "the door secret")], ""),
    "DOOR_BOSS_REBUILD": ("The BOSS can put items into the Review room and gets your answers back (signed).",
                          [("env:DOOR_SECRET_BOSS_REBUILD", "the door secret")], ""),
    "DOOR_BREA_EXECUTIVE": ("Brea Executive can put items into the Review room and gets your answers back (signed).",
                            [("env:DOOR_SECRET_BREA_EXECUTIVE", "the door secret")], ""),
    "SUPPORT": ("Support cases: problems customers report become cases the Factory works on (fixes wait for you).", [], ""),
    "SUPPORT_CHAT": ("Customers can chat with the support Brea (their own business only) from the app's Support button.",
                     [("sw:SUPPORT", "SUPPORT on"), ("env:ANTHROPIC_API_KEY", "the Anthropic key")],
                     "Customer-facing: turn on only when the apps' Support buttons are merged."),
    "SUPPORT_EMAIL": ("Support emails open or update a case and get a reply.", [("sw:SUPPORT", "SUPPORT on")], ""),
    "WATCHDOG": ("The apps report errors and slow pages (no customer data); one problem = one case.", [], ""),
    "INTAKE": ("Lead copies from BOSS HQ and askbrea HQ land on the Loading dock.", [], ""),
    "BENCHES": ("Build jobs run on the Aurora's benches (each job waits for your approval first).", [], ""),
    "LAUNCHERS": ("The Launcher room's Start / Stop / Restart Brea buttons (each run waits for your approval).", [], ""),
    "VAULT": ("The Vault (the sealed keys box).", [], ""),
    "NIGHT_BACKUP": ("Reports on the avatar lane's nightly backup.", [], ""),
    "NIGHT_CLEANUP": ("Night cleanup proposals (nothing is deleted without you).", [], ""),
}

# subject_type -> (what it is, why it needs Dee, Approve does, Reject does)
ITEMS = {
    "checklist_drafts": ("Checklist drafts the Factory wrote for lanes that had none.",
                         "Only you can say a checklist is right: it decides what the status board counts.",
                         "They become those lanes' checklists: each lane renames its draft and names it on its map line, "
                         "then the status board counts it.",
                         "They stay drafts and count for nothing; tell Claude what to change."),
    "marketing_week": ("Next week's Instagram posts, written for @theboss.app.",
                       "Nothing goes on Instagram without your yes.",
                       "Only says you've seen the week; each post still needs your tap in the preview.",
                       "The week is set aside; nothing posts."),
    "job": ("A build job planned for a bench on the Aurora.", "Jobs change code or files, so each one waits for you.",
            "The job is queued and runs on its bench.", "The job is cancelled; nothing runs."),
    "lane_item": ("Something a lane (Brea 3, The BOSS or Brea Executive) sent through its signed door.",
                  "The lane asked for your decision.", "Your yes goes back to that lane (signed); the lane acts on it.",
                  "Your no goes back to that lane; it doesn't act."),
    "brea_draft": ("A draft or proposal Brea wrote for you.", "Brea can only suggest; you decide.",
                   "Records your OK on the draft; nothing else happens by itself.", "The draft is dropped."),
    "launcher": ("A request to run a launcher (Start / Stop / Restart Brea).",
                 "It starts or stops something on the Aurora.", "The launcher runs once.", "It doesn't run."),
    "avatar_pin": ("New fingerprints for Brea's avatar levers (critical).", "It changes what the Factory trusts to run.",
                   "The new fingerprints are pinned; a written note is required.", "The old ones stay."),
    "problem": ("A problem the watchdog grouped from an app's error reports.", "Fixing it means changing an app.",
                "A bench job to investigate on a test copy is made (it waits for its own approval).",
                "No job is made; the problem stays on the list."),
    "case_step": ("A data change for a support case.", "It changes a customer's data.", "The change is made.",
                  "It isn't made."),
    "case_code": ("A code change for a support case (critical).", "It changes an app's code.",
                  "The change goes ahead; a written note is required.", "It doesn't."),
    "project_archive": ("Archive a finished project folder.", "It moves a folder.",
                        "The folder is moved to the archive (never deleted).", "It stays where it is."),
    "branch_merge": ("A Factory branch built for another lane, waiting to be merged by that lane.",
                     "Merging changes that lane's live code; only you can OK it.",
                     "Records your OK: that lane merges the branch and deploys it with its usual checks.",
                     "The branch stays unmerged."),
}
NOT_NOW = "Not now: nothing changes; it keeps waiting in the Review room."


def _have(conn, need: str) -> bool:
    kind, name = need.split(":", 1)
    if kind == "sw":
        return switches.is_on(conn, name)
    return bool(os.environ.get(name, "").strip())          # presence of the NAME only; the value is never read out


def switch(conn, name: str) -> str:
    name = str(name or "").strip().upper()
    if name not in SWITCHES:
        return f"There's no switch called {name or '(none)'}. The switches are: " + ", ".join(sorted(SWITCHES)) + "."
    what, needs, note = SWITCHES[name]
    on = switches.is_on(conn, name)
    missing = [words for need, words in needs if not _have(conn, need)]
    if on:
        safe = "It's ON now."
    elif missing:
        safe = "Not ready to turn on yet: missing " + "; ".join(missing) + "."
    else:
        safe = "Everything it needs is in place, so it's safe to turn on when you want it."
    return f"{name}: {what} {safe}" + (f" {note}" if note else "")


def item(row: dict) -> dict:
    """What a Review room item is, why it needs Dee, and what each choice changes."""
    what, why, yes, no = ITEMS.get(row.get("subject_type"), (
        "An item waiting for your decision.", "It was sent to you for a yes or no.",
        "Records your yes; whoever sent it acts on it.", "Records your no."))
    if row.get("changes_code"):
        why += " It changes code, so it needs your tap on the Factory screen."
    return {"what": what, "why": why, "approve": yes, "not_now": NOT_NOW, "reject": no}


def item_text(row: dict) -> str:
    e = item(row)
    return (f"What it is: {e['what']} Why it needs you: {e['why']} Approve: {e['approve']} {e['not_now']} "
            f"Reject: {e['reject']}")
