#!/usr/bin/env python3
"""Output every quote spoken by the Dormouse in Alice's Adventures in Wonderland."""

import re
import sys
import urllib.request
from pathlib import Path

GUTENBERG_URL = "https://www.gutenberg.org/files/11/11-0.txt"
TEXT_CACHE    = Path(__file__).parent / "alice_wonderland.txt"

LQ = "“"   # " opening curly double-quote
RQ = "”"   # " closing curly double-quote

VERBS = (
    r"said|added|began|replied|remarked|went\s+on|cried|exclaimed|"
    r"shouted|sang|singing|called|interrupted|muttered|observed"
)

# "verb the Dormouse" — post-quote attribution tag
POST_TAG = re.compile(
    rf"\b(?:{VERBS})\b[,\s]+the\s+Dormouse\b",
    re.IGNORECASE,
)

# Punctuation + pronoun/name signals a subject shift away from the Dormouse
NEW_SUBJECT = re.compile(
    r"[.,;!?]\s+(?:(?:so|and)\s+)?"
    r"(?:she|he|alice|the\s+hatter|the\s+march\s+hare|the\s+king|the\s+queen)\b",
    re.IGNORECASE,
)

# Balanced-quote regex: allows one level of nesting (handles "much of a muchness")
QUOTE_RE = re.compile(
    rf"{LQ}"
    rf"((?:[^{LQ}{RQ}]|{LQ}[^{RQ}]*{RQ})*)"
    rf"{RQ}"
)


def fetch_text() -> str:
    if TEXT_CACHE.exists():
        return TEXT_CACHE.read_text(encoding="utf-8")
    print("Downloading Alice's Adventures in Wonderland from Project Gutenberg…",
          file=sys.stderr)
    with urllib.request.urlopen(GUTENBERG_URL) as r:
        text = r.read().decode("utf-8")
    TEXT_CACHE.write_text(text, encoding="utf-8")
    return text


def _pre_attribution(text: str) -> bool:
    """True if text contains 'the Dormouse … <verb>' with no subject change."""
    dm = re.search(r"\bthe\s+Dormouse\b", text, re.IGNORECASE)
    if not dm:
        return False
    after_dm = text[dm.start():]
    verb = re.search(rf"\b(?:{VERBS})\b", after_dm, re.IGNORECASE)
    if not verb:
        return False
    return not NEW_SUBJECT.search(after_dm[: verb.start()])


def _post_dm_attr(after: str) -> bool:
    """
    True when 'the Dormouse verb' appears directly after a closing quote
    (i.e. the attribution tag starts the after-text, not a new 'and …' clause).
    """
    stripped = after.lstrip(" ,;")
    m = re.match(r"the\s+Dormouse\b", stripped, re.IGNORECASE)
    if not m:
        return False
    return bool(re.search(rf"\b(?:{VERBS})\b", stripped[m.end():], re.IGNORECASE))


def _pronoun_attr(text: str) -> bool:
    """True if text contains 'he/it … <verb>' (pronoun reference to the Dormouse)."""
    return bool(re.search(rf"\b(?:he|it)\b.{{0,60}}\b(?:{VERBS})\b", text, re.IGNORECASE))


def paragraph_quotes(para: str) -> list[str]:
    flat = " ".join(para.split())
    all_matches = list(QUOTE_RE.finditer(flat))
    if not all_matches:
        return []

    # If the paragraph opens with "The Dormouse …", pronoun refs count as attribution.
    dm_subject = bool(re.match(r"the\s+Dormouse\b", flat, re.IGNORECASE))

    def is_dormouse(m: re.Match) -> bool:
        q_start, q_end = m.start(), m.end()

        # Text after closing quote (stop before next opening quote)
        after_raw = flat[q_end:]
        stop = after_raw.find(LQ)
        after = after_raw[: stop if stop >= 0 else 150][:150]
        if POST_TAG.search(after) or _post_dm_attr(after):
            return True
        if dm_subject and _pronoun_attr(after):
            return True

        # Text before opening quote (start from last closing quote)
        before_raw = flat[:q_start]
        prev = before_raw.rfind(RQ)
        before = before_raw[prev + 1 :] if prev >= 0 else before_raw
        if POST_TAG.search(before) or _pre_attribution(before):
            return True
        if dm_subject and _pronoun_attr(before):
            return True

        # Wide look-back for long pre-tags — skip if a prior Dormouse quote
        # has already been closed (prevents false positives like "Wake up, Dormouse!")
        dm_in_para = re.search(r"\bthe\s+Dormouse\b", flat[:q_start], re.IGNORECASE)
        if dm_in_para and RQ not in flat[dm_in_para.end() : q_start]:
            if _pre_attribution(flat[:q_start]):
                return True

        return False

    dormouse_matches = [m for m in all_matches if is_dormouse(m)]
    if not dormouse_matches:
        return []

    # Merge adjacent Dormouse spans split only by a nested inner quote
    results: list[str] = []
    i = 0
    while i < len(dormouse_matches):
        m = dormouse_matches[i]
        if i + 1 < len(dormouse_matches):
            nxt = dormouse_matches[i + 1]
            between = flat[m.end() : nxt.start()]
            if LQ in between and not POST_TAG.search(between):
                results.append(flat[m.start() + 1 : nxt.end() - 1].strip())
                i += 2
                continue
        results.append(m.group(1).strip())
        i += 1

    return [r for r in results if r]


def main():
    text = fetch_text()
    paragraphs = [p.strip() for p in re.split(r"\n\n+", text)]

    count = 0
    for para in paragraphs:
        if not re.search(r"\bDormouse\b", para, re.IGNORECASE):
            continue
        if LQ not in para:
            continue
        for q in paragraph_quotes(para):
            print(f"{LQ}{q}{RQ}")
            count += 1

    print(f"\n({count} quotes)", file=sys.stderr)


if __name__ == "__main__":
    main()
