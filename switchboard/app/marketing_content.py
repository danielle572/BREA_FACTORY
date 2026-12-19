"""What the Marketing wing drafts from, Tuesday slice (Dee, 2026-12-05). Data only.

- BRANDS: The BOSS is the active brand. Brea Executive is set up but not active yet.
- LIVE_LIST: The BOSS's live-features list, drafted from BOSS_REBUILD\\specs\\MASTER_LIST.md "At launch" lines. Dee, Dec 5:
  the live list is the ONLY thing that decides "Coming soon": ticked = live, unticked = the post must say "Coming soon".
  No feature is named in the rules or captions as coming soon. Launch lines (at_launch=True) start ticked, because launch
  dates are set so planned features are done by then; Dee unticks a line if a feature slips. Dee expects the morning
  briefing, contractors and equipment rental at launch (Jan 1), so they are launch lines here even though MASTER_LIST
  still says After launch (note for the BOSS_REBUILD lane in EMPIRE_COMMAND\\handoffs, Dec 5).
- VIDEOS: finished Brea videos used WHOLE, read where they live (never moved, trimmed or edited; Dec 15 Stage B: the online
  Factory keeps an exact whole copy on its media volume, uploaded by the Aurora agent and checked), each pinned by
  its SHA-256 so the wing can tell if a file ever changed.
- WEEK: the fixed Tuesday batch (no live AI: $0, and it can't misbehave in a demo). ALT = the ready-made second version
  a "Send changes" produces in the demo.
"""

BRANDS = [
    {"key": "the_boss", "name": "The BOSS", "handle": "theboss.app", "active": True,
     "voice": "Warm and confident, for owners of service businesses. Your whole business, beautifully run."},
    {"key": "brea_executive", "name": "Brea Executive", "handle": "askbrea", "active": False,
     "voice": "Your executive best friend. Playful but polished. Everything says Coming soon until it opens."},
]

_ML = "MASTER_LIST.md"
LIVE_LIST = [
    # key, label, MASTER_LIST section, the line it comes from, at_launch (True = starts ticked = live)
    ("brea_built_in", "Brea is built into The BOSS", "Brea, your executive assistant",
     "Brea is built into The BOSS, and every business has her.", True),
    ("brea_sit_down", "Brea interviews for the job and builds your BOSS", "Getting set up",
     "Brea sits down with you, interviews for the job and learns how your business runs. She builds your BOSS while you watch.", True),
    ("free_trial", "Free trial, nothing charged during the free days", "Getting set up",
     "You start a free trial with a card on file, and nothing is charged during the free days.", True),
    ("calendar", "Your whole team on one calendar", "Booking and your calendar",
     "Your whole team sits side by side on one calendar, by day, 3 days, week or month.", True),
    ("reminders", "Clients get reminders and reply to confirm", "Booking and your calendar",
     "Clients get a reminder and can reply to confirm.", True),
    ("online_booking", "Your own booking page with a Book now button", "Your online front door",
     "Your front page shows your menu, prices and a Book now button.", True),
    ("clients", "One record for every client", "Clients",
     "Every client has one record, with their history, notes, visits and spending.", True),
    ("checkout", "One checkout for everything", "Checkout and payments",
     "Services, products, packages, memberships and gift cards ring up in one cart.", True),
    ("memberships", "Memberships and packages your way", "Memberships, packages, gift cards and rewards",
     "You create memberships and packages your way.", True),
    ("products", "Products with photos and stock counts", "Products and your shop",
     "You keep a product list with photos, variants and stock counts.", True),
    ("team_app", "Each team member sees their own day", "Your team",
     "Each person opens the app and sees their own day, with who's up next.", True),
    ("payroll", "Pay worked out per person, every pay period", "Pay, payouts and reports",
     "Pay is worked out per person, for every pay period, from what was really rung up.", True),
    ("reports", "Your numbers: dashboard and reports", "Pay, payouts and reports",
     "Your dashboard shows today's appointments, expected money, sales so far and what needs you.", True),
    ("brea_answers_clients", "Brea answers clients' chats and texts", "Brea with your clients",
     "She answers your clients' chats and texts, day and night, from what your business has told her.", True),
    ("brea_books_in_chat", "Brea books right in the conversation", "Brea with your clients",
     "She books right in the conversation, using your real openings.", True),
    ("appointment_businesses", "Lash studios, salons, spas ready on day one", "Other kinds of business",
     "Lash studios, salons, spas and other appointment businesses are ready on day one.", True),
    ("shops", "Shops: products, stock and checkout on day one", "Other kinds of business",
     "Shops have products, stock and checkout on day one.", True),
    ("marketing", "Brea builds marketing campaigns", "Marketing",
     "Brea builds marketing campaigns for you: texts, emails and offers.", True),
    ("morning_briefing", "Morning briefing", "Brea, your executive assistant",
     "A morning briefing tells you what your day holds and what needs you. (Dee, Dec 5: at launch.)", True),
    ("contractors", "Contractors: jobs, crews, site visits and quotes", "Other kinds of business",
     "Contractors get jobs, crews, site visits and quotes. (Dee, Dec 5: at launch.)", True),
    ("equipment_rental", "Equipment rental: day, week or month rates", "Other kinds of business",
     "Equipment rental runs on day, week or month rates. (Dee, Dec 5: at launch.)", True),
]

