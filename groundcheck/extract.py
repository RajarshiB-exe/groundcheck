"""Conservative sentence and atomic-claim extraction with source offsets."""

import re
from dataclasses import dataclass

CONTRAST_RE = re.compile(r"\s+(?:but|whereas|and)\s+", re.I)
PREDICATE_START = set("""acquire acquires acquired buy buys bought purchase purchases purchased found founded establish establishes established launch launches launched introduce introduces introduced release released open opens opened expand expands expanded grow grows grew rise rises rose increase increases increased fall falls fell decline declines declined decrease decreases decreased operate operates operated produce produces produced employ employs employed announce announces announced report reports reported was is are has have had become became select selects selected take takes took sell sells sold hold holds held charge charges charged allocate allocates allocated receive receives received create creates created span spans approve approves approved design designs designed deny denies denied reopened fail fails failed failed release released fund funds funded invest invests invested win wins won repair repairs repaired contain contains contained refund refunds refunded return returns returned include includes included support supports supported replace replaces replaced retain retains retained send sends sent""".split())
PREDICATE_START.update("accept accepts accepted reply replies replied pause pauses paused remain remains continued continue continues reimburse reimburses reimbursed exclude excludes excluded restore restores restored restoration stay stays".split())
PREDICATE_CANON = {word: root for root, forms in {
    "refund": "refund refunds refunded", "return": "return returns returned", "include": "include includes included",
    "support": "support supports supported", "replace": "replace replaces replaced", "retain": "retain retains retained",
    "send": "send sends sent", "reply": "reply replies replied", "ship": "ship ships shipped",
    "pause": "pause pauses paused", "accept": "accept accepts accepted",
    "continue": "continue continues continued", "remain": "remain remains remained",
    "reimburse": "reimburse reimburses reimbursed", "exclude": "exclude excludes excluded",
    "restore": "restore restores restored restoration", "retain": "retain retains retained stay stays",
}.items() for word in forms.split()}


@dataclass(frozen=True)
class ExtractedClaim:
    text: str
    start: int
    end: int
    context: str = ""

    def as_tuple(self):
        return self.text, self.start, self.end


def sentences(text: str) -> list[tuple[str, int, int]]:
    """Split sentences while retaining their exact half-open source spans.

    Decimal points and the internal period in a.m./p.m. are protected. The
    abbreviation's final period ends a sentence only at end of input or before
    an uppercase sentence start; this conservative rule avoids splitting
    ordinary lower-case continuations such as "p.m. local time".
    """
    boundaries = []
    i = 0
    while i < len(text):
        char = text[i]
        if char == "\n":
            boundaries.append((i, i + 1))
            i += 1
            continue
        if char in ".!?":
            if char == "." and i > 0 and i + 1 < len(text) and text[i - 1].isdigit() and text[i + 1].isdigit():
                i += 1
                continue
            is_time_final = i >= 3 and text[i - 3:i + 1].lower() in {"a.m.", "p.m."}
            if is_time_final:
                end = i + 1
                while end < len(text) and text[end] in "\"'”’)]}":
                    end += 1
                next_pos = end
                while next_pos < len(text) and text[next_pos].isspace() and text[next_pos] != "\n":
                    next_pos += 1
                ends_sentence = next_pos == len(text) or (next_pos < len(text) and text[next_pos].isupper())
                if ends_sentence:
                    boundaries.append((end, end))
                i += 1
                continue
            if char == "." and i + 1 < len(text) and text[i + 1].isalpha():
                # Protect the first period in a.m./p.m.; its final period is
                # handled by the abbreviation branch above on the next loop.
                if i + 2 < len(text) and text[i + 1:i + 3].lower() == "m." and text[i - 1:i].lower() in {"a", "p"}:
                    i += 1
                    continue
            boundaries.append((i + 1, i + 1))
            i += 1
            while i < len(text) and text[i] in ".!?":
                boundaries[-1] = (i + 1, i + 1)
                i += 1
            while i < len(text) and text[i] in "\"'”’)]}":
                boundaries[-1] = (i + 1, i + 1)
                i += 1
            continue
        i += 1

    spans = []
    start = 0
    for left, right in boundaries:
        raw_start, raw_end = start, left
        while raw_start < raw_end and text[raw_start].isspace():
            raw_start += 1
        while raw_end > raw_start and text[raw_end - 1].isspace():
            raw_end -= 1
        if raw_start < raw_end:
            spans.append((text[raw_start:raw_end], raw_start, raw_end))
        start = right
    raw_start, raw_end = start, len(text)
    while raw_start < raw_end and text[raw_start].isspace():
        raw_start += 1
    while raw_end > raw_start and text[raw_end - 1].isspace():
        raw_end -= 1
    if raw_start < raw_end:
        spans.append((text[raw_start:raw_end], raw_start, raw_end))
    return spans


