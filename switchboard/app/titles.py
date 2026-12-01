"""Job names. Dee types one ("Name this job"); if she leaves it blank, a short plain title is made from the prompt,
like a chat title. No model is called: first sentence, politeness and filler dropped, at most six words."""
import re

MAX_WORDS, MAX_CHARS = 6, 60
LEAD = re.compile(
    r"^(?:(?:hey|hi|hello|ok|okay|so|brea|claude|please|kindly|now|just|also|then|can you|could you|would you|will you|"
    r"can we|could we|i want you to|i need you to|i'd like you to|i would like you to|i want to|i need to|i want|i need|"
    r"i'd like|we need to|we should|let's|lets|you should|go ahead and|make sure to|try to|help me to|help me)\b[\s,:;.!-]*)+",
    re.I)
TAIL = {"a", "an", "the", "and", "or", "to", "of", "for", "in", "on", "at", "with", "by", "from", "that", "this", "so",
        "it", "is", "as", "but", "into", "my", "your", "our"}


def auto_title(prompt: str) -> str:
    text = re.sub(r"```.*?```", " ", prompt or "", flags=re.S)
    text = re.sub(r"^\s*EXPECTED_ARTIFACT:.*$", " ", text, flags=re.M | re.I)
    line = next((l for l in (x.strip(" \t#>*-•=_") for x in text.splitlines()) if re.search(r"[A-Za-z0-9]{2}", l)), "")
    line = re.sub(r"https?://\S+", "", line)
    line = re.sub(r"[`*_\"“”]+", "", line).replace("’", "'")
    line = LEAD.sub("", line).strip()
    line = re.split(r"(?<=[a-z0-9)])[.!?;:](?:\s|$)", line, maxsplit=1)[0]
    words = line.split()[:MAX_WORDS]
    while len(words) > 2 and words[-1].lower().strip(",") in TAIL:
        words.pop()
    title = " ".join(words).strip(" ,.;:!?-")
    while len(title) > MAX_CHARS and " " in title:
        title = title.rsplit(" ", 1)[0]
    title = title[:MAX_CHARS]
    return (title[0].upper() + title[1:]) if title else "Untitled job"


def job_title(typed: str, prompt: str) -> str:
    typed = " ".join((typed or "").split())
    return typed[:80] if typed else auto_title(prompt)
