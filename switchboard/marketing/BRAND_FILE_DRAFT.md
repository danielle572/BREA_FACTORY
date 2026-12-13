# BRAND FILE: DRAFT for Dee to confirm

**Status: DRAFT (Factory Marketing wing, 2026-12-12).** No code reads this file. It stays a draft until Dee confirms each
line. Then the confirmed lines move into the wing's own data.

How to read it:
- **FOUND (source)** means read from that file or page on Dec 12. It still needs Dee's OK before the wing uses it.
- **CONFIRM** means nobody has settled it yet. Dee decides.

Order: The BOSS first, then Brea Executive.

---

## CONFLICTS (Dee decides each one)

1. **What's live: the Factory's live list against the live sales site and MASTER_LIST.**
   - The Factory's live list (`app\marketing_content.py`, LIVE_LIST) has every launch line ticked, so they count as live.
   - The live sales site (www.theboss-app.com, read Dec 12) marks these **"Coming soon"**:
     - Payroll prep;
     - Marketing assistant;
     - A morning briefing of your day;
     - Contracting businesses: jobs, crews and site visits;
     - Equipment rental;
     - Brea books right in the conversation;
     - Brea interviews for the job and sets up your BOSS.
   - `BOSS_REBUILD\specs\MASTER_LIST.md` still has these as **After launch**:
     - the morning briefing (line 72);
     - contractors (line 344);
     - equipment rental (line 346).
   - MASTER_LIST is still marked "DRAFT for Dee to review". The Dec 5 note asking the BOSS rebuild lane to move those three
     is still open.
   - The Monday "Meet Brea" caption mentions all of them.
   - **Dee:** which is right for posts today, the ticked list or the site's "Coming soon"?
2. **Grid 1 (@thebossapp) captions that say it's out now.** These go against "Launching January 18":
   - Post 1: "The BOSS is launching now."
   - Post 5: "The BOSS is here."
   - The tile artwork itself says "Launching now."
   - `MARKETING_DOOR_SPEC.md` §6 says post 1 is already on Instagram, and that editing it is Dee's call.
3. **The colour codes differ.**
   - "Jet black":
     - `#06060A` in `MARKETING_DOOR_SPEC.md` §3b;
     - `#000000` on askbrea.com.
   - The darker gold:
     - `#90682B` in the door spec;
     - `#A07A26` on askbrea.com.
   - The other golds match: `#C6A258`, `#DFC274`, `#F0DA8D`.
   - The old `BREA_BRANDING_KIT\Brea_Branding_Instructions.md` is a light theme (`#f8f7f7` background, charcoal text). That goes
     against black and gold.
   - **Dee:** pick one black and one dark gold, and say whether the old light-theme kit is retired.
4. **Brea Executive's talk time and add-on are still marked "Draft" on the live askbrea.com.** All three are price lines:
   - Essential, 5 hours a month;
   - Executive, 12 hours a month;
   - Extra talk time, 5 more hours for $19 USD / $27 CAD.
   - Posts can't quote any of them until Dee confirms.
5. **Brea Executive's launch wording.** There are three versions:
   - askbrea.com says "Launching soon", with a countdown to Feb 15, 2027 at 9 AM Eastern (`BREA_EXECUTIVE_SITE\config.json`).
   - Grid 2 says "Coming February 15".
   - The Factory's brand voice says "Everything says Coming soon until it opens".
6. **Prices.** No price differs between the sources found:
   - The BOSS: `boss_settings.py` (customer lane HEAD `248a69f`, GitHub main `36933fc`), the live sales site and
     `MARKETING_DOOR_SPEC.md` §3d all agree.
   - Brea Executive: the only source is askbrea.com.
   - **Still open:** the currency of The BOSS prices. The site shows "$195/mo" with no currency, while askbrea.com is USD by
     default with a CAD switch.
   - Also watch for mix-ups: $39 is The BOSS's Keep Your Business **and** Brea Executive's Essential.

---

## THE BOSS

### Name, handle, website
- Name: **The BOSS** (Business Operations & Service Suite). FOUND (live site header; Grid 1).
- Instagram handle: **@thebossapp**, posted first. FOUND (`SOCIAL_LAUNCH\README.md`; `SOCIAL_ROOM_SPEC.md` Q1;
  `marketing_content.py`).
