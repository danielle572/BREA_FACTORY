# BRAND FILE

**Status (Factory Marketing wing, updated 2026-12-13 with Dee's answers):**
- **The BOSS: CONFIRMED by Dee (Dec 13)**, except the lines still marked **CONFIRM**.
- **Brea Executive: still a DRAFT.** It now follows the same look rules as The BOSS (Dee's points 2–5).
- No code reads this file yet. The confirmed lines move into the wing's own data when the wing is built.

How to read it:
- **CONFIRMED** means Dee settled it on Dec 13.
- **FOUND (source)** means read from that file or page. In The BOSS section, it's confirmed too unless the line says CONFIRM.
- **CONFIRM** means it's still open. Dee decides.

Order: The BOSS first, then Brea Executive.

---

## STILL OPEN (Dee decides each one)

1. **Other accounts** (Facebook, TikTok and so on), and the **final hashtag set**.
2. **Brea Executive** stays a draft. Its open items are in its own section:
   - the handle;
   - the launch words;
   - the "Draft" talk time and add-on prices;
   - where its feature list comes from;
   - its mood tags and posting slot.

Settled on Dec 13, and no longer open:
- what's live (all seven are launch features);
- the colours (each brand's own live site);
- the old light kit (it's the light look);
- reels against 4:5;
- the mood tags;
- what posts say after launch;
- The BOSS's billing currency (CAD);
- The BOSS's USD prices (CONFIRMED by Dee, Dec 13);
- the "Now open" line, tied to the live launch offer;
- the fonts (Tenor Sans, Blesta Script accent, DM Sans);
- the accent colours (six, for both brands);
- dark posts (true black `#000000` with the full metal gold).

---

## THE BOSS (CONFIRMED, Dec 13)

### Name, handle, website
- Name: **The BOSS** (Business Operations & Service Suite). FOUND (live site header; Grid 1).
- Instagram handle: **@theboss.app**, posted first. FOUND (`SOCIAL_LAUNCH\README.md`; `SOCIAL_ROOM_SPEC.md` Q1;
  `marketing_content.py`).
- Website: **theboss-app.com** (`https://www.theboss-app.com`). FOUND (`boss_settings.py` SITE_URL; live site).
- Other accounts (Facebook, TikTok and so on): CONFIRM.

### Look (CONFIRMED, Dee's points 2–5)
- **Logo:** `Desktop\BREA_BRANDING_KIT\The_Boss_Logo_OFFICIAL.png`. Shrink only; never redraw; no glow. Same logo everywhere.
- **Brea's gold signature:** `Desktop\BREA_BRANDING_KIT\Brea_Logo_Gold_OFFICIAL.png`, also `brand\brea-logo-gold.png` / `.webp`.
- **Colours: the exact colours from The BOSS's own live site.** These were read from the `:root` of www.theboss-app.com on
  Dec 13:

  | Use | Colour | Site variable |
  |---|---|---|
  | Night (the site's black) | `#06060A` | `--night` |
  | Night, second shade (**not used in posts**) | `#0D0E16` | `--night-2` |
  | Gold core | `#C6A258` | `--gold` |
  | Gold mid | `#DFC274` | `--gold-mid` |
  | Gold highlight | `#F0DA8D` | `--gold-hi` |
  | Gold spark | `#FDFCDB` | `--gold-spark` |
  | Deep gold | `#90682B` | `--gold-deep` |
  | Paper (white) | `#FFFFFF` | `--paper` |
  | Ink (text on light) | `#1B1A17` | `--ink` |
  | Muted text | `#6D685F` | `--muted` |
  | Hairline | `#ECE6DA` | `--line` |
  | Cream | `#FAF7F1` | `--cream` |

  - Gold is always the site's metal gradient: `#90682B → #C6A258 → #F0DA8D → #DFC274 → #C6A258 → #90682B`.
  - Never a new gold, and never brown.
- **Two looks:**
  - **LIGHT:** clean white (`#FFFFFF`, or cream `#FAF7F1`), ink text, with black and gold accents.
  - **DARK (CONFIRMED by Dee, Dec 13), both brands:** the deepest true black **`#000000`**, never charcoal or grey-black
    (`#0D0E16` and `#06060A` are not used in posts), with the shiniest gold: the full metal gradient
    **`#90682B → #C6A258 → #F0DA8D → #DFC274 → #C6A258 → #90682B`**.
  - The older light kit (`BREA_BRANDING_KIT\Brea_Branding_Instructions.md`) is **not retired**: it becomes the light look.
    Where its colour codes differ from the live site, the live site wins (point 2).
- **Feed mix:**
  - Most posts use the light look.
  - About **one dark post a week**, as a splash of contrast.
  - The look also fits the business type the post is talking to.
- **Accent colour per business type (CONFIRMED by Dee, Dec 13), both brands,** on top of the base look. The logo and fonts
  don't change. This replaces the earlier proposal.

  | Business type | Accent | Code |
  |---|---|---|
  | Lash, nails and beauty | Blush | `#C48B84` |
  | Spas | Sand | `#BDB4AA` |
  | Wellness | Sage | `#A3B18A` |
  | Contractors, rentals and barbershops | Stone | `#9C9792` (the script word on it in pale gold `#FDFCDB`) |
  | Medical clinics and med spas | Soft off-white | `#EAE7E3`, with fine gold lines |
  | General posts | Linen | `#D9D4CC` |

- **Fonts (CONFIRMED by Dee, Dec 13), both brands' posts:**
  - **Tenor Sans** for headings and text. **No Cinzel in posts.**
  - **Blesta Script** as an accent only: one or two words per post (e.g. "Meet Brea"), always in gold.
  - **DM Sans** for small print.
- **Formats:**
  - **Brea videos go out as tall reels (9:16).**
  - **Photo and card posts stay 4:5 (1080×1350).**
  - Words on a video stay **in the centre**, so they still look right cropped in the grid.
  - The 3:4 launch grid stays as posted.
- **Brea's look:** the final approved look (black stage, ponytail, gold earrings). No AI-made pictures of Brea or of
  people. Minimal text on pictures. FOUND (door spec §3b).

### Brea's voice
- **Personality first, features second.** Many posts are built around a joke or a real moment.
- **Mood tags (CONFIRMED):** one per post, mixed across the week:
  - **Funny**
  - **Hype**
  - **Real talk**
  - **How-to**
  - **Calm**
  - **Behind the scenes**

  These replace the earlier proposal (`playful`, `bubbly`, `cheeky`, `warm`, `confident`).
- Example tone: *"Your phone's buzzing at midnight? Relax, that's my job."* FOUND (the avatar clips note).
- The voice: "Warm and confident, for owners of service businesses. Your whole business, beautifully run." FOUND
  (`marketing_content.py`; door spec §3b).
- Never name a competitor; compare with "most systems" only. FOUND.
- Every video is its own short original Brea take (about 8–30 s), used whole and never chopped. FOUND.

### Launch features (CONFIRMED)
- **All seven features the live site marks "Coming soon" are launch features for Jan 18.** Posts may talk about them freely:
  1. payroll prep;
  2. the marketing assistant;
  3. the morning briefing;
  4. contractor businesses (jobs, crews and site visits);
  5. equipment rental;
  6. booking right in the chat;
  7. Brea's set-up interview.
- Describe the **full BOSS at launch** as one product, not feature-by-feature releases.
- The Factory's live list (`app\marketing_content.py` LIVE_LIST) already ticks all of them, so it matches Dee's answer.
- The live site's "Coming soon" labels and MASTER_LIST's "After launch" lines belong to the BOSS rebuild lane. A note asks
  that lane to change them (`EMPIRE_COMMAND\handoffs\NOTE_FOR_BOSS_REBUILD_FROM_FACTORY_MARKETING_2026-12-13.md`). The
  Factory doesn't edit BOSS files.

### Launch wording (CONFIRMED: it follows the calendar)

| Dates | Posts say |
|---|---|
| Until **Jan 11** | **"Launching January 18"** |
| **Jan 12–16** | A countdown, **"N days to go"**, counted to Jan 18 (Jan 12 = 6 days, Jan 13 = 5 days … Jan 16 = 2 days) |
| **Jan 17** | **"Tomorrow"** |
| From **Jan 18** | **"Now open. Your first 30 days are free at theboss-app.com."** (while the offer lasts) |

- **The "Now open" line (CONFIRMED by Dee, Dec 13):** **"Now open. Your first 30 days are free at theboss-app.com."**
  - It is tied to the live launch offer (`boss_settings.py` LAUNCH_OFFER: 30 days free, then $50 CAD / $35 USD a month for
    60 days).
  - **If the offer ends or changes, posts switch to "Now open at theboss-app.com" automatically.** The post checks the
    offer at the same two moments it checks the date (when written and right before it posts).
- **Every post checks today's date twice:** when it's written, and again right before it posts. If the wording no longer
  fits the date, the post is held and rewritten.
- Never say before Jan 18: "now live", "available now", "launching now", "is here", "sign up today and start". FOUND
  (door spec §3d).
- The site and Brea flip to "Now live" automatically at `LAUNCH_AT` (customer lane `248a69f`). FOUND.

### Prices (CONFIRMED rule: always show the currency)
- **Every price shows its currency.**
- Prices are given in **both CAD and USD, as fixed prices** (like Brea Executive), never live-converted.
- **The BOSS bills in CAD today.** Read-only on Dec 13: `boss_settings.py` `BILLING_CURRENCY = "cad"`, in the customer
  lane (`248a69f`) and on GitHub main (`36933fc`).
- **The USD prices are CONFIRMED by Dee (Dec 13).** They use about the same CAD-to-USD step as Brea Executive's own fixed
  prices ($55 CAD ↔ $39 USD, $99 ↔ $69, $199 ↔ $139), rounded to a clean "…9" or "…5".
- **Posts may now show both currencies.**

| Line | CAD (bills today) | USD (CONFIRMED by Dee, Dec 13) |
|---|---|---|
| Solo (just you) | $195 CAD / month | $139 USD / month |
| Team (up to 3 people) | $249 CAD / month | $179 USD / month |
| Studio (up to 6 people) | $315 CAD / month | $219 USD / month |
| Empire (7 or more), each person from the 7th | + $15 CAD | + $11 USD |
| Launch offer | 30 days free, then $50 CAD / month for 60 days | 30 days free, then $35 USD / month for 60 days |
| Keep Your Business | $39 CAD / month | $29 USD / month |
| Add-ons (rentals, shipping) | "priced separately" | "priced separately" |

- The CAD prices are FOUND in `boss_settings.py` TIERS / LAUNCH_OFFER / KEEP_YOUR_BUSINESS and on the live site.
- Tier names are still placeholders in `boss_settings.py`. FOUND.
- Watch for mix-ups. $39 is The BOSS's Keep Your Business (**CAD**) **and** Brea Executive's Essential (**USD**). Showing
  the currency every time settles that.

### Feature list
- **Pointer, not a copy:** the Factory's live list, `BREA_FACTORY\switchboard\app\marketing_content.py` LIVE_LIST.
  - In the running wing, the Live list wall decides: ticked = live, unticked = the post must say "Coming soon". FOUND
    (Dee, Dec 5).
  - All seven launch features above are ticked.

### Never say (CONFIRMED)
- **No fake reviews and no made-up customer quotes.**
- **No real client names.** Posts use made-up demo names only.
  - Blocked: the list in `marketing_content.py` BLOCKED_NAMES, plus the two names in door spec §3c (a person and the client business, not yet in the
    Factory list).
  - Screens come only from the Demo and Demo Rentals businesses.
- Competitor names.
- Launch words that don't match today's date (see "Launch wording").
- A price without its currency.
- Any phone number or email that isn't on the made-up list. FOUND (door spec §3c).

### Posting
- One post a day at **7 PM Toronto**. FOUND (`SOCIAL_ROOM_SPEC.md` Q3; `app\marketing.py` POST_HOUR = 19).
- **Buffer** first, for our own account. Official Instagram later, for clients. FOUND (Q4). In the Factory, Buffer sending
  is not built and `MARKETING_BUFFER` is OFF.
- No approval, no post: Dee taps Approve on the exact version she saw. FOUND (spec §5; `app\marketing.py`).
- Limits: 2,200 characters and 30 hashtags. FOUND (spec §6).
- Hashtags today: #TheBOSS #SalonOwner #LashBusiness #SpaOwner #SmallBusiness #BeautyBusiness. FOUND. Final set: CONFIRM.

### Launch grid (Grid 1, @theboss.app): wording to change
These say the BOSS is out now. Each changes to **"Launching January 18"**. The images are **not edited yet**.

| Where | Says now | Changes to |
|---|---|---|
| Post 1 caption (`GRID_1_THE_BOSS\post1_bottom-right.jpg`) | "The BOSS is launching now." | "The BOSS is launching January 18." |
| **Post 1 tile artwork** (bottom-right tile, line under theboss-app.com) | "Launching now." | "Launching January 18." |
| Post 5 caption (`post5_top-middle.jpg`) | "The BOSS is here." | "The BOSS is launching January 18." |

- The same words also sit in the grid's files:
  - `captions_and_order.txt` (and the old `v1`–`v4` copies);
  - `README.md` (lines 9, 13 and 17);
  - `REVIEW.html`;
  - `_build\captions.py`, `make_docs.py`, `fix_readme.py` and `build.py` (two "Launching now." lines);
  - `_build\GRID_1_THE_BOSS.html`.
- **Worth a look, not on the list:** Post 2 says "She's ready to help run your business." It doesn't say it's out now, but
  it reads close to it.
- `MARKETING_DOOR_SPEC.md` §6 says Post 1 is already on Instagram. Changing the posted caption or tile is Dee's call.
- Grid 2 (Brea Executive) says "Coming February 15" throughout. No change.

---

## BREA EXECUTIVE (still a DRAFT)

### Name, handle, website
- Name: **Brea Executive** (Brea, "your personal executive assistant"). FOUND (askbrea.com; Grid 2).
- Instagram handle: **CONFIRM**.
  - `marketing_content.py` has "askbrea", but no other source confirms it.
  - `SOCIAL_LAUNCH` has no handle for Grid 2.
- Posts after @theboss.app. FOUND (Dee's rule). The brand is set up but not active in the Factory. FOUND
  (`marketing_content.py`).
- Website: **askbrea.com**, public since Nov 27. FOUND.

### Look (Dee's points 2–5 apply here too)
- **Logo:** Brea's gold signature, `Desktop\BREA_BRANDING_KIT\Brea_Logo_Gold_OFFICIAL.png`, shrink only. FOUND. Its split
  across two tiles in Grid 2 was approved by Dee. FOUND.
- Older logos `_ASK BREA Logo.png` / `_ASK BREA Logo2.png`: still in use or retired? CONFIRM.
- **Colours: the exact colours from askbrea.com.** These were read from `css/site.css` on Dec 13:

  | Use | Dark look (`:root`) | Light look (`.light`) |
  |---|---|---|
  | Background | `#000000` | `#FFFFFF` (cream sections `#F8F7F4`) |
  | Text | `#FFFFFF` | `#1B1A17` |
  | Muted text | white at 60% | `#6D685F` |
  | Hairline | gold at 28% | `#E6DFD1` |
  | Gold | `#DFC274`, highlight `#F0DA8D`, core `#C6A258` | `#A07A26` (a deeper gold for small text; never brown) |
  | Gold gradient | `#DFC274 → #C6A258 → #F0DA8D → #C6A258 → #DFC274` | `#B08A38 → #C6A258 → #A9842F → #CDA853 → #B08A38` |

  - **In posts (Dee, Dec 13):** dark posts use true black `#000000` with The BOSS's full metal gradient
    `#90682B → #C6A258 → #F0DA8D → #DFC274 → #C6A258 → #90682B`, the shiniest gold, never charcoal.

- **Two looks:**
  - **LIGHT:** clean white with black and gold accents. The older light Ask Brea kit becomes this look; the live site's codes
    win where they differ.
  - **DARK:** true black `#000000` with the full metal gold (CONFIRMED, Dec 13, as for The BOSS).
- **Feed mix:** mostly light, about one dark post a week, and the look fits the business type the post talks to.
- **Accent per business type (CONFIRMED by Dee, Dec 13):** the same six as The BOSS (blush, sand, sage, stone, soft
  off-white, linen).
- **Fonts in posts (CONFIRMED by Dee, Dec 13):** the same as The BOSS. Tenor Sans for headings and text, no Cinzel;
  Blesta Script as a gold accent of one or two words; DM Sans for small print. (The askbrea.com site itself still uses
  Cinzel for titles. This rule is for posts.)
- **Formats:** the same as The BOSS. Tall reels (9:16) with the words centred, and photo/card posts at 4:5.
- Brea's look: "she wears her white dress and gold hoops". FOUND (askbrea.com "More looks coming"). Against The BOSS's final
  approved look (black stage, ponytail, gold earrings): CONFIRM.

### Brea's voice
- "Your executive best friend. Playful but polished." FOUND (`marketing_content.py`; Grid 2).
- Straight talk by default: the verdict first, no fluff. Her personality is yours to shape. FOUND (askbrea.com).
- She always says she's an AI executive assistant. She is not a therapist. FOUND (askbrea.com FAQ).
- Personality and jokes first, features second. FOUND (Dee's rule).
- Mood tags: use The BOSS's six (Funny, Hype, Real talk, How-to, Calm, Behind the scenes)? CONFIRM.

### Launch facts (exact wording)
- The date: **Monday, February 15, 2027 at 9 AM Eastern**. FOUND (`BREA_EXECUTIVE_SITE\config.json` launch_words).
- The words posts use before launch: **CONFIRM**. There are three versions today:
  - askbrea.com says "Launching soon", with a countdown;
  - Grid 2 says "Coming February 15";
  - the Factory's brand voice says "Coming soon until it opens".
- Founding offer: "Reserve free now: just your name and email, no card. At launch, activate within 14 days to get the
  founding price, and keep it as long as your subscription stays active." FOUND (askbrea.com FAQ).
- The Elite plan and Brea's MetaHuman face on her own Brea device: "Coming soon". FOUND.

### Prices (as found; fixed CAD and USD already)

| Line | USD | CAD | Source |
|---|---|---|---|
| Essential | $39 / month | $55 | FOUND: askbrea.com |
| Essential talk time | 5 hours a month | | FOUND, marked **Draft** on the site: CONFIRM |
| Executive (founding price) | $69 / month | $99 | FOUND |
| Executive (regular, after the founding offer) | $139 / month | $199 | FOUND |
| Executive talk time | 12 hours a month | | FOUND, marked **Draft**: CONFIRM |
| Elite | Coming soon | | FOUND |
| Extra talk time, 5 more hours | $19 USD | $27 CAD | FOUND, marked **Draft**: CONFIRM |

- "Plus applicable tax. Typing never uses talk time." FOUND.
- Visitors on the site get 10 minutes of talk time, refilling every 3 hours. That is a site demo allowance, not a plan.

### Feature list
- **No live-features list exists for Brea Executive yet.** CONFIRM:
  - where it comes from (suggested: askbrea.com "What she does", or Brea 3's own list);
  - who ticks it.
- Until then, Brea Executive posts can't make feature claims. The brand stays inactive in the Factory.

### Never say
- No fake reviews, made-up customer quotes or real names. Made-up demo names only (the same rule as The BOSS).
- That she's human, a therapist or a counsellor. FOUND (askbrea.com FAQ).
- The talk-time hours or the $19 add-on while they're marked Draft.
- A price without its currency.
- Anything unconfirmed in this file.

### Posting
- One a day at 7 PM Toronto, through Buffer, after @theboss.app. CONFIRM:
  - whether Brea Executive gets its own daily slot;
  - whether the rule covers both accounts.
- No approval, no post, as for The BOSS.

---

*Sources, all read-only:*
- Dec 12:
  - the customer lane's `SOCIAL_ROOM_SPEC.md`, `MARKETING_DOOR_SPEC.md`, `NOTE_FOR_BREA3_MARKETING_REVIEW.md` and
    `NOTE_FOR_AVATAR_MARKETING_CLIPS.md`;
  - `BOSS_REBUILD\specs\MASTER_LIST.md`;
  - `BREA_EXECUTIVE_SITE\config.json` / `site\index.html`;
  - `BREA_BRANDING_KIT`;
  - the Factory's `marketing_content.py` / `marketing.py`.
- Dec 13:
  - www.theboss-app.com (`:root` colours);
  - askbrea.com `css/site.css` (`:root` and `.light`);
  - `boss_settings.py` (`BILLING_CURRENCY`, customer lane `248a69f` and GitHub `36933fc`);
  - `SOCIAL_LAUNCH` (captions, README, REVIEW.html, `_build`).
- Dee's answers: Dec 13 (`EMPIRE_COMMAND\decisions\DECISION_LOG.md`, "Cross-lane — 2026-12-13", item 11).

**Handles confirmed by Dee (Dec 19):** The BOSS is **@theboss.app** (with a dot; "thebossapp" was wrong) and Brea
Executive is **@askbrea**. Both are connected in Buffer.