def _predicate_matches(sentence: str):
    pattern = r"\b(?:" + "|".join(sorted(PREDICATE_START, key=len, reverse=True)) + r")\b"
    return list(re.finditer(pattern, sentence, re.I))


def claim_details(text: str) -> list[ExtractedClaim]:
    """Extract independent clauses with exact source spans and inherited context.

    Context is metadata used for matching; it is never prepended to `text`, so
    every returned span always indexes the original answer exactly.
    """
    out = []
    for sent, start, _ in sentences(text):
        predicates = _predicate_matches(sent)
        first_predicate = next((m for m in predicates if re.search(r"[A-Z]", sent[:m.start()])), None)
        inherited_context = sent[:first_predicate.start()].strip(" ,") if first_predicate else ""
        cuts = []
        for sep in CONTRAST_RE.finditer(sent):
            connector = sep.group().strip().lower()
            right = sent[sep.end():]
            right_trimmed = right.lstrip()
            right_offset = sep.end() + len(right) - len(right_trimmed)
            first_word = re.match(r"([A-Za-z]+)", right_trimmed)
            begins_predicate = bool(first_word and first_word.group().lower() in PREDICATE_START)
            explicit_subject = bool(re.match(r"(?:[A-Z][\w.-]*|the|a|an)\b", right_trimmed, re.I))
            right_has_predicate = any(m.start() >= right_offset for m in predicates)
            left_has_predicate = any(m.start() < sep.start() for m in predicates)
            # Split repeated subject clauses, or a coordinated second predicate.
            # A mere coordinated object/list has no new predicate and remains whole.
            should_split = (connector in {"but", "whereas"} and (explicit_subject or begins_predicate))
            if connector == "and":
                should_split = begins_predicate or (explicit_subject and right_has_predicate and left_has_predicate)
            if should_split and left_has_predicate and right_has_predicate:
                cuts.append((sep.start(), sep.end(), connector))

        cursor = 0
        for cut_start, cut_end, connector in cuts + [(len(sent), len(sent), "")]:
            raw_start, raw_end = cursor, cut_start
            while raw_start < raw_end and sent[raw_start].isspace(): raw_start += 1
            while raw_end > raw_start and sent[raw_end - 1].isspace(): raw_end -= 1
            if raw_start < raw_end:
                clause = sent[raw_start:raw_end]
                # A new explicit subject gets no inherited context. A verb-first
                # clause inherits only the shared leading subject/scope metadata.
                first = re.match(r"[A-Za-z]+", clause)
                verb_first = bool(first and first.group().lower() in PREDICATE_START)
                context = inherited_context if raw_start > 0 and verb_first else ""
                out.append(ExtractedClaim(clause, start + raw_start, start + raw_end, context))
            cursor = cut_end
    return out


def claims(text: str) -> list[tuple[str, int, int]]:
    """Compatibility tuple API; claim text and spans are exact source slices."""
    return [claim.as_tuple() for claim in claim_details(text)]
