# Factory Switchboard — build progress

Spec: `EMPIRE_COMMAND\specpacks\SPECPACK_FACTORY_SWITCHBOARD.md` (decided Nov 30, 2026; target Jan 18, 2027).
On "continue": read this file, then pick up at the first unchecked part.

## Parts
- [x] Part 0 — spec written
- [x] Part 1 — switchboard core: config, Postgres + migrations, append-only activity log, switches, owner sign-in, signatures
- [x] Part 2 — intake, approvals (Postgres), alerts to Brea (outbox), Brea decisions (voice read-back + tap)
- [x] Part 3 — support cases + DRAFT playbook, benches (cap 3, queue, shelf), artifact check, review room, architect, projects, marketing
- [x] Part 4 — agent link, launchers, vault, file room; aurora_agent\ (agent.py, bench_runner.py, rooms.py, collect.py)
- [x] Part 5 — front end: static/index.html + app.css + app.js + demo.js, 15 rooms incl. Review room
- [x] Part 6 — night_shift\ scripts (backup, cleanup report, watch, morning summary, register script NOT run)
- [x] Part 7 — notes (EMPIRE_COMMAND fd470da + e2f8b82), tests, local demo 22/22 on 127.0.0.1:8770 (stopped by PID)

## Log
- 2026-11-30: venvs made in switchboard\.venv and aurora_agent\.venv (pinned, same versions as Brea 3).
  No local Postgres install: tests use pgserver's bundled binaries on 127.0.0.1:8771 (demo: 8772).
- 2026-11-30: Parts 1-3 + switchboard side of 4 written; 114 tests pass (pytest, throwaway pg on 8771, cleaned).
  Fixed: pg_ctl start on Windows hung when given pipes (now writes to a file). activity.log param renamed to `about`.
  ENV_VARIABLES.md, tools/make_owner_hash.py, railway.toml written. Architect: anthropic==0.102.0, claude-opus-5-5,
  fallbacks via extra_body (not a named arg in 0.102.0).
- 2026-11-30: Part 4 aurora_agent written; 21 agent tests pass (fake Claude, no network). Avatar exe read from brea_config.ps1.
- 2026-11-30: Part 5 front end written. JS syntax OK; DEMO API smoke 14/14 in Node; 115 switchboard tests pass.
  No browser test (avatar live / GPU rule). '/' redirects to /static/index.html; CSP + no-framing headers.
- 2026-11-30: Part 6 tested on temp folders only: switch off = nothing; -IgnoreSwitchForTest refuses D:; copy keeps
  backup-only files; incremental update; .venv skipped; cleanup report/watch/summary written; register = dry run only.
  D:\BreaBackup untouched (holds _healthcheck + DRIVE_ID.json from Nov 21, not ours).
- 2026-11-30: Part 7 done. Tests: switchboard 115 passed, aurora_agent 21 passed, DEMO API smoke 14/14, local E2E 22/22.
  Demo stopped by PID; no leftover Postgres / temp folders; 8765 viewer untouched.

