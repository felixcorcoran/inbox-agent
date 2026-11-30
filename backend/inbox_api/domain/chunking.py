"""Splitting a business's notes into pieces small enough to retrieve and cite."""

import re

TARGET = 800
OVERLAP = 100


def chunks(text: str, target: int = TARGET, overlap: int = OVERLAP) -> list[str]:
    """Pieces of about `target` characters, cut at headings and paragraphs.

    A paragraph longer than `target` is cut at sentence ends, then at spaces.
    Consecutive pieces share up to `overlap` characters, so a fact that falls on
    a boundary is whole in at least one of them.
    """
    overlap = min(overlap, target // 4)  # an overlap as big as a chunk would repeat it whole
    blocks = [b.strip() for b in re.split(r"\n\s*\n|(?=\n#{1,6} )", text) if b.strip()]
    pieces: list[str] = []
    for block in blocks:
        pieces.extend(_split_long(block, target))

    result: list[str] = []
    current = ""
    for piece in pieces:
        if current and len(current) + 2 + len(piece) > target:
            result.append(current)
            tail = current[-overlap:] if overlap else ""  # [-0:] would be the whole string
            tail = tail[tail.find(" ") + 1 :] if " " in tail else ""
            current = f"{tail} {piece}".strip() if tail else piece
        else:
            current = f"{current}\n\n{piece}" if current else piece
    if current:
        result.append(current)
    return result


def _split_long(block: str, target: int) -> list[str]:
    if len(block) <= target:
        return [block]
    sentences = re.split(r"(?<=[.!?])\s+", block)
    out: list[str] = []
    current = ""
    for sentence in sentences:
        while len(sentence) > target:
            cut = sentence.rfind(" ", 0, target)
            cut = cut if cut > 0 else target
            out.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        if current and len(current) + 1 + len(sentence) > target:
            out.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        out.append(current)
    return out
