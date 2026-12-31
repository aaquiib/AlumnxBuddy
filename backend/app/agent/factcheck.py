"""Checks a reply with plain code before it is sent."""

import re

AMOUNT = re.compile(r"(?:₹|\bRs\.?|\bINR)\s*(\d[\d,]*)", re.IGNORECASE)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]*\w")
LINK = re.compile(
    r"\b(?:https?://)?(?:www\.)?((?:[\w-]+\.)+(?:com|in|org|io|ai|gle)(?:/[\w./?=&%-]*)?)"
)
PHONE = re.compile(r"\+?\d[\d ()-]{8,}\d")
CITATION = re.compile(r"\s*[\[【(]\s*S\d+(?:\s*,\s*S\d+)*\s*[\]】)]")
# Words that mean the reply is stating a fact about Alumnx.
ALUMNX_FACT = re.compile(
    r"₹|\baccelerator\b|\bmentorship\b|\bcohort\b|\bvijender\b|\btalent hunt\b", re.IGNORECASE
)


def _digits(text: str) -> str:
    return re.sub(r"\D", "", text)


def _link(text: str) -> str:
    return text.lower().rstrip("/.").removeprefix("www.")


def find_problem(reply: str, evidence: str, searched: bool) -> str | None:
    """Returns why the reply cannot be sent, or None. `evidence` is all text it may rely on."""
    if not searched and ALUMNX_FACT.search(reply):
        return "it states facts about Alumnx without calling search_knowledge_base first"

    known_amounts = {_digits(a) for a in AMOUNT.findall(evidence)}
    for amount in AMOUNT.findall(reply):
        if _digits(amount) not in known_amounts:
            return f"the amount ₹{amount} is not in the sources"

    without_emails = EMAIL.sub(" ", reply)
    for email in EMAIL.findall(reply):
        if email.lower() not in evidence.lower():
            return f"the email {email} is not in the sources"
    known_links = {_link(m) for m in LINK.findall(evidence)}
    for link in LINK.findall(without_emails):
        if _link(link) not in known_links:
            return f"the link {link} is not in the sources"

    evidence_digits = _digits(evidence)
    for phone in PHONE.findall(reply):
        number = _digits(phone)
        if len(number) >= 10 and number[-10:] not in evidence_digits:
            return f"the phone number {phone} is not in the sources"
    return None


def take_citations(reply: str) -> tuple[str, list[int]]:
    """Removes [S12] marks from the text and returns the cited section ids in order."""
    ids = [int(n) for mark in CITATION.findall(reply) for n in re.findall(r"S(\d+)", mark)]
    return CITATION.sub("", reply).strip(), list(dict.fromkeys(ids))
