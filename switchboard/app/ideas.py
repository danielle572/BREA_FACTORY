"""THE FREE IDEA PAD (Stage 1, design Part A). Dee types an idea, or speaks it with her phone's or browser's own free
dictation, and it's saved instantly with the time. No AI, no cost, works when the cap is hit or her plan usage is out.
Newest first, searchable, never edited behind her back (there is no edit). Later she can copy one or hand it to Brea
(a normal paid talk turn, started from the page). Lives behind STATUS_BOARD with the board and the free pings (Part C)."""
from app import activity, hardrule

MAX_IDEA = 8000


class IdeaError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def add(conn, text: str, source: str = "typed", actor: str = "dee") -> dict:
    text = (text or "").strip()
    if not text:
        raise IdeaError(400, "Type or say the idea first.")
    if len(text) > MAX_IDEA:
        raise IdeaError(413, "That's a long one. Split it into two ideas.")
    if hardrule.is_forbidden(text)[0]:
        raise IdeaError(403, "That looks like a key, password or .env file. Ideas never hold those. Nothing was saved.")
    row = conn.execute("INSERT INTO ideas (text, source) VALUES (%s, %s) RETURNING *",
                       (text, source if source in ("typed", "dictated") else "typed")).fetchone()
    activity.log(conn, actor, "idea.saved", f"idea:{row['id']}", source=row["source"])       # never the words
    return row


def search(conn, query: str = "", limit: int = 100) -> list[dict]:
    q, limit = (query or "").strip()[:200], max(1, min(int(limit), 500))
    if not q:
        return conn.execute("SELECT * FROM ideas ORDER BY id DESC LIMIT %s", (limit,)).fetchall()
    return conn.execute("SELECT * FROM ideas WHERE text ILIKE %s OR to_tsvector('english', text) @@"
                        " plainto_tsquery('english', %s) ORDER BY id DESC LIMIT %s",
                        ("%" + q.replace("%", r"\%").replace("_", r"\_") + "%", q, limit)).fetchall()


def handed(conn, idea_id: int, actor: str = "dee") -> dict:
    row = conn.execute("UPDATE ideas SET handed_at = now() WHERE id = %s RETURNING *", (idea_id,)).fetchone()
    if not row:
        raise IdeaError(404, "No such idea.")
    activity.log(conn, actor, "idea.handed_to_brea", f"idea:{idea_id}")
    return row