VIDEOS = {
    "V1": {"path": r"C:\BREA_UNREAL\expr_test\boss_social_2026-11-20\social\out_191033\BOSS_Brea_ponytail_full_vertical_captions.mp4",
           "sha256": "516442f7c63e0d621ca2ebd176f0c58cb9d6d50e00b6fc846cb224950fcc38db", "bytes": 43389795,
           "w": 1080, "h": 1920, "seconds": 76.4, "sound": True,
           "label": "Meet Brea, The BOSS social video (final, Nov 20), whole"},
    "V4": {"path": r"C:\BREA_UNREAL\expr_test\boss_social_2026-11-20\final\out_131228\BOSS_Brea_loop_tall.mp4",
           "sha256": "8cc75edb2a444395508bb5e9440c1c5aff0540bf5757944d7354eaeb0dddde09", "bytes": 21398007,
           "w": 1080, "h": 1920, "seconds": 45.3, "sound": False,
           "label": "The BOSS idle loop (Nov 24), whole, no sound"},
}

TAGS = ["#TheBOSS", "#SalonOwner", "#LashBusiness", "#SpaOwner", "#SmallBusiness", "#BeautyBusiness"]
SITE = "theboss-app.com"

# Each media item: ("video", "V1") | ("card", "file.jpg") | ("placeholder", "file.jpg")
WEEK = [
    {"theme": "Meet Brea", "type": "reel", "media": [("video", "V1")],
     "caption": "Hi, I'm Brea. I work inside The BOSS, so your calendar, your clients, checkout, memberships, products, "
                "your team and your numbers all live in one place. I answer your clients, book appointments, send "
                "reminders and have your payroll numbers ready. Start your free trial and I'll interview for the job.\n\n" + SITE,
     "hashtags": TAGS + ["#ExecutiveAssistant"],
     "claims": ["brea_built_in", "calendar", "clients", "checkout", "memberships", "products", "team_app", "reports",
                "brea_answers_clients", "brea_books_in_chat", "reminders", "payroll", "free_trial", "brea_sit_down",
                "appointment_businesses", "marketing", "morning_briefing", "contractors", "equipment_rental"]},
    {"theme": "One place", "type": "single", "media": [("card", "tue_calendar.jpg")],
     "caption": "Your whole team on one calendar. Tap an empty time to book it, and every client has one record, with "
                "their history, notes and visits. Services, products, packages and gift cards ring up in one checkout. "
                "Your calendar, your clients and checkout, in one place. " + SITE,
     "hashtags": TAGS, "claims": ["calendar", "clients", "checkout"],
     "alt": {"media": [("card", "tue_calendar_v2.jpg")], "what_changed": "Shorter caption, gold border",
             "caption": "Your calendar, your clients and checkout. One place, beautifully run. " + SITE}},
    {"theme": "Brea books by text", "type": "reel", "media": [("placeholder", "placeholder_wed.jpg")],
     "caption": "A client texts at 11 PM. Brea answers, offers your real open times and books it, right in the "
                "conversation. " + SITE,
     "hashtags": TAGS, "claims": ["brea_answers_clients", "brea_books_in_chat"]},
    {"theme": "Your kind of business", "type": "carousel",
     "media": [("card", "thu_lash.jpg"), ("card", "thu_salon.jpg"), ("card", "thu_spa.jpg"), ("card", "thu_shop.jpg")],
     "caption": "Lash studios, salons, spas and shops: The BOSS is ready for your kind of business on day one. Swipe "
                "to find yours. " + SITE,
     "hashtags": TAGS, "claims": ["appointment_businesses", "shops"]},
    {"theme": "Payroll, ready", "type": "reel", "media": [("placeholder", "placeholder_fri.jpg")],
     "caption": "Your payroll numbers, ready. Pay is worked out per person for every pay period, from what was really "
                "rung up. " + SITE,
     "hashtags": TAGS, "claims": ["payroll"]},
    {"theme": "Hi, I'm Brea", "type": "reel", "media": [("video", "V4")],
     "caption": "Hi. I'm Brea, built into The BOSS. " + SITE,
     "hashtags": TAGS[:3], "claims": ["brea_built_in"],
     "alt": {"what_changed": "New caption", "caption": "Meet Brea, the assistant built into The BOSS. " + SITE}},
    {"theme": "Free trial", "type": "reel", "media": [("placeholder", "placeholder_sun.jpg")],
     "caption": "Start your free trial, with nothing charged during the free days. Brea sits down with you, interviews "
                "for the job and builds your BOSS while you watch. " + SITE,
     "hashtags": TAGS, "claims": ["free_trial", "brea_sit_down"]},
]

# Words that may never appear in a post: Dee's own and real names, and competitors. Posts use made-up demo names only.
BLOCKED_NAMES = ["Dee", "Danielle", "Boujie", "Precious", "La Salon", "Vagaro", "Fresha", "Booksy",
                 "GlossGenius", "Mindbody", "Mangomint", "Boulevard", "Acuity", "Square Appointments", "Clover"]