- Website: **theboss-app.com** (`https://www.theboss-app.com`). FOUND (`boss_settings.py` SITE_URL; live site).
- Other accounts (Facebook, TikTok and so on): CONFIRM.

### Look
- The BOSS logo: `Desktop\BREA_BRANDING_KIT\The_Boss_Logo_OFFICIAL.png`. Shrink only; never redraw; no glow. FOUND
  (`MARKETING_DOOR_SPEC.md` §3b; `SOCIAL_LAUNCH\README.md`).
- Brea's gold signature: `Desktop\BREA_BRANDING_KIT\Brea_Logo_Gold_OFFICIAL.png`, also `brand\brea-logo-gold.png` / `.webp`.
  FOUND (same sources).
- Jet black: `#06060A` (door spec) or `#000000` (askbrea.com). CONFIRM (Conflict 3).
- Metallic gold, the one gold, never a new gold: `#C6A258` core, `#DFC274`, `#F0DA8D` highlight, plus a dark gold
  (`#90682B` or `#A07A26`), as a metal gradient. FOUND (door spec §3b; askbrea.com). The dark gold is CONFIRM.
- Cream: `#FAF7F1`. FOUND (door spec §3b).
- Never brown. FOUND (Dee's design rule, Nov 4; door spec §3b).
- Fonts: **Cinzel** for headings, **Tenor Sans** for body, **DM Sans** for small interface text. FOUND (door spec §3b;
  `SOCIAL_ROOM_SPEC.md` §6; the Grid fonts).
- Feed size: **4:5 (1080×1350)** for new posts. FOUND (`SOCIAL_ROOM_SPEC.md` Q7).
- Reels: **9:16**. FOUND (door spec §3b; the avatar clips note). Whether reels stay 9:16 under the "4:5" rule: CONFIRM.
- The 3:4 launch grid stays as posted. FOUND (Q7).
- Brea's look: the final approved look (black stage, ponytail, gold earrings). No AI-made pictures of Brea or of people.
  Minimal text on pictures. FOUND (door spec §3b).

### Brea's voice
- Personality and jokes first, features second. Many posts are built around a joke or a real moment. FOUND (Dee's rule;
  `NOTE_FOR_AVATAR_MARKETING_CLIPS.md`).
- Example tone: *"Your phone's buzzing at midnight? Relax, that's my job."* FOUND (the avatar clips note).
- The voice: "Warm and confident, for owners of service businesses. Your whole business, beautifully run." FOUND
  (`marketing_content.py`; door spec §3b).
- Never name a competitor; compare with "most systems" only. FOUND (door spec §3b; the live site's "Most systems" note).
- Proposed mood tags: `playful`, `bubbly`, `cheeky`, `warm`, `confident`, one per post or video. FOUND (the avatar clips
  note). Using them for The BOSS: CONFIRM.
- Every video is its own short original Brea take (about 8–30 s), used whole and never chopped. FOUND (the avatar clips
  note; the wing's video rule).

### Launch facts (exact wording)
- Before launch: **"Launching January 18"**. FOUND (Dee, Dec 12 correction; matches `boss_settings.py` LAUNCH_LABEL
  "January 18, 2027" and the live site "Launching January 18, 2027 — be first in line").
- Never say before then: "now live", "available now", "launching now", "is here", "sign up today and start". FOUND
  (door spec §3d).
- Trials: "A card on file starts the trial. Trials open January 18, 2027." FOUND (live site).
- Launch offer: "your first 30 days free, then $50 a month for 60 days." FOUND (live site; `boss_settings.py`
  LAUNCH_OFFER).
- Describe the **full BOSS at launch** as one product, not feature-by-feature releases. FOUND (Dee's rule; door spec
  §3a).
- From launch: the site and Brea flip to "Now live" automatically at `LAUNCH_AT` (customer lane `248a69f`). FOUND. What
  posts say after launch: CONFIRM.

### Prices (as found)

| Line | Price | Source |
|---|---|---|
| Solo (just you) | $195/mo | FOUND: `boss_settings.py` TIERS; live site |
| Team (up to 3 people) | $249/mo | FOUND: same |
| Studio (up to 6 people) | $315/mo | FOUND: same |
| Empire (7 or more) | $315/mo + $15 per person from the 7th | FOUND: same |
| Launch offer | 30 days free, then $50/mo for 60 days | FOUND: `boss_settings.py` LAUNCH_OFFER; live site |
| Keep Your Business | $39/mo | FOUND: `boss_settings.py` KEEP_YOUR_BUSINESS; live site |
| Add-ons (rentals, shipping) | "priced separately" | FOUND: live site |

- Tier names are placeholders in `boss_settings.py`. FOUND.
- Currency: CONFIRM (Conflict 6).
- Whether posts may quote prices at all: CONFIRM.

### Feature list
- **Pointer, not a copy:** the Factory's live list, `BREA_FACTORY\switchboard\app\marketing_content.py` LIVE_LIST. In the
  running wing, the Live list wall decides: ticked = live, unticked = the post must say "Coming soon". FOUND (Dee, Dec 5).
- It was drafted from `BOSS_REBUILD\specs\MASTER_LIST.md` "At launch" lines. Later it comes from the BOSS supply door
  (`MARKETING_DOOR_SPEC.md`, deferred). FOUND.
- See Conflict 1 before trusting the ticks.

### Never say
- Real client, staff or business names: posts use made-up demo names only.
  - Blocked: the list in `marketing_content.py` BLOCKED_NAMES, plus Vali and Modern Touch (door spec §3c, not yet in the
    Factory list).
  - Screens: only from the Demo and Demo Rentals businesses.
  - FOUND.
- Competitor names. FOUND.
- Anything not on the live list, unless the post says "Coming soon". FOUND.
- Anything unconfirmed:
  - every CONFIRM line in this file;
  - the "Draft" items;
  - prices that aren't settled.
  - FOUND (Dee's rule).
- Any phone number or email that isn't on the made-up list. FOUND (door spec §3c).

### Posting
- One post a day at **7 PM Toronto**. FOUND (`SOCIAL_ROOM_SPEC.md` Q3; `app\marketing.py` POST_HOUR = 19).
- **Buffer** first, for our own account. Official Instagram later, for clients. FOUND (Q4). In the Factory, Buffer
  sending is not built and `MARKETING_BUFFER` is OFF.
- No approval, no post: Dee taps Approve on the exact version she saw. FOUND (spec §5; `app\marketing.py`).
- Limits: 2,200 characters and 30 hashtags. FOUND (spec §6).
- Hashtags today: #TheBOSS #SalonOwner #LashBusiness #SpaOwner #SmallBusiness #BeautyBusiness. FOUND
  (`marketing_content.py` TAGS). Final set: CONFIRM.

---

## BREA EXECUTIVE

### Name, handle, website
- Name: **Brea Executive** (Brea, "your personal executive assistant"). FOUND (askbrea.com; Grid 2).
- Instagram handle: **CONFIRM**.
  - `marketing_content.py` has "askbrea", but no other source confirms it.
  - `SOCIAL_LAUNCH` has no handle for Grid 2.
- Posts after @thebossapp. FOUND (Dee's rule). The brand is set up but not active in the Factory. FOUND
  (`marketing_content.py`).
- Website: **askbrea.com**. FOUND (askbrea.com; Grid 2). Public since Nov 27. FOUND (EMPIRE_MAP, Brea Executive section).

### Look
- Logo: Brea's gold signature, `Desktop\BREA_BRANDING_KIT\Brea_Logo_Gold_OFFICIAL.png`, shrink only. FOUND
  (`SOCIAL_LAUNCH\README.md`). Its split across two tiles in Grid 2 was approved by Dee. FOUND.
- Older logos `_ASK BREA Logo.png` / `_ASK BREA Logo2.png`: still in use or retired? CONFIRM.
- Jet black: `#000000` (askbrea.com) or `#06060A`. CONFIRM (Conflict 3).
- Metallic gold: `#C6A258` core, `#DFC274`, `#F0DA8D` highlight, `#A07A26` dark. FOUND (askbrea.com style variables).
- Fonts:
  - Cinzel and Tenor Sans: FOUND (`SOCIAL_LAUNCH\README.md`: "from the Brea Executive site").
  - Blesta Script, only as the signature, never for text: FOUND (old branding kit instructions).
- Feed size 4:5 for new posts, the same rule as The BOSS. CONFIRM for this brand.
- Brea's look: "she wears her white dress and gold hoops". FOUND (askbrea.com "More looks coming").
  - The Brea Executive video look against The BOSS's final approved look (black stage, ponytail, gold earrings): CONFIRM.

### Brea's voice
- "Your executive best friend. Playful but polished." FOUND (`marketing_content.py`; Grid 2 "Meet Brea. Your executive
  best friend.").
- Straight talk by default: the verdict first, no fluff. Her personality is yours to shape. FOUND (askbrea.com).
- She always says she's an AI executive assistant. She is not a therapist ("a great listener, not a therapist"). FOUND
  (askbrea.com FAQ).
- Personality and jokes first, features second. FOUND (Dee's rule).
- Proposed mood tags: `playful`, `bubbly`, `cheeky`, `warm`, `confident`. CONFIRM (proposed; possibly add `polished`).

### Launch facts (exact wording)
- The date: **Monday, February 15, 2027 at 9 AM Eastern**. FOUND (`BREA_EXECUTIVE_SITE\config.json` launch_words).
- The words posts use before launch ("Launching soon", "Coming February 15" or "Launching February 15"): **CONFIRM**
  (Conflict 5).
- Founding offer: "Reserve free now: just your name and email, no card. At launch, activate within 14 days to get the
  founding price, and keep it as long as your subscription stays active." FOUND (askbrea.com FAQ).
- "Free. Name and email, no card. Limited time." FOUND (askbrea.com).
- The Elite plan and Brea's MetaHuman face on her own Brea device: "Coming soon". FOUND (askbrea.com).

### Prices (as found)

| Line | USD | CAD | Source |
|---|---|---|---|
| Essential | $39 / month | $55 | FOUND: askbrea.com (`BREA_EXECUTIVE_SITE\site\index.html`) |
| Essential talk time | 5 hours a month | | FOUND, marked **Draft** on the site: CONFIRM |
| Executive (founding price) | $69 / month | $99 | FOUND: same |
| Executive (regular, after the founding offer) | $139 / month | $199 | FOUND: same |
| Executive talk time | 12 hours a month | | FOUND, marked **Draft**: CONFIRM |
| Elite | Coming soon | | FOUND: same |
| Extra talk time, 5 more hours | $19 USD | $27 CAD | FOUND, marked **Draft**: CONFIRM |

- "Plus applicable tax. Typing never uses talk time." FOUND.
- Visitors on the site get 10 minutes of talk time, refilling every 3 hours. FOUND (`config.json` talk). That is a site
  demo allowance, not a plan.

### Feature list
- **No live-features list exists for Brea Executive yet.** CONFIRM:
  - where it comes from (suggested: askbrea.com "What she does", or Brea 3's own list);
  - who ticks it.
- Until then, Brea Executive posts can't make feature claims. The brand stays inactive in the Factory.

### Never say
- Real names: the same blocked list and made-up names only as The BOSS. FOUND.
- That she's human, a therapist or a counsellor. FOUND (askbrea.com FAQ).
- The talk-time hours or the $19 add-on while they're marked Draft. FOUND (Conflict 4).
- Anything unconfirmed in this file. FOUND (Dee's rule).

### Posting
- One a day at 7 PM Toronto, through Buffer, after @thebossapp. CONFIRM:
  - whether Brea Executive gets its own daily slot;
  - whether the rule covers both accounts.
- No approval, no post, as for The BOSS. FOUND.

---

*Sources read Dec 12, all read-only:*
- the customer lane's `SOCIAL_ROOM_SPEC.md`, `MARKETING_DOOR_SPEC.md`, `NOTE_FOR_BREA3_MARKETING_REVIEW.md` and
  `NOTE_FOR_AVATAR_MARKETING_CLIPS.md`;
- `boss_settings.py`;
- `BOSS_REBUILD\specs\MASTER_LIST.md`;
- www.theboss-app.com;
- askbrea.com and `BREA_EXECUTIVE_SITE\config.json` / `site\index.html`;
- `SOCIAL_LAUNCH\README.md`;
- `BREA_BRANDING_KIT`;
- the Factory's `marketing_content.py` / `marketing.py` (d4bff47).
