"""Checks on a draft after the model writes it (decisión 0008).

They catch invented facts, not subtle misreadings: every cited chunk must
have been retrieved in this run and contain the quote, and every price and
time in the reply must appear in a tool result or a cited chunk. A failed
check does not drop the draft: it marks it for a person, with the reason.
"""

import re
import unicodedata
from collections.abc import Iterable

from inbox_api.agent.tools import Citation, RunContext

# 18 €, 18,50 €, 18.50€, 18 euros
PRICE = re.compile(r"(\d{1,6}(?:[.,]\d{1,2})?)\s*(?:€|euros?\b)", re.IGNORECASE)
# 10:00, 9:30, 17h, 17 h
TIME = re.compile(r"\b(\d{1,2})(?::(\d{2})|\s?h\b)")
# Clock times in the evidence, left out when looking for a price: the hours
# "10:00-12:00" are no evidence for "12 €".
CLOCK = re.compile(r"\d{1,2}:\d{2}")


def _normalize(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).lower()
    return re.sub(r"\s+", " ", value).strip()


def _price_forms(amount: str) -> set[str]:
    """18 -> {"18", "18,00", "18.00"}; 18,5 -> {"18,50", "18.50"}."""
    whole, _, decimals = amount.replace(".", ",").partition(",")
    decimals = (decimals + "00")[:2]
    forms = {f"{whole},{decimals}", f"{whole}.{decimals}"}
    if decimals == "00":
        forms.add(whole)
    return forms


def _time_forms(hour: str, minutes: str | None) -> set[str]:
    h = int(hour)
    m = minutes or "00"
    return {f"{h}:{m}", f"{h:02d}:{m}"}


def _appears(forms: Iterable[str], evidence: str) -> bool:
    return any(re.search(rf"(?<![\d.,:]){re.escape(f)}(?![\d]|[.,]\d)", evidence) for f in forms)


def check_draft(ctx: RunContext, reply: str, citations: list[Citation]) -> list[str]:
    """Reasons a person must look at the draft; empty if it passed."""
    problems: list[str] = []

    for citation in citations:
        chunk = ctx.retrieved.get(citation.chunk_id)
        if chunk is None:
            problems.append("Cita un texto que no se consultó en esta respuesta.")
        elif _normalize(citation.quote) not in _normalize(chunk):
            problems.append("Una cita no coincide con el texto del negocio.")

    cited = [ctx.retrieved[c.chunk_id] for c in citations if c.chunk_id in ctx.retrieved]
    evidence = _normalize(" ".join([*ctx.evidence, *cited]))

    money = CLOCK.sub(" ", evidence)
    for match in PRICE.finditer(reply):
        if not _appears(_price_forms(match.group(1)), money):
            problems.append(
                f"El precio «{match.group(0).strip()}» no sale de los datos del negocio."
            )

    for match in TIME.finditer(reply):
        if not _appears(_time_forms(match.group(1), match.group(2)), evidence):
            problems.append(f"La hora «{match.group(0).strip()}» no sale de los datos del negocio.")

    return list(dict.fromkeys(problems))  # unique, in order
