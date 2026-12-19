# Factory Switchboard — variables Dee sets (NAMES ONLY)

No values are in this repo, and none were created by the build. Set these on Railway (switchboard service) when it's
time to go live. Each line says what it's for and how to make it.

## Switchboard (Railway service)

| Name | What it's for | How Dee makes it |
|---|---|---|
| `DATABASE_URL` | The switchboard's own Postgres | Railway adds it when a Postgres is attached to the service |
| `SESSION_SECRET` | Signs Dee's sign-in cookie | Any long random string (Railway's "generate" button) |
| `OWNER_PASSWORD_HASH` | Dee's sign-in password, stored as a scrypt hash only | Run `python tools\make_owner_hash.py` on the Aurora; paste the one line it prints |
| `AGENT_KEY_SHA256` | The Aurora agent's key, as its SHA-256 only (unset = every agent refused) | Run `python aurora_agent\agent.py --make-key` on the Aurora; paste the hash line |
| `INTAKE_SECRET_BOSS_HQ` | Signs lead copies from The BOSS | Random string; the same value goes into BOSS_REBUILD's `FACTORY_INTAKE_SECRET` |
| `INTAKE_SECRET_BOSS_HQ_PREVIOUS` | Optional, only during a key change | The old value |
| `INTAKE_SECRET_BREA_HQ` | Signs lead copies from askbrea.com | Random string; the same value goes into BREA_EXECUTIVE_SITE's `FACTORY_INTAKE_SECRET` |
| `INTAKE_SECRET_BREA_HQ_PREVIOUS` | Optional, only during a key change | The old value |
| `BREA3_ALERT_URL` | Where alerts go: Brea 3's new factory door | The URL from the Brea 3 lane (see its note) |
| `FACTORY_TO_BREA3_SECRET` | Signs alerts to Brea 3 | Random string; the same value goes into Brea 3's `FACTORY_DOOR_SECRET` |
| `FACTORY_TO_BREA3_SECRET_PREVIOUS` | Optional, during a key change | The old value |
| `BREA3_TO_FACTORY_SECRET` | Checks Dee's decisions coming back from Brea 3 | Random string; the same value goes into Brea 3's `FACTORY_DECISION_SECRET` |
| `BREA3_TO_FACTORY_SECRET_PREVIOUS` | Optional, during a key change | The old value |
| `ANTHROPIC_API_KEY` | Brea's brain + the planning desk (switch ARCHITECT; one monthly cap, $40 with $10 kept for support) | Anthropic console (Dee) |
| `DEEPGRAM_API_KEY` | Brea hears Dee (push-to-talk, Deepgram Flux; switch BREA_VOICE) | Deepgram console (Dee; the same as Brea 3's) |
| `FISH_API_KEY` | Brea's voice (Fish s2.1-pro; switch BREA_VOICE) | Fish Audio (Dee; the same as Brea 3's) |
| `FISH_REFERENCE_ID` | Which voice: Brea's private cloned voice | Fish Audio (Dee; the same as Brea 3's) |
| `DOOR_SECRET_BREA3` / `DOOR_SECRET_BOSS_REBUILD` / `DOOR_SECRET_BREA_EXECUTIVE` | Signs items each lane sends into the Review room, and the answers back (switches DOOR_*) | Made by Claude Code on Railway (Dec 13 rule), never shown; copied Railway-to-Railway to that lane when its door goes on |
| `DOOR_SECRET_<LANE>_PREVIOUS` | Optional, during a key change | The old value |
| `SUPPORT_SECRET_BOSS` / `_BREA3` / `_BREA_EXECUTIVE` / `_SITE` | Signs each app's Support button link and its watchdog reports (switches SUPPORT_CHAT, WATCHDOG) | Made by Claude Code on Railway (Dec 13 rule), never shown; copied Railway-to-Railway into that app when its plug-in goes on |
| `SUPPORT_EMAIL_SECRET` | Signs support emails passed in by the mail service (switch SUPPORT_EMAIL) | Made by Claude Code on Railway; goes into the mail-forwarding setup when Dee picks one |
| `FALLBACK_EMAIL_API_KEY` / `FALLBACK_EMAIL_FROM` | Emails: support codes and replies, and urgent alerts when Brea 3 is down (Resend) | Resend (Dee) |
| `FALLBACK_SMS_API_KEY` / `FALLBACK_SMS_FROM` | Texts: support codes, and urgent alerts when Brea 3 is down (Twilio; the key is `<Account SID>:<Auth token>`) | Twilio (Dee) |
| `DEE_ALERT_PHONE` / `DEE_ALERT_EMAIL` | Where fallback alerts go (switch FALLBACK_ALERTS) | Dee |
| `BUFFER_ACCESS_TOKEN` | Posts approved posts to @theboss.app through Buffer (switch MARKETING_BUFFER) | Buffer settings → API key (Dee, when she connects Buffer) |
| `BUFFER_CHANNEL_ID` | Which Buffer channel: the @theboss.app Instagram | Buffer (Dee; Claude Code can look it up once the key is in) |
| `BUFFER_ORGANIZATION_ID` | Which Buffer organization: every file upload names it (Dec 17 upload fix) | Claude Code looks it up once the key is in (`tools/buffer_connect.py ids`); an ID, not a secret |
| `MEDIA_DIR` | Where whole pinned Brea videos uploaded by the Aurora agent are kept (Stage B, Dec 15). Not a secret. | `/data/media` on the Railway volume mounted at `/data` (Claude Code, Dec 15) |
| `DOOR_ANSWER_URL_BREA3` / `_BOSS_REBUILD` / `_BREA_EXECUTIVE` | Where Dee's answers go back to each lane (signed, retried) | That lane's address, from its plug-in (not a secret; Claude Code sets it) |
| `ENVIRONMENT` | `production` on Railway (secure cookies) | Type `production` |
| `PUBLIC_URL` | The switchboard's own address (for links in alerts) | e.g. `https://factory.<domain>` |

Start command on Railway: `uvicorn app.main:create_app --factory --host 0.0.0.0 --port $PORT`
(see `railway.toml`). Every switch starts OFF.

## Aurora agent (a file on the Aurora, not Railway)

`aurora_agent\agent_config.json` (copy of `agent_config.example.json`) holds the switchboard's `wss://…/agent` address
and the path of the key file. The key file itself (`aurora_agent\agent.key`) is made by `--make-key`, is never
committed (`*.key` is ignored) and is never printed.

## Other lanes (they set these in their own services; see their notes)

- BOSS_REBUILD: `FACTORY_INTAKE_URL`, `FACTORY_INTAKE_SECRET`
- BREA_EXECUTIVE_SITE: `FACTORY_INTAKE_URL`, `FACTORY_INTAKE_SECRET`
- BREA3: `FACTORY_DOOR_SECRET`, `FACTORY_DOOR_SECRET_PREVIOUS`, `FACTORY_DECISION_URL`, `FACTORY_DECISION_SECRET`