## What's left (not done by the build, on purpose or for later)
- Deploy on Railway, set variables, make the agent key, turn switches on (Dee, Move Day).
- Register the night shift (Dee runs register_night_shift.ps1 -Apply). First real backup to D: then.
- Other lanes build their notes (BOSS_REBUILD, BREA_EXECUTIVE_SITE, BREA3), each behind a switch OFF.
- Front end has had no in-browser test (avatar live / GPU rule): Dee's first look is the first real test.
- Safe-fix playbook and the avatar restart rule are DRAFTS waiting for Dee's review.
- 2026-12-01 (Dee's decisions): ONE backup = the avatar lane's health\brea_backup.ps1; night_shift\backup.ps1 RETIRED
  (refuses, exit 9); new night_shift\backup_report.ps1 reads its log read-only. Avatar levers (Start/Stop/Restart Brea,
  SHA-256 pins in migration 0002, approval + tap, restart once per 15 min, plain-word exit codes + watchdog.log lines).
  Kill-by-name ban widened. Alert levels urgent/needs_you/fyi + daily summary for Brea's briefings (ALERTS_TO_BREA OFF).
  Tests: switchboard 130, agent 45, demo-logic 14 + 5. "BREA Factory Startup" disable refused (needs Administrator).
- 2026-12-01 (Dee's fix list): tubes re-traced (code only inside clear glass); no native drop-downs; free-text job names;
  picked work areas + New project folders + archive with approval; same-area warning; client lane removed from
  switchboard\ and aurora_agent\; Claude Code sessions moved to the Workshop Shelf; bigger Danielle's Desktop; brass
  plates and desk signs instead of floating tags; Brea's bubble + chat (ARCHITECT OFF) + brea_persona.md. All switches OFF.
  Screens: switchboard\screens\ (72 pictures, CPU-only headless Chromium; supersedes "no in-browser test" above).
  Marketing: the doors will open into a real marketing room later. The reserved spots stay as data only.
  Tests: switchboard 158, agent 62, demo-logic 14 + 5 + 14, end-to-end 30/30, panel checks 27/27.
- 2026-12-02 (Dee): Launcher Room shows only Start / Stop / Restart Brea, three Spare panels and the banned Start_Factory.
  restart_brea3/boss/factory/ngrok are off the wall (launchers.RETIRED, refused). Tests: 159 switchboard.
- 2026-12-05 (Dee): Marketing wing engine, Tuesday slice (demo for Kirk, Dec 8). Design: MARKETING_WING_DESIGN.html.
  app/marketing.py + marketing_content.py + migration 0004 + static/marketing.js. Behind MARKETING (OFF) and the new
  MARKETING_BUFFER (OFF; sending isn't built, so nothing ever leaves). One brand (The BOSS), a fixed week of 7 (no AI, $0),
  7 PM Toronto. Videos used WHOLE, read in place, pinned by SHA-256 (V1 Meet Brea social, V4 idle loop); 3 labelled
  placeholders that can never be approved; 4:5 cards from tools/make_marketing_cards.py. Live list drafted from MASTER_LIST
  "At launch": nothing counts as live until Dee ticks it. The database refuses "scheduled" without a screen approval of the
  exact fingerprint; versions/decisions frozen; Brea can never approve. Heads-up through alerts.emit (ALERTS_TO_BREA OFF =
  labelled DEMO message). Signed Brea door /brea/v1/marketing/decisions (Skip / Send changes only).
  Tests: 184 switchboard (25 new), 62 agent, demo-logic 15 + 5 + 14, end-to-end 39/39, panel 27/27, rooms 41/41,
  real-user browser run 21/21 (headless Edge, GPU off, so H.264 plays). Pictures: screens\marketing_wing\.
- 2026-12-05 (Dee, later): the live list alone decides "Coming soon": ticked = live, unticked = a post that mentions it
  must say "Coming soon" or it can't be approved (checked again at every approval). No feature is named as coming soon in
  captions, code or tests; versions no longer carry a hand-written coming_soon list. Every launch line starts ticked;
  Dee expects the morning briefing, contractors and equipment rental at launch, so they're launch lines here (MASTER_LIST
  not edited; note for BOSS_REBUILD in EMPIRE_COMMAND\handoffs). Monday's caption has no "coming soon" now. The studio
  top bar has a "Live list · n of n ticked" chip so the list is always reachable. Tests: 186 switchboard, 62 agent,
  demo-logic 15 + 5 + 14, end-to-end 41/41, panel 27/27, rooms 41/41, real-user browser run 22/22.

## FULL BUILD (Dee, Dec 13: "safe to go"). On "continue": resume at the first unchecked stage.
- [x] Stage 0 — online, every switch OFF (Dec 13)
- [x] Stage 1 — Brea's brain: talk (typing + push-to-talk voice), persona, $40 cap, idea pad, one Review room inbox, signed doors (Dec 13)
- [x] Stage 2 — status board, command room, calendar, nudges, Brea 3 summary/dates (prepared, not sent) (Dec 13)
- [x] Stage 3 — marketing: Brea writes the week; Buffer sending built, MARKETING_BUFFER OFF (Dec 13)
- [x] Stage 4 — design room (Dec 13)
- [x] Stage 5 — support (Dec 13)
- [x] Stage 6 — plug-ins on Factory branches only (brea3, boss-rebuild, Brea Executive site local branch) + handoff notes (Dec 13)
- [x] FINAL — deploy, STATUS.md, DECISION_LOG, FACTORY_CONTINUE_HERE.md (Dec 13; EMPIRE_COMMAND 00fadfd)

### Stage 0 log (Dec 13)
- EXPECTED_ARTIFACT: https://switchboard-production-e46d05fc.up.railway.app/health -> {"ok":true}. VERIFIED.
- Deployed with `railway up switchboard --path-as-root` to project BREA FACTORY / production / switchboard (no GitHub
  auto-deploy: deploys happen only when a session runs it; simplest and safest choice). Added `railpack.json` (Railpack
  didn't take the start command from railway.toml; same command) and `.railwayignore` (screens, tube_previews, tests).
- Migrations 0001-0004 ran at start-up. /health 200, / 302 -> /static/index.html 200, wrong password -> 401
  ("That's not it."), so OWNER_PASSWORD_HASH + SESSION_SECRET are loaded. Dee's own sign-in: hers to try.
- Agent: aurora_agent\agent_config.json written (address only), started detached with pythonw -I agent.py (outbound
  only, no ports). Log "link: connected"; server "WebSocket /agent [accepted]"; switches_seen.json = 13 switches, all OFF.
- Brand file line 195 reworded (named the client business; the no-client-name test failed). Tests: switchboard 186
  passed, agent 62 passed.

### Stage 1 log (Dec 13)
- EXPECTED_ARTIFACT: app/brea.py (+ voice.py, ideas.py, inbox.py, doors.py, migration 0005, static/voice.js). VERIFIED by
  tests/test_stage1_brain.py (12) and a headless DEMO click-through (office, full-page chat, Review room, item sheet;
  desktop + phone; no page errors).
- Brain: Sonnet 5.5 everyday; Opus 5.5 when Dee says "think it through properly" (she says she's switching; "back to
  normal" returns). Persona cached (prompt caching). Short summary = the daily summary (+ the board in Stage 2).
  Read-only tools: read_activity, read_file (file room + deny list, FILE_ROOM must be on), search_ideas. Only write
  tool: send_to_review_room. Words never logged.
- Cap: architect_monthly_cap_usd set to $40 by migration 0005 (only while still the $0 default and never set by Dee);
  support_reserve_usd $10. Dee's talk stops at cap - reserve ($30); one heads-up at 80% of that ($24). DESIGN-SILENT
  CHOICE: the design's "$32 of $40" warning could never fire if talk stops at $30, so the warning is at 80% of what
  talk may spend. Spend split by kind (talk/deep/listen/voice/plan/support) in spend_by_kind.
- Voice (BREA_VOICE + ARCHITECT): push-to-talk relayed to Deepgram Flux like Brea 3 (keys stay on the server); she
  answers one sentence at a time through Fish s2.1-pro, each sentence shown as it's spoken. CSP adds media-src blob:.
  Websocket needs Dee's session cookie AND a same-origin page.
- Personas: brea_persona.md rewritten (same Brea as Brea 3, swearing rules, Review room, reporting center);
  brea_support_persona.md for customers (polished, no swearing, never "Danny"). A test proves they never mix.
- Idea pad behind STATUS_BOARD (design Part C row 1): typed or phone dictation, instant, searchable, copy, hand to Brea.
- ONE inbox: the Approval desk room is gone; the Review room shows approvals + finished jobs (/api/review, REVIEW).
  Links /r/a<id> and /r/j<id> open one exact item (after sign-in too). Brea 3 alerts now link to /r/a<id>.
- Doors: /doors/v1/<lane>/items, per-lane secret (DOOR_SECRET_<LANE>, set on Railway by a script, never shown) +
  per-lane allow-list; answers back signed to DOOR_ANSWER_URL_<LANE>, retried 1→60 min, up to 10 tries; nothing sent
  while that lane's switch is off. Switches DOOR_BREA3 / DOOR_BOSS_REBUILD / DOOR_BREA_EXECUTIVE born OFF.
- Tests: switchboard 198 passed (12 new; architect/bubble tests updated for the $40 cap), agent 62.

### Stage 2 log (Dec 13)
- EXPECTED_ARTIFACT: aurora_agent/board.py + switchboard/app/board.py + static/board.js + migration 0006. VERIFIED by
  aurora_agent/tests/test_board.py (4: every fake key shape hidden, map/bars/dates/notes, deny list, chats in Claude's
  own words) and tests/test_stage2_board.py (7), plus a headless DEMO click-through (status/command/calendar/item;
  desktop + phone; no page errors). A real read-only run on the Desktop: 9 lanes in 0.4 s; BOSS 3 of 12 proven, 7 live
  waiting; Brea 3 65 of 189, last updated 2026-11-23 (stale); Factory 0 proven of 16 lines; 64 dated items.
- Agent: reads only while STATUS_BOARD is on, every 15 minutes or on Refresh (frame board_refresh). Lanes, folders and
  checklists come from EMPIRE_MAP.md ("**Checklist:**" lines). Key shapes hidden before sending; the long-run rule
  hides 32+ character runs that mix lower case, upper case and digits (so NOTE_FOR_…_2026-12-13 names survive).
  Chats are tied to a lane by name (most chats are named "system32-…", so they show as "not tied to a lane").
- The RUNNING agent still has the old code: it needs one restart to start reading lanes (Dee's "safe to restart?").
- Switchboard: one switch STATUS_BOARD for the board, Command room, calendar, nudges and idea pad (DESIGN-SILENT:
  no separate COMMAND_ROOM switch). Readings cleaned again on arrival; the one before kept ("newly proven").
  Calendar: month + week, coloured by lane; on track / done / behind; one tap = tomorrow / +3 days / next week / a
  picked date / done, each logged (the lane's own file isn't changed). Nudges: 2 days before, the morning of (7 AM
  Toronto), once if late; for Dee-owned items, key dates and go-live steps only (DESIGN-SILENT: lane-owned dates show
  but don't nudge). Brea's short summary now includes the board's lines and the next 7 days of dates.
- For Brea 3: status.summary + calendar.dates are PREPARED and queued only with STATUS_BOARD + ALERTS_TO_BREA on, only
  when changed, at most every 15 min. Nothing leaves while ALERTS_TO_BREA is off.
- Pages: top-bar "Board" button; Dee's desk "Calendar"; links /#status, /#command, /#calendar; List view entries.
- Tests: switchboard 205, agent 66.

### Stage 3 log (Dec 13)
- EXPECTED_ARTIFACT: app/marketing_brea.py + app/buffer.py + migration 0007. VERIFIED by tests/test_stage3_marketing.py (7)
  and the 27 existing marketing tests (one updated: the weekly heads-up is ONE alert, not two).
- Brea writes 7 posts (Sonnet, one call, the CONFIRMED BOSS section of the brand file only, cached) when Dee taps
  "Draft the week" with ARCHITECT on, and by herself on Tuesdays from 10 AM Toronto (ONE automatic try per week; a
  refused week is never retried in a loop). With ARCHITECT off, the button still makes the fixed week ($0).
  Checked by code: blocked names, live list / "Coming soon", lengths, the launch line for each post's own date
  (Launching January 18 → N days to go → Tomorrow → "Now open. Your first 30 days are free at theboss-app.com.", or
  "Now open at theboss-app.com" if setting mkt_launch_offer_on is false), never-say-before-launch phrases, every price
  with CAD/USD, one mood tag each, at most 2 dark posts. One fix-up try, then nothing saved.
  Videos: whole V1/V4 where they fit; otherwise a labelled placeholder (never approvable); the clip idea is kept.
  "Send changes" on Brea's posts: she rewrites that one post from Dee's note (checked the same way).
- Heads-up: ONE Review room item per week (subject marketing_week) with "Open the post preview"; approving it only
  says Dee has seen the week. Brea 3 gets marketing.review_ready (link /r/a<id>) only with ALERTS_TO_BREA on.
- Buffer (MARKETING_BUFFER, OFF): Buffer's GraphQL API (api.buffer.com, createPost, Bearer key), at each approved
  post's own time (7 PM Toronto). Re-checks media, the live list and (Brea's posts) TODAY's launch wording first:
  anything off = held, with the reason. Retries, then failed after 5. Reported on the post, in the log, and to Brea 3.
  Media reach Buffer through short-lived signed links /m/<sha>. NOT CONFIRMED from Buffer's docs: the asset and
  Instagram-metadata shapes (marked in buffer.py) - check when Dee connects Buffer.
- KNOWN GAP: on Railway the Brea VIDEOS aren't on the server (they live on the Aurora), so video posts can't be approved
  or sent from the Railway Factory; picture posts can. Moving the approved videos to the server is a later step.
- Tests: switchboard 212 (7 new), agent 66.

### Stage 4 log (Dec 13)
- EXPECTED_ARTIFACT: static/rooms/design.webp in the rooms (k "design") + app/design_room.py + migration 0008 (DESIGN_ROOM,
  born OFF). VERIFIED by tests/test_stage4_design.py (2) and a headless DEMO screenshot (desktop + phone, no errors).
- Tap spots at the design's own positions: five wall screens = website designs and mock-ups (dark glass); checklist
  panel = the Status board (dark glass); drafting table = specs (engraved); lectern = the idea pad (engraved); the
  door plate is the painting's own engraved "Design room" (not a button, nothing added).
- Reading goes through the agent's file room (FILE_ROOM must be on too; it says so plainly if not), deny list twice:
  each lane's specs\*.md|html; each project's pages and pictures; each lane's own files named *design* / *mock*.

### Stage 5 log (Dec 13)
- EXPECTED_ARTIFACT: app/support_chat.py + app/watchdog.py + app/notify.py + static/support.html + migration 0009.
  VERIFIED by tests/test_stage5_support.py (10).
- Support chat (SUPPORT_CHAT + SUPPORT): Sonnet, the SUPPORT persona only (a test proves no "Danny", no Dee persona,
  no other business), one business's case, messages, help-library matches and its app's open problems. Tools:
  write_case, already_known (joins a problem; they hear when it's fixed), request_fix (a bench job that waits for
  approval in the Review room; flagged NEEDS YOU if no bench can take it). Playbook fixes stay refused (DRAFT).
  Support may use the whole cap (the $10 reserve); past it: no model, the case is written, Dee gets NEEDS YOU.
- Ways in: the Factory's own page /support/ (one-time code to the contact on file only; same answer either way; hashed;
  10 min; 5 tries; rate-limited) and the plug-in's signed Support button /support/start (10-minute HMAC link).
  Contacts on file: Service bay → Support contacts. Email line (SUPPORT_EMAIL): /support/v1/email, signed.
- Watchdog (WATCHDOG; the design called it SUPPORT_WATCHDOG, the build prompt says WATCHDOG): /support/v1/watchdog,
  signed per app; route loses query and ids, message loses numbers, emails, phones and names. One problem = one
  case + ONE Review room item (code change, businesses hit kept current). 3+ businesses in an hour = URGENT.
  Approving a problem makes a bench job to investigate on a test copy (waits for its own approval). Mark fixed (Service
  bay → Problems) closes the case and posts a free "it's fixed" message to every customer who asked.
- Fallback (FALLBACK_ALERTS): urgent events Brea 3 hasn't accepted after 5 minutes go to Dee by text (Twilio) and email
  (Resend), once an hour per problem. DESIGN-SILENT CHOICE: Resend + Twilio, the simplest well-known senders.
- Secrets made on Railway by script (never shown): SUPPORT_SECRET_BOSS/_BREA3/_BREA_EXECUTIVE/_SITE, SUPPORT_EMAIL_SECRET.
- Tests: switchboard 224 (10 new), agent 66.

### Stage 6 log (Dec 13)
- EXPECTED_ARTIFACT: three Factory branches + three handoff notes. VERIFIED: each branch's own plug-in tests (2 + 2 + 2,
  no database, --noconftest); Brea 3's app imports with the plug-in mounted; BOSS and site server files parse.
- Built in the Factory's OWN clones (scratchpad), never in a lane's working folder:
  - danielle572/brea3, branch factory/plugin-2026-12-13 = 973a407 (from main bd2bf07), PUSHED, not merged: one doorway
    /factory/v1/door, the card (factory-widget.js), briefing_lines / calendar_dates / send_decision, the support
    plug-in. Switches FACTORY_PLUGIN + FACTORY_SUPPORT (born OFF). SQL numbered at merge. Two mount lines in main.py.
  - danielle572/boss-rebuild, branch factory/support-plugin-2026-12-13 = 7c76573 (from main 92486fa), PUSHED, not
    merged (Railway deploys only from main). Flask blueprint + _factory_support_who() in app.py. FACTORY_SUPPORT env,
    absent = OFF.
  - BREA_EXECUTIVE_SITE (no remote): LOCAL branch factory/support-plugin-2026-12-13 = 3ddbaca (from master 9cde5cb),
    added by git fetch from the Factory's clone; the site's working folder and master untouched. aiohttp install().
- ONE support plug-in everywhere: the same factory_support.py core (stdlib only) + factory-support.js (Support button +
  watchdog: errors, 5xx/no-answer requests, pages over 5 s; ids/numbers/emails stripped; at most once a minute per
  error; dropped if the Factory can't be reached) + a thin adapter per framework (FastAPI / Flask / aiohttp).
- Handoff notes (each with a Received line): NOTE_FOR_BREA3_FROM_FACTORY_PLUGIN_BRANCH_2026-12-13.md,
  NOTE_FOR_BOSS_REBUILD_FROM_FACTORY_SUPPORT_PLUGIN_2026-12-13.md, NOTE_FOR_BREA_EXECUTIVE_SITE_FROM_FACTORY_SUPPORT_PLUGIN_2026-12-13.md.

## OVERNIGHT BUILD (Dee, Dec 15). On "continue": resume at the first unchecked stage.
Rule: NEVER change a switch's state (Dee has turned some on). New switches born OFF. Deploys + one agent restart pre-approved.
Switch states BEFORE (agent's switches_seen.json, read right before the first deploy, 2026-12-15 02:2x): ON = ARCHITECT, BREA_VOICE, DESIGN_ROOM, MARKETING, REVIEW; the other 18 OFF.
- Stage A deployed 02:23: health 200, sign-in 401 "That's not it." for a wrong password, /support/ 200; switches AFTER identical.
- [x] Stage A — Brea says when something is off / not connected yet (Dec 15)
- [x] Stage B — video posts from the online Factory (media volume, agent uploads pinned whole files by SHA-256) (Dec 15)
- [x] Stage C — checklist drafts for the 5 lanes without one + one Review room item (Dec 15; the item appears on the next agent restart, see log)
- [x] Stage D — CONNECT_BUFFER_CHECKLIST.html (Dec 15)
- [ ] FINAL — STATUS.md, DECISION_LOG, FACTORY_CONTINUE_HERE.md, report

### Stage A log (Dec 15)
- EXPECTED_ARTIFACT: app/switch_talk.py. VERIFIED by tests/test_overnight_a_switch_talk.py (5).
- Her short summary now starts with every switch, ON and OFF, in Dee's words, and a NOT CONNECTED YET line for each
  part that needs a plug-in or outside account: watchdog (no app report ever), support button (no customer through an
  app button ever), Buffer (BUFFER_ACCESS_TOKEN / BUFFER_CHANNEL_ID not set; names only), Brea 3's doorway (no signed
  item through it ever). "Connected" only on real evidence.
- Guard in code, not only in her persona: if Dee asks about something off / not connected and the reply doesn't say
  so, a plain line goes FIRST ("The watchdog ...: that's switched off, so it isn't doing anything right now. No news
  from it isn't an all-clear."). Test: a fake "Nothing to report from the watchdog" with WATCHDOG off → "switched off".
- Persona: one new Honesty line. Support chat untouched (it never reads this summary).
- Tests: switchboard 229, agent 67.

### Stage B log (Dec 15)
- EXPECTED_ARTIFACT: app/media_store.py + aurora_agent/media_upload.py + migration 0010_media.sql + Railway volume
  "switchboard-volume" at /data (MEDIA_DIR=/data/media, not a secret). VERIFIED by tests/test_overnight_b_media.py (6)
  and aurora_agent/tests/test_media_upload.py (3).
- The Factory asks the agent (frame media_want) for each PINNED video a saved post version uses and can't find yet;
  only while MARKETING is on (Dee's switch) and a media volume is set; one at a time; again after 10 min without an
  answer, after 1 hour if refused. DESIGN-SILENT CHOICE: no new switch; it is part of MARKETING.
- The agent sends a file only if: MARKETING on; inside its allowed video folders (media_roots, default
  C:\BREA_UNREAL\expr_test); .mp4/.mov/.m4v; and its SHA-256 is exactly the pin. Whole file, 1 MB pieces, never
  changed. Otherwise it answers refused (changed / missing / not_allowed / too_big) and logs one line.
- The Factory writes pieces in order to a .part file and keeps it ONLY if the whole file's SHA-256 and size match;
  anything else is deleted. Never asked = never accepted. A dropped link throws the half file away.
- Preview plays from the volume (/api/marketing/media/<sha>, Range requests answer 206). Approve and Buffer
  (MARKETING_BUFFER still OFF) use the same check; a copy that stops matching = HELD with the reason, never sent.
- Old wording kept for a file changed on the same machine ("has changed since it was pinned").
- Tests: switchboard 235, agent 70.
- Deployed 02:39 (volume "switchboard-volume" at /data, MEDIA_DIR=/data/media): health 200, sign-in 401 for a wrong
  password; switches BEFORE and AFTER identical (ON = ARCHITECT, BREA_VOICE, DESIGN_ROOM, MARKETING, REVIEW).
- Agent restarted 02:41 (pre-approved): HOST_OFF → link closed cleanly → old PIDs 42428/46280 ended by PID → HOST_OFF
  removed → started hidden (PID 72156 → 57116), link connected. Pinned V1 + V4 on the Aurora still match their pins.
- NOT YET SEEN LIVE: no "media:" line in 2.5 min, i.e. no saved post version uses a video yet (the Factory asks only
  for videos a saved version points to). The first upload happens when a week with the reel is drafted.

### Stage C log (Dec 15)
- EXPECTED_ARTIFACT: EMPIRE_COMMAND\checklists\{CUSTOMER_LANE,BREA_EXECUTIVE,AVATAR,MARKETING,WEBSITE_DESIGN}_CHECKLIST_DRAFT.md
  (EMPIRE_COMMAND 52d1a9e) + app/checklist_review.py + aurora_agent/checklist_drafts.py. VERIFIED by
  tests/test_overnight_c_checklists.py (3), aurora_agent tests/test_checklist_drafts.py (1) and test_board.py (drafts never
  count), and a read-only dry run of the agent's reader on the real folder (5 drafts found).
- Drafted read-only from each lane's own specs, status, handoffs and git log; no lane file touched. Lines: `[ ]` specced,
  `[x] **built**`, `[x] **proven live**` (only where Dee's own click-through is recorded; when unsure, built). Counts:
  customer 8/15/3, Brea Executive 7/20/0, avatar 7/12/7, marketing 7/17/0, website design 4/3/0 (specced/built/proven).
  Dates kept out of open lines (so they don't land on the calendar once approved). Each draft ends with questions.
- Status board: drafts NEVER count, even if a map line names one (board.is_draft; test). The map's Checklist lines were
  not changed.
- Review room: DESIGN-SILENT CHOICE: the online Factory can't read the Aurora's files, so the agent sends the drafts'
  text (read-only, REVIEW on only, once per link + every 15 min) and the Factory keeps ONE item, "5 checklist drafts to
  review", showing each draft in full (tap to open; "Open in the file room" when FILE_ROOM is on). Updated in place if
  the drafts change; a decided set never comes back.
- NOT YET LIVE: the agent code that sends the drafts needs one more agent restart. Tonight's pre-approved restart was
  used in Stage B, so it waits for Dee's "safe to restart?". The item appears within seconds of that restart.
- Tests: switchboard 238, agent 72.

### Stage D log (Dec 15)
- EXPECTED_ARTIFACT: switchboard/CONNECT_BUFFER_CHECKLIST.html. VERIFIED: clicked through all 9 steps in a headless
  browser at phone size (390x844), no page errors; screenshot checked.
- One step at a time (Next / Back, remembers where Dee is): Buffer account (free is enough: 1 API key, 600 requests/day)
  → @theboss.app is a Business account → connect it in Buffer → API key at publish.buffer.com/settings/api → paste into
  Railway as BUFFER_ACCESS_TOKEN (names only; never in chat) → Claude Code finds the channel (GetOrganizations,
  GetChannels; key never printed) and sets BUFFER_CHANNEL_ID → one fix (below) → ONE test post as a DRAFT
  (saveToDraft, never published), Dee checks it in Buffer, then deletePost. Real posts only after Dee turns
  MARKETING_BUFFER on herself.
- FOUND while reading Buffer's docs (developers.buffer.com, Dec 15): media is attached by an UPLOADED asset's id, not a
  url. The Stage 3 sender sends {image|video: {url}}, so it is expected to be refused. Marked in app/buffer.py and as
  step 7 of the guide: fix before the test post. Nothing can send meanwhile (MARKETING_BUFFER OFF).
- Unconfirmed, marked on the page: the upload step's exact shape, reels straight from the API, a linked Facebook Page,
  Instagram's own video limits, Buffer's menu names.
- Tests unchanged: switchboard 238, agent 72.

## After the overnight build (Dec 15–16)
- [x] Agent restarted Dec 15 19:35 (Dee: "safe to restart"); Review room item "5 checklist drafts to review" created on
  Railway (pending); switches unchanged. Agent log: V1 and V4 uploaded whole to the media volume Dec 15 10:00.
- [ ] **LATER STEP: re-pin the marketing videos to Brea's new look.** Dee (Dec 15): every Brea video is re-rendered with
  her current look by the avatar lane (`EMPIRE_COMMAND\handoffs\NOTE_FOR_AVATAR_FROM_MASTER_NEW_LOOK_2026-12-15.md`).
  When the avatar lane's note says the new takes of V1 (Meet Brea social, 76.4 s, tall 1080x1920, sound) and V4 (idle
  loop, 45.3 s, tall, no sound) have landed: update `app/marketing_content.py` VIDEOS (path, sha256, bytes, w, h,
  seconds) to the new files, add the new folder to the agent's `media_roots` if it is outside `C:\BREA_UNREAL\expr_test`,
  run the tests, deploy, and let the agent upload the new copies (fingerprint-checked). Until then, posts use the old-look files
  (their pins still match). Not started.

## Buffer upload fix (Dee, Dec 17; OK given after the plan)
- [x] **built** · Pictures and videos are uploaded to Buffer FIRST (Buffer's upload service, tus: one request up to
  100 MB, 48 MB pieces above that; image 10 MB / video 1 GB limits), right after the bytes are checked against the
  approved fingerprint; the post then attaches them by that upload's id (`{image|video: {id}}`), never a link.
- [x] **built** · Each file is uploaded once (migration 0011 `buffer_assets`, by SHA-256); retries reuse the id.
- [x] **built** · Plain reasons: no permission to upload (assets:write), wrong type, too big, can't read = held;
  busy (429) or Buffer down = tried again later.
- [x] **built** · `tools/buffer_connect.py` (runs on the online Factory; never prints the key): `ids` (step 6),
  `draft-test` (step 8: one approved post as a DRAFT, MARKETING_BUFFER may stay OFF; a reel first), `delete`.
- [x] **built** · New variable name `BUFFER_ORGANIZATION_ID`; CONNECT_BUFFER_CHECKLIST.html steps 6-8 updated.
- [ ] specced · Proved by the draft test with Dee: key may upload, reel accepted, delete works.
- Tests: switchboard 245 (stand-in Buffer only, no network), agent 72 (unchanged).

## Brea sees what Dee sees (Dee, Dec 17) · switch BREA_SEES_ALL (born OFF)
Found: Brea's tools were read_activity, read_file (file room), search_ideas, send_to_review_room. The Review room's
full content (e.g. item 2's 5 drafts) is online in `approvals.details`, but no tool read it, so she saw only the
activity log line.
- [x] **built** · `app/brea_sight.py`: read_review_room (waiting / past / all), read_review_item (full content and
  attachments; over 24,000 characters = an outline with counts and the questions, then part=N in full),
  read_status_board, read_calendar, read_switches (names + on/off only), read_marketing_queue, note_gap. Each follows
  the switch of the screen it mirrors (REVIEW, STATUS_BOARD, MARKETING). Checklist text stays on the Aurora and is read
  through the file room (FILE_ROOM, deny list).
- [x] **built** · Read-only: no tool approves, rejects, changes a switch, a date or a post.
- [x] **built** · "Ask Brea about this" on every Review room item (ARCHITECT + BREA_SEES_ALL on): opens Brea with
  that item loaded.
- [x] **built** · Can't see = "CAN'T SEE: what. Why: …" (no guessing) + "Brea's gaps" list (migration 0012
  `brea_gaps`, `/api/brea/gaps`, a button in Brea's panel). File-room failures go on it too.
- [x] **built** · Never for customers: support_chat.py keeps its own tools and persona (tested).
- Tests: switchboard 253 (stand-ins only), agent 72 (unchanged).

## Brea knows everything (Dee, Dec 17) · all behind BREA_SEES_ALL (no new switch)
- [x] **built** · `app/brea_explain.py`: plain English for EVERY switch (what turning it on does, what it needs first,
  safe now? from the real records, setting NAMES only) and every kind of Review room item (what it is, why it needs
  Dee, what Approve / Not now / Reject change). Shown on the Review room item ("In plain English"), in the "Turn X on?"
  dialog, and to Brea (explain_switch, read_review_room / read_review_item).
- [x] **built** · `app/brea_knows.py`: "what Brea already knows", built by code ($0, at most 9,000 characters) from the
  status board, Review room, switches and, through the file room, EMPIRE_MAP.md, MASTER_CHAT_CATCHUP.md, the decision
  log and FACTORY_CONTINUE_HERE.md (files it can't read are named, never guessed). Loaded (cached) at the start of every
  chat. Rebuilt when missing, over 6 hours old, nightly after 3 AM Toronto, within an hour of a new board reading,
  5 minutes after a new Review room item, or on "Rebuild it now" (Brea's panel, "What Brea knows"). Migration 0013.
- [x] **built** · New read tools: read_overnight, list_files (file room), read_file find= (one topic of a big file),
  describe_design (a saved text description per design room picture, made once per fingerprint, inside the cap).
  Status board reading now includes recent commits and lane chats.
- [x] **built** · Brea knows the screen and panel Dee has open; "Ask Brea" button in the top bar on every screen
  (ARCHITECT on) plus "Ask Brea about this" on every Review room item.
- [x] **built** · Every message to Brea 3 carries `explain` (what / why / choices) while BREA_SEES_ALL is on.
- [x] **built** · Signed read-only door for Brea 3: `POST /brea/v1/item` (BREA3_TO_FACTORY_SECRET; needs ALERTS_TO_BREA
  + BREA_SEES_ALL), one Review room item in full.
- [x] **built** · Brea 3 side on a Factory branch, NOT merged: brea3 `factory/explain-item-2026-12-17` (`6fffb25`),
  tool `factory_item`; 13 Brea 3 tests pass. Merge = a Review room item for Dee's tap; then the Brea 3 lane merges and
  copies FACTORY_DECISION_SECRET Railway-to-Railway.
- Tests: switchboard 266 (stand-ins only, Dee's 5 questions included), agent 72 (unchanged).

## Keys and connections (Dee, Dec 19: outside keys go into the app, never Railway) · switch KEYS_ROOM (born OFF)
- [x] **built** · `app/keys_room.py` + migration 0015: paste an outside key once; sealed straight away (AES-256-GCM,
  the slot's name bound in; the lock key KEYS_MASTER_KEY is the Factory's own internal setting, set service to service);
  afterwards only "Connected" and when. No route, log or Brea tool ever returns a value.
- [x] **built** · A PIN set once (6 to 12 digits, scrypt fingerprint only) for every add, replace or remove; 5 wrong =
  changes locked 15 minutes; every try logged by slot name only.
- [x] **built** · Opens from the bottom of Switches. The Buffer sender and `tools/buffer_connect.py` read from it first
  (the old Railway name still works meanwhile); `ids --save` stores the @theboss.app channel and organization ids.
- [x] **built** · CONNECT_BUFFER_CHECKLIST.html steps 5-6 now use Keys and connections.
- Tests: switchboard 272, agent 72.

## Done notes (Dee, Dec 19) · NEXT, after Buffer is finished · plan first, then built with its switch off
- [ ] specced · Every lane's terminal ends its work with a short note in EMPIRE_COMMAND\done: which lane, what finished,
  whether it needs Dee, where the report is. The rule goes into EMPIRE_MAP so every lane follows it.
- [ ] specced · The Factory picks up new notes (through the Aurora agent, read-only) and Brea 3 tells Dee in plain
  words, e.g. "The avatar renders are done, and the report's ready for Master Chat."
- [ ] specced · A "Waiting for Master Chat" list with one button that bundles the reports into one block to copy.
- [ ] specced · The Factory watches for the avatar lane's new-look renders finishing.
