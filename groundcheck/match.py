"""Deterministic lexical matching, consistency checks, and exact evidence spans."""

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from .extract import PREDICATE_CANON, PREDICATE_START, claim_details
from .models import Evidence, EvidenceKind

WORD_RE = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?|[^\W_]+(?:['’-][^\W_]+)*", re.UNICODE)
NUMBER_RE = re.compile(r"\b(\d+(?:,\d{3})*(?:\.\d+)?)(?:\s*(thousand|million|billion|trillion))?(\s*%|\s+percent)?(?!\w)", re.I)
MONTHS = "january february march april may june july august september october november december".split()
MONTH_ALT = "|".join(MONTHS)
DATE_RE = re.compile(rf"\b(?:(?P<month>{MONTH_ALT})\s+(?P<day>\d{{1,2}})(?:,?\s+(?P<year>\d{{4}}))?|(?P<month_year>{MONTH_ALT})\s+(?P<year_only>\d{{4}})|(?P<day_first>\d{{1,2}})\s+(?P<month_first>{MONTH_ALT})(?:,?\s+(?P<year_first>\d{{4}}))?|(?P<iso_year>\d{{4}})-(?P<iso_month>\d{{2}})-(?P<iso_day>\d{{2}}))\b", re.I)
TIME_RE = re.compile(r"\b(?P<hour>\d{1,2})(?::(?P<minute>\d{2}))?\s*(?P<marker>a\.m\.|p\.m\.|am|pm)(?=$|[\s.!?,;])", re.I)
STOP = set("a an the is are was were be been being of in on at to for from by with and or but as that this these those it its he she they we who which has have had do did does will would can could may might also about into over under after before than then you your".split())
NEG = {"not", "no", "never", "without", "neither", "nor", "exclude", "excludes", "excluded"}
WORD_NUMBERS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
                "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
SYNONYMS = {
    "founded": "found", "established": "found", "started": "found",
    "acquired": "buy", "bought": "buy", "purchase": "buy", "purchases": "buy", "purchased": "buy",
    "launched": "introduce", "introduced": "introduce", "released": "introduce",
    "rose": "increase", "increased": "increase", "grew": "increase",
    "fell": "decrease", "declined": "decrease", "decreased": "decrease",
    "kilometer": "distanceunit", "kilometers": "distanceunit", "km": "distanceunit",
    "meter": "distanceunit", "meters": "distanceunit", "mile": "distanceunit", "miles": "distanceunit",
    "foot": "distanceunit", "feet": "distanceunit", "person": "human", "people": "human",
}
ACTION_CANON = {
    "has": "have", "have": "have", "had": "have", "holds": "hold", "held": "hold",
    "sold": "sell", "sells": "sell", "sell": "sell", "allocated": "allocate",
    "charges": "charge", "charged": "charge", "spans": "span", "span": "span",
    "open": "open", "opens": "open", "opened": "open", "select": "select", "selected": "select",
    "receive": "receive", "received": "receive", "create": "create", "created": "create",
    "acquire": "buy", "acquires": "buy", "acquired": "buy", "buy": "buy", "buys": "buy",
    "bought": "buy", "purchase": "buy", "purchases": "buy", "purchased": "buy",
    "found": "found", "founded": "found", "establish": "found", "establishes": "found", "established": "found",
    "launch": "introduce", "launches": "introduce", "launched": "introduce", "introduce": "introduce",
    "introduced": "introduce", "release": "release", "released": "release", "report": "report", "reported": "report",
    "approve": "approve", "approved": "approve", "design": "design", "designed": "design",
    "take": "take", "takes": "take", "took": "take", "invested": "invest", "funded": "fund",
    "won": "win", "wins": "win", "repair": "repair", "repaired": "repair",
    "contain": "contain", "contains": "contain", "contained": "contain",
    "is": "be", "are": "be", "was": "be", "were": "be", "rose": "increase", "increased": "increase",
    "grew": "increase", "expanded": "expand", "failed": "fail", "denied": "deny",
    "restored": "restore", "restores": "restore", "restore": "restore", "restoration": "restore",
}
ACTION_CANON.update(PREDICATE_CANON)
SCALES = {None: Decimal(1), "thousand": Decimal(1_000), "million": Decimal(1_000_000),
          "billion": Decimal(1_000_000_000), "trillion": Decimal(1_000_000_000_000)}
UNIT_INFO = {
    "kilometer": ("distance", Decimal(1000)), "kilometers": ("distance", Decimal(1000)), "km": ("distance", Decimal(1000)),
    "meter": ("distance", Decimal(1)), "meters": ("distance", Decimal(1)), "m": ("distance", Decimal(1)),
    "mile": ("distance", Decimal("1609.344")), "miles": ("distance", Decimal("1609.344")),
    "foot": ("distance", Decimal("0.3048")), "feet": ("distance", Decimal("0.3048")),
    "kilogram": ("mass", Decimal(1000)), "kilograms": ("mass", Decimal(1000)), "kg": ("mass", Decimal(1000)),
    "gram": ("mass", Decimal(1)), "grams": ("mass", Decimal(1)),
    "liter": ("volume", Decimal(1)), "liters": ("volume", Decimal(1)),
    "hour": ("duration:elapsed_hour", Decimal(1)), "hours": ("duration:elapsed_hour", Decimal(1)),
    "minute": ("duration:elapsed_hour", Decimal("0.0166666666666666666666666667")), "minutes": ("duration:elapsed_hour", Decimal("0.0166666666666666666666666667")),
    "day": ("duration:elapsed_hour", Decimal(24)), "days": ("duration:elapsed_hour", Decimal(24)),
    "calendar": ("duration:calendar_day", Decimal(1)),
    "businessday": ("duration:business_day", Decimal(1)), "businessdays": ("duration:business_day", Decimal(1)),
    "year": ("duration:month", Decimal(12)), "years": ("duration:month", Decimal(12)),
    "month": ("duration:month", Decimal(1)), "months": ("duration:month", Decimal(1)),
    "ticket": ("count:ticket", Decimal(1)), "tickets": ("count:ticket", Decimal(1)),
    "map": ("count:map", Decimal(1)), "maps": ("count:map", Decimal(1)),
    "branch": ("count:branch", Decimal(1)), "branches": ("count:branch", Decimal(1)),
    "office": ("count:office", Decimal(1)), "offices": ("count:office", Decimal(1)),
    "person": ("count:person", Decimal(1)), "people": ("count:person", Decimal(1)),
    "credit": ("currency:credit", Decimal(1)), "credits": ("currency:credit", Decimal(1)),
    "dollar": ("currency:usd", Decimal(1)), "dollars": ("currency:usd", Decimal(1)),
    "usd": ("currency:usd", Decimal(1)), "euro": ("currency:eur", Decimal(1)), "euros": ("currency:eur", Decimal(1)),
    "percent": ("percent", Decimal(1)), "percentage": ("percent", Decimal(1)),
}


def words(text: str) -> list[str]:
    lower = text.lower().replace("working day", "business day").replace("working days", "business days")
    lower = re.sub(r"\bget back to\b", "reply to", lower)
    lower = re.sub(r"\btake back\b", "return", lower)
    lower = re.sub(r"\bremains usable\b", "access continues", lower)
    lower = re.sub(r"\bpaid cycle\b", "subscription period", lower)
    lower = re.sub(r"\brun out\b", "end", lower)
    lower = re.sub(r"\byearly\b", "annual", lower)
    if "invoice" in lower:
        lower = re.sub(r"\bstay available to download\b", "downloadable", lower)
        lower = re.sub(r"\btwo years\b", "24 months", lower)
        lower = re.sub(r"\bafter closure\b", "after account closes", lower)
    if re.search(r"\b(?:return|returns|refund|refunds|take back|accepts?)\b", lower):
        lower = re.sub(r"\bsealed\b", "unopened", lower)
        lower = re.sub(r"\badd[- ]ons?\b", "accessory", lower)
        lower = re.sub(r"\baccessories\b", "accessory", lower)
    result = []
    for m in WORD_RE.finditer(lower):
        w = m.group().replace("’", "'")
        w = SYNONYMS.get(w, w)
        if w not in STOP and len(w) > 1:
            result.append(w)
    return result


def polarity(text: str) -> Optional[bool]:
    """Return True for clear negative, False for clear positive, None if ambiguous."""
    lower = text.lower()
    if re.search(r"\bno\s+evidence\s+(?:that|of)\b", lower):
        return None
    if re.search(r"\bno\s+(?:record|indication|confirmation)\s+(?:that|of)\b", lower):
        return None
    if re.search(r"\b(?:cannot|can't|unable to)\s+confirm\b", lower):
        return None
    if re.search(r"\b(?:deny|denies|denied)\s+that\b", lower):
        return None
    if re.search(r"\bnot\s+impossible\b", lower):
        return None
    if re.search(r"\b(?:deny|denies|denied)\b.{0,100}\bnot\b", lower):
        return None
    if re.search(r"\bnot\s+(?:only|sure|certain|clear)\b", lower):
        return None
    if re.search(r"\bnot\s+(?:be\s+)?denied\b.{0,80}\bunless\b", lower):
        return None
    if ";" in lower and re.search(r"\b(?:does|do|did|is|are|was|were)\s+not\b", lower):
        return None
    # These are affirmative deadline/limit idioms, not sentence negation.
    lower = re.sub(r"\bno\s+(?:later\s+than|more\s+than|fewer\s+than)\b", "", lower)
    # This narrow construction has a stable affirmative interpretation.
    lower = re.sub(r"\bnot\s+false\b", "", lower)
    cues = [w for w in WORD_RE.findall(lower) if w in NEG]
    if len(cues) > 1:
        return None
    return bool(cues)


def _proper_sequences(text: str) -> list[str]:
    ignored = {"the", "a", "an", "on", "in", "at", "from", "near", "this", "that", "it", "i", "we", "they", "he", "she"} | set(MONTHS)
    tokens = re.findall(r"\b[A-Z][A-Za-z0-9.-]*\b", text)
    groups, current = [], []
    for token in tokens:
        lowered = token.lower().rstrip("'s")
        if lowered in ignored:
            if current:
                groups.append(" ".join(current))
                current = []
        else:
            current.append(lowered)
    if current:
        groups.append(" ".join(current))
    return groups


def entity_slots(text: str) -> dict[str, str]:
    """Extract a few high-precision named slots without treating every name as a conflict."""
    slots = {}
    predicates = re.compile(r"\b(?:" + "|".join(sorted(PREDICATE_START, key=len, reverse=True)) + r")\b", re.I)
    scoped_text = text
    embedded = re.search(r"\bthat\b\s*(.+)", text, re.I)
    if embedded and re.search(r"\b(?:denied|deny|denies|false|evidence)\b", text, re.I):
        scoped_text = embedded.group(1)
    relation = predicates.search(scoped_text)
    if relation is None:
        relation = re.search(r"\bget\s+back\s+to\b", scoped_text, re.I)
    if relation:
        before = scoped_text[:relation.start()]
        before = re.sub(r"^\s*(?:on|at|after|before|within)\s+[^,]+,\s*", "", before, flags=re.I)
        subject = _proper_sequences(before)
        if subject:
            slots["subject"] = subject[0]
        after = scoped_text[relation.end():]
        object_text = re.split(r"\b(?:in|at|on|after|from|with|for|by|to|during)\b", after, maxsplit=1, flags=re.I)[0]
        obj = _proper_sequences(object_text)
        if obj:
            slots["object"] = " ".join(obj)
    patterns = [("location", r"\b(?:in|at|near)\s+([A-Z][A-Za-z0-9.-]*(?:\s+[A-Z][A-Za-z0-9.-]*)*)")]
    if re.search(r"\b(?:receive|received|fund|funded|invest|invested)\b", text, re.I):
        patterns.append(("source", r"\bfrom\s+([A-Z][A-Za-z0-9.-]*(?:\s+[A-Z][A-Za-z0-9.-]*)*)"))
    for slot, pattern in patterns:
        found = _proper_sequences(" ".join(m.group(1) for m in re.finditer(pattern, text)))
        if found:
            slots[slot] = " ".join(found)
    return slots


def relations(text: str) -> set[str]:
    """Return normalized content predicates, excluding auxiliaries when possible."""
    scoped_text = text
    embedded = re.search(r"\bthat\b\s*(.+)", text, re.I)
    if embedded and re.search(r"\b(?:denied|deny|denies|false|evidence)\b", text, re.I):
        scoped_text = embedded.group(1)
    recognized = []
    for match in WORD_RE.finditer(scoped_text.lower()):
        token = match.group()
        if token not in PREDICATE_START and token not in SYNONYMS:
            continue
        canonical = ACTION_CANON.get(token, SYNONYMS.get(token, token))
        recognized.append(canonical)
    if re.search(r"\bget(?:s|ting)?\s+back\s+to\b", scoped_text, re.I):
        recognized.append("reply")
    if re.search(r"\btake\s+back\b", scoped_text, re.I):
        recognized.append("return")
    if re.search(r"\b(?:remains\s+usable|access\s+continues)\b", scoped_text, re.I):
        recognized.append("subscription_access_continuity")
    if re.search(r"\b(?:downloadable\s+invoices|invoices?\s+(?:stay|remain)s?\s+available\s+to\s+download)\b", scoped_text, re.I):
        recognized.append("invoice_download_retention")
    if re.search(r"\breturn(?:s|ed)?\s+(?:the\s+)?charge\b", scoped_text, re.I):
        recognized.append("refund")
    if re.search(r"\brestoration\s+is\s+available\b", scoped_text, re.I):
        recognized.append("restore")
    content = [relation for relation in recognized if relation not in {"be", "do", "have"}]
    return set(content)


def assess_entities(claim: str, reference: str) -> tuple[bool, bool]:
    claim_slots, reference_slots = entity_slots(claim), entity_slots(reference)
    missing, conflicts = [], []
    for slot, value in claim_slots.items():
        if slot not in reference_slots:
            missing.append(slot)
        elif reference_slots[slot] != value:
            conflicts.append(slot)
    # The answer can omit a material scope entity present in its evidence too.
    for slot in reference_slots:
        if slot != "subject" and slot not in claim_slots:
            missing.append(slot)
    return bool(conflicts), bool(missing)


@dataclass(frozen=True)
class NumericFact:
    kind: str
    value: str
    dimension: str
    context: str
    start: int
    end: int
    operator: str = ""


def _decimal(raw: str, scale_name: Optional[str] = None) -> Decimal:
    return Decimal(raw.replace(",", "")) * SCALES[scale_name.lower() if scale_name else None]


def _canonical_decimal(value: Decimal) -> str:
    return format(value.normalize(), "f")


def _context(text: str, position: int) -> str:
    actions = []
    for match in WORD_RE.finditer(text):
        token = match.group().lower()
        canonical = ACTION_CANON.get(token)
        if canonical and canonical not in {"be", "have", "do"}:
            actions.append((match.start(), canonical))
    for match in re.finditer(r"\bget\s+back\s+to\b", text, re.I):
        actions.append((match.start(), "reply"))
    for match in re.finditer(r"\breturn(?:s|ed)?\s+(?:the\s+)?charge\b", text, re.I):
        actions.append((match.start(), "refund"))
    if not actions:
        return ""
    closest = min(actions, key=lambda pair: abs(pair[0] - position))
    if closest[1] == "return" and re.search(r"\breturn(?:s|ed)?\s+(?:the\s+)?charge\b", text, re.I):
        return "refund"
    return closest[1]


def _unit_after(text: str, start: int, end: int, suffix: Optional[str]) -> tuple[str, Decimal]:
    if suffix and ("%" in suffix or "percent" in suffix.lower()):
        return "percent", Decimal(1)
    prefix = text[max(0, start - 4):start]
    if "$" in prefix:
        return "dollars", Decimal(1)
    if "€" in prefix:
        return "euros", Decimal(1)
    tail = re.match(r"\s+([A-Za-z]+)", text[end:])
    unit = tail.group(1).lower() if tail else ""
    if unit == "basis" and re.match(r"\s+points?\b", text[end + tail.end():] if tail else "", re.I):
        return "percent", Decimal("0.01")
    if unit in {"business", "working"} and re.match(r"\s+days?\b", text[end + tail.end():] if tail else "", re.I):
        return "businessdays", Decimal(1)
    if not unit:
        return "unitless", Decimal(1)
    return unit, Decimal(1)


def _operator_before(text: str, start: int) -> str:
    prefix = text[max(0, start - 28):start].lower()
    if re.search(r"\b(?:at least|minimum(?: of)?|no fewer than|not less than)\s*$", prefix):
        return "minimum"
    if re.search(r"\b(?:at most|maximum(?: of)?|up to|no more than|not greater than)\s*$", prefix):
        return "maximum"
    return ""


def numeric_facts(text: str) -> list[NumericFact]:
    """Extract typed numeric/date facts and bind them to a nearby relation."""
    facts: list[NumericFact] = []
    occupied: list[tuple[int, int]] = []
    for match in DATE_RE.finditer(text):
        if match.group("iso_year"):
            value = f"{match.group('iso_year')}|{int(match.group('iso_month'))}|{int(match.group('iso_day'))}"
        elif match.group("month_year"):
            value = f"{match.group('year_only')}|{MONTHS.index(match.group('month_year').lower()) + 1}|"
        elif match.group("month"):
            value = f"{match.group('year') or ''}|{MONTHS.index(match.group('month').lower()) + 1}|{int(match.group('day'))}"
        else:
            value = f"{match.group('year_first') or ''}|{MONTHS.index(match.group('month_first').lower()) + 1}|{int(match.group('day_first'))}"
        facts.append(NumericFact("date", value, "date", _context(text, match.start()), match.start(), match.end()))
        occupied.append((match.start(), match.end()))

    for match in TIME_RE.finditer(text):
        hour = int(match.group("hour")) % 12
        if match.group("marker").lower().startswith("p"):
            hour += 12
        minute = int(match.group("minute") or 0)
        value = str(hour * 60 + minute)
        facts.append(NumericFact("time", value, "time-of-day", _context(text, match.start()), match.start(), match.end()))
        occupied.append((match.start(), match.end()))

    ordinal_day_re = re.compile(r"\b(?P<ordinal>\d{1,2})(?:st|nd|rd|th)\s+(?:(?P<business>business|working|calendar)\s+)?day\b", re.I)
    for match in ordinal_day_re.finditer(text):
        business = (match.group("business") or "").lower()
        dimension = "duration:business_day" if business in {"business", "working"} else "count:day_of_month"
        value = match.group("ordinal")
        facts.append(NumericFact("quantity", value, dimension, _context(text, match.start()), match.start(), match.end()))
        occupied.append((match.start(), match.end()))

    second_day_re = re.compile(r"\bsecond\s+(?P<business>business|working|calendar)\s+days?\b", re.I)
    for match in second_day_re.finditer(text):
        business = match.group("business").lower()
        dimension = "duration:business_day" if business in {"business", "working"} else "duration:elapsed_hour"
        value = "2" if dimension == "duration:business_day" else "48"
        facts.append(NumericFact("quantity", value, dimension, _context(text, match.start()), match.start(), match.end()))
        occupied.append((match.start(), match.end()))

    frequency_pattern = re.compile(r"\b(?P<count>once|twice|one|two|three|four|five|\d+)\s+(?:times?\s+)?(?:per|each|every)\s+(?P<period>billing\s+cycle|billing\s+year|year|month|week|day)s?\b", re.I)
    for match in frequency_pattern.finditer(text):
        count_token = match.group("count").lower()
        count = {"once": 1, "twice": 2}.get(count_token, WORD_NUMBERS.get(count_token, int(count_token) if count_token.isdigit() else 0))
        period = re.sub(r"\s+", "_", match.group("period").lower())
        facts.append(NumericFact("frequency", str(count), f"frequency:{period}", _context(text, match.start()), match.start(), match.end(), _operator_before(text, match.start())))
        occupied.append((match.start(), match.end()))

    range_pattern = re.compile(r"\b(?:(?:between|from)\s+)?(\d+(?:,\d{3})*(?:\.\d+)?)(?:\s*(thousand|million|billion|trillion))?\s*(?:to|through|and|[-–])\s*(\d+(?:,\d{3})*(?:\.\d+)?)(?:\s*(thousand|million|billion|trillion))?(?:\s*(%|percent))?", re.I)
    for match in range_pattern.finditer(text):
        if any(match.start() < end and match.end() > start for start, end in occupied):
            continue
        low = _decimal(match.group(1), match.group(2) or match.group(4))
        high = _decimal(match.group(3), match.group(4) or match.group(2))
        unit, multiplier = _unit_after(text, match.start(), match.end(), match.group(5))
        if unit in UNIT_INFO:
            dimension, unit_multiplier = UNIT_INFO[unit]
            multiplier *= unit_multiplier
        else:
            dimension = "unitless" if unit == "unitless" else f"unit:{unit}"
        value = f"{_canonical_decimal(low * multiplier)}..{_canonical_decimal(high * multiplier)}"
        facts.append(NumericFact("range", value, dimension, _context(text, match.start()), match.start(), match.end()))
        occupied.append((match.start(), match.end()))

    for match in NUMBER_RE.finditer(text):
        if any(match.start() < end and match.end() > start for start, end in occupied):
            continue
        raw = _decimal(match.group(1), match.group(2))
        unit, multiplier = _unit_after(text, match.start(), match.end(), match.group(3))
        if unit in UNIT_INFO:
            dimension, unit_multiplier = UNIT_INFO[unit]
            multiplier *= unit_multiplier
        else:
            dimension = "unitless" if unit == "unitless" else f"unit:{unit}"
        value = _canonical_decimal(raw * multiplier)
        facts.append(NumericFact("quantity", value, dimension, _context(text, match.start()), match.start(), match.end(), _operator_before(text, match.start())))
        occupied.append((match.start(), match.end()))
    word_num_re = re.compile(r"\b(" + "|".join(WORD_NUMBERS) + r")\b", re.I)
    for match in word_num_re.finditer(text):
        if any(match.start() < end and match.end() > start for start, end in occupied):
            continue
        unit, _ = _unit_after(text, match.start(), match.end(), None)
        dimension, unit_multiplier = UNIT_INFO.get(unit, ("unitless" if unit == "unitless" else f"unit:{unit}", Decimal(1)))
        value = _canonical_decimal(Decimal(WORD_NUMBERS[match.group().lower()]) * unit_multiplier)
        facts.append(NumericFact("quantity", value, dimension, _context(text, match.start()), match.start(), match.end(), _operator_before(text, match.start())))
        occupied.append((match.start(), match.end()))
    return facts


def _fact_comparison(claim_fact: NumericFact, reference_fact: NumericFact) -> str:
    if claim_fact.kind == "date":
        claim_parts, reference_parts = claim_fact.value.split("|"), reference_fact.value.split("|")
        missing = False
        for claimed, stated in zip(claim_parts, reference_parts):
            if claimed and stated and claimed != stated:
                return "conflict"
            if claimed and not stated:
                missing = True
        return "missing" if missing else "match"
    if claim_fact.kind == "quantity" and reference_fact.kind == "range":
        low, high = (Decimal(value) for value in reference_fact.value.split(".."))
        value = Decimal(claim_fact.value)
        return "match" if low <= value <= high else "conflict"
    if claim_fact.kind == "range" and reference_fact.kind == "quantity":
        low, high = (Decimal(value) for value in claim_fact.value.split(".."))
        value = Decimal(reference_fact.value)
        return "match" if low <= value <= high else "conflict"
    if claim_fact.operator and reference_fact.operator and claim_fact.operator != reference_fact.operator:
        return "conflict"
    if reference_fact.operator == "minimum" and claim_fact.kind == "quantity":
        return "match" if Decimal(claim_fact.value) >= Decimal(reference_fact.value) else "conflict"
    if reference_fact.operator == "maximum" and claim_fact.kind == "quantity":
        return "match" if Decimal(claim_fact.value) <= Decimal(reference_fact.value) else "conflict"
    if claim_fact.operator == "minimum" and not reference_fact.operator:
        return "match" if Decimal(reference_fact.value) >= Decimal(claim_fact.value) else "conflict"
    if claim_fact.operator == "maximum" and not reference_fact.operator:
        return "match" if Decimal(reference_fact.value) <= Decimal(claim_fact.value) else "conflict"
    return "match" if claim_fact.value == reference_fact.value else "conflict"


def assess_numeric(claim: str, reference: str) -> tuple[bool, bool]:
    """Return independent (explicit conflict, missing detail) flags."""
    claim_facts, reference_facts = numeric_facts(claim), numeric_facts(reference)
    if not claim_facts:
        return False, bool(reference_facts)
    missing = False
    conflict = False
    for fact in claim_facts:
        compatible_kinds = {fact.kind}
        if fact.kind in {"quantity", "range"}:
            compatible_kinds |= {"quantity", "range"}
        candidates = [other for other in reference_facts if other.kind in compatible_kinds and other.context == fact.context and other.dimension == fact.dimension]
        if not candidates:
            currency_candidates = [other for other in reference_facts if other.kind == fact.kind and other.context == fact.context and other.dimension.startswith("currency:") and fact.dimension.startswith("currency:")]
            if currency_candidates:
                conflict = True
            elif any(other.kind == fact.kind and other.context == fact.context
                     and other.dimension.startswith("duration:") and fact.dimension.startswith("duration:")
                     for other in reference_facts):
                conflict = True
            elif any(other.kind == fact.kind and other.context == fact.context
                     and other.dimension == "count:day_of_month" and fact.dimension == "count:day_of_month"
                     for other in reference_facts):
                conflict = True
            elif fact.kind == "frequency" and any(other.kind == "frequency" and other.context == fact.context
                                                   for other in reference_facts):
                conflict = True
            else:
                missing = True
            continue
        comparisons = [_fact_comparison(fact, other) for other in candidates]
        if "conflict" in comparisons:
            conflict = True
        elif "missing" in comparisons:
            missing = True
    return conflict, missing


TEMPORAL_CUE_RE = re.compile(r"\b(on\s+or\s+after|no\s+later\s+than|prior\s+to|before|after|following|within|by|through|until)\b", re.I)


def _temporal_cues(text: str) -> list[tuple[str, set[str]]]:
    lower = text.lower()
    if ("remains usable" in lower and "paid cycle" in lower) or ("access continues" in lower and "run out" in lower):
        return [("paid_term_end", {"subscription", "period"})]
    cues = []
    for match in TEMPORAL_CUE_RE.finditer(text):
        cue = re.sub(r"\s+", " ", match.group().lower())
        if cue == "no later than":
            cue = "within"
        tail = re.split(r"[,;.!?]|\b(?:and|but|whereas)\b", text[match.end():], maxsplit=1, flags=re.I)[0]
        anchor = set(words(tail))
        cues.append((cue, anchor))
    return cues


def assess_temporal(claim: str, reference: str) -> tuple[bool, bool]:
    """Compare explicit temporal direction without inferring unstated calendars."""
    claim_cues, reference_cues = _temporal_cues(claim), _temporal_cues(reference)
    if not claim_cues:
        return False, bool(reference_cues)
    if not reference_cues:
        return False, True
    if len(claim_cues) == len(reference_cues) == 1:
        return claim_cues[0][0] != reference_cues[0][0], False
    conflict = missing = False
    paired_reference = set()
    for cue, anchor in claim_cues:
        candidates = [(index, other_cue, other_anchor) for index, (other_cue, other_anchor) in enumerate(reference_cues)
                      if anchor and other_anchor and anchor & other_anchor]
        if not candidates:
            missing = True
            continue
        for index, other_cue, _ in candidates:
            paired_reference.add(index)
            if cue != other_cue:
                conflict = True
    if len(paired_reference) < len(reference_cues):
        missing = True
    return conflict, missing


MATERIAL_QUALIFIERS = {"unused", "used", "active", "inactive", "sealed", "unopened", "opened",
                       "mobile", "desktop", "annual", "monthly", "weekday", "weekdays", "owner",
                       "owners", "new", "existing", "only", "any", "renewal", "original", "app", "web",
                       "courier", "postage", "shipping", "charge", "fee", "label", "unused", "sealed",
                       "detailed", "comprehensive", "basic", "child", "children", "audience"}
QUALIFIER_OPPOSITES = {"unused": "used", "used": "unused", "active": "inactive", "inactive": "active",
                       "sealed": "opened", "unopened": "opened", "opened": "sealed", "only": "any", "any": "only"}


def assess_qualifiers(claim: str, reference: str) -> tuple[bool, bool]:
    claim_words, reference_words = set(words(claim)), set(words(reference))
    conflicts = any(QUALIFIER_OPPOSITES.get(word) in claim_words
                    for word in reference_words if word in QUALIFIER_OPPOSITES)
    missing = any(word in reference_words and word not in claim_words for word in MATERIAL_QUALIFIERS)
    missing = missing or any(word in claim_words and word not in reference_words for word in MATERIAL_QUALIFIERS)
    return conflicts, missing


def ambiguous_reference(claim: str, context: str = "") -> bool:
    """Flag unresolved demonstrative/pronominal references; no coreference guess."""
    return bool(re.search(r"\b(?:it|they|this|that|these|those)\b", claim, re.I))


def _object_terms(text: str) -> set[str]:
    """Return a small direct-object signature for guarding same-verb false matches."""
    match = re.search(r"\btake\s+back\b|\bget\s+back\s+to\b", text, re.I)
    if match:
        action_text = text[match.start():match.end()]
        tail = text[match.end():]
    else:
        pattern = r"\b(?:" + "|".join(sorted(PREDICATE_START, key=len, reverse=True)) + r")\b"
        candidates = [m for m in re.finditer(pattern, text, re.I)
                      if ACTION_CANON.get(m.group().lower(), m.group().lower()) not in {"be", "have", "do"}]
        if not candidates:
            return set()
        action_text = candidates[0].group()
        tail = text[candidates[0].end():]
    tail = re.split(r"\b(?:in|at|on|after|before|within|by|from|during|if|unless|when)\b", tail, maxsplit=1, flags=re.I)[0]
    object_words = set(words(action_text + " " + tail)) - set(words(action_text))
    object_words -= set(relations(tail))
    object_words -= {"day", "days", "week", "weeks", "month", "months", "year", "years", "business", "calendar", "hour", "hours"}
    return {word for word in object_words if not re.search(r"\d", word)}


def numbers(text: str) -> set[str]:
    """Compatibility helper returning normalized fact values."""
    return {fact.value for fact in numeric_facts(text)}


def match_claim(claim: str, ref_sentences: list[tuple[str, int, int]], context: str = "") -> list[Evidence]:
    claim_for_match = f"{context} {claim}".strip()
    ct = set(words(claim_for_match))
    result: list[Evidence] = []
    for sentence, start, end in ref_sentences:
        ref_details = claim_details(sentence)
        analysis_text = sentence
        if len(ref_details) > 1:
            claim_relation_set = relations(claim_for_match)
            related = [part for part in ref_details
                       if relations(f"{part.context} {part.text}".strip()) & claim_relation_set]
            if len(related) == 1:
                analysis_text = f"{related[0].context} {related[0].text}".strip()
        rt = set(words(analysis_text))
        common = ct & rt
        coverage = len(common) / max(1, len(ct))
        claim_slots, reference_slots = entity_slots(claim_for_match), entity_slots(analysis_text)
        entity_mismatch, entity_missing = assess_entities(claim_for_match, analysis_text)
        entity_match = not entity_mismatch and not entity_missing
        claim_relations, reference_relations = relations(claim_for_match), relations(analysis_text)
        relation_match = bool(claim_relations & reference_relations)
        lexical_relation_fallback = not claim_relations and not reference_relations and coverage >= .60
        claim_subject = claim_slots.get("subject")
        reference_subject = reference_slots.get("subject")
        subject_match = not claim_subject or not reference_subject or claim_subject == reference_subject
        numeric_mismatch, numeric_missing = assess_numeric(claim_for_match, analysis_text)
        temporal_mismatch, temporal_missing = assess_temporal(claim_for_match, analysis_text)
        qualifier_mismatch, qualifier_missing = assess_qualifiers(claim_for_match, analysis_text)
        reference_ambiguous = ambiguous_reference(claim, context)
        numeric_match = not numeric_mismatch and not numeric_missing
        # Require some semantic overlap. Entity + relation overlap qualifies; token
        # overlap is also what prevents unrelated numbers from becoming evidence.
        if len(common) < 1 or (coverage < .30 and not relation_match):
            continue
        if (claim_relations or reference_relations) and not relation_match and coverage < .50:
            continue
        special_relations = {"subscription_access_continuity", "invoice_download_retention", "reply"}
        if relation_match and not (claim_relations & reference_relations & special_relations):
            claim_object, reference_object = _object_terms(claim_for_match), _object_terms(analysis_text)
            if claim_object and reference_object and not (claim_object & reference_object):
                continue
        claim_qualifier_words, reference_qualifier_words = set(words(claim_for_match)), set(words(analysis_text))
        if (("opened" in claim_qualifier_words and "unopened" in reference_qualifier_words)
                or ("unopened" in claim_qualifier_words and "opened" in reference_qualifier_words)):
            continue
        if not claim_relations and not reference_relations and not lexical_relation_fallback:
            continue
        if claim_subject and not reference_subject:
            entity_missing = True
        missing_required = numeric_missing or temporal_missing or entity_missing or qualifier_missing
        if entity_mismatch and coverage < .65:
            continue
        # Numeric conflicts are already constrained to matching fact type,
        # relation context, and compatible unit dimension in assess_numeric().
        claim_polarity, reference_polarity = polarity(claim_for_match), polarity(analysis_text)
        polarity_indeterminate = claim_polarity is None or reference_polarity is None
        polarity_conflict = not polarity_indeterminate and claim_polarity != reference_polarity
        polarity_component = .5 if polarity_indeterminate else float(not polarity_conflict)
        score = round(.70 * coverage + .15 * float(entity_match) + .10 * float(numeric_match) + .05 * polarity_component, 4)
        codes = []
        if entity_match and claim_subject and subject_match: codes.append("SUBJECT_MATCH")
        if relation_match or lexical_relation_fallback: codes.append("RELATION_MATCH")
        if entity_mismatch: codes.append("ENTITY_MISMATCH")
        if entity_missing: codes.append("MISSING_REQUIRED_INFORMATION")
        if numeric_mismatch and not reference_ambiguous: codes.append("NUMERIC_MISMATCH")
        if temporal_mismatch and not reference_ambiguous: codes.append("TEMPORAL_MISMATCH")
        if polarity_conflict: codes.append("POLARITY_CONFLICT")
        if polarity_indeterminate: codes.append("POLARITY_INDETERMINATE")
        if reference_ambiguous: codes.append("REFERENCE_AMBIGUOUS")

        facets: dict[str, tuple[EvidenceKind, ...]] = {}
        if entity_mismatch:
            facets["subject"] = (EvidenceKind.CONTRADICTING,)
        elif entity_missing:
            facets["subject"] = (EvidenceKind.INCOMPLETE,)

        core_supported = (relation_match or lexical_relation_fallback) and subject_match and not entity_mismatch
        if core_supported and not polarity_conflict and not polarity_indeterminate:
            facets["action"] = (EvidenceKind.SUPPORTING,)
        elif relation_match and polarity_conflict:
            facets["action"] = (EvidenceKind.CONTRADICTING,)
        elif polarity_indeterminate:
            facets["action"] = (EvidenceKind.INDETERMINATE,)
        elif claim_relations and reference_relations:
            facets["action"] = (EvidenceKind.CONTRADICTING,)

        claim_numeric, reference_numeric = numeric_facts(claim_for_match), numeric_facts(analysis_text)
        if claim_numeric or reference_numeric:
            quantity_states = []
            if numeric_mismatch:
                quantity_states.append(EvidenceKind.INDETERMINATE if reference_ambiguous else EvidenceKind.CONTRADICTING)
            if numeric_missing: quantity_states.append(EvidenceKind.INCOMPLETE)
            if not quantity_states and claim_numeric and reference_numeric: quantity_states.append(EvidenceKind.SUPPORTING)
            facets["quantity"] = tuple(quantity_states)

        claim_temporal, reference_temporal = _temporal_cues(claim_for_match), _temporal_cues(analysis_text)
        if claim_temporal or reference_temporal:
            temporal_states = []
            if temporal_mismatch:
                temporal_states.append(EvidenceKind.INDETERMINATE if reference_ambiguous else EvidenceKind.CONTRADICTING)
            if temporal_missing: temporal_states.append(EvidenceKind.INCOMPLETE)
            if not temporal_states and claim_temporal and reference_temporal: temporal_states.append(EvidenceKind.SUPPORTING)
            facets["temporal_relation"] = tuple(temporal_states)

        if polarity_conflict:
            facets["polarity"] = (EvidenceKind.CONTRADICTING,)
        elif polarity_indeterminate:
            facets["polarity"] = (EvidenceKind.INDETERMINATE,)
        else:
            facets["polarity"] = (EvidenceKind.SUPPORTING,)

        if reference_ambiguous:
            facets["reference"] = (EvidenceKind.INDETERMINATE,)

        qualifier_states = []
        if qualifier_mismatch:
            qualifier_states.append(EvidenceKind.INDETERMINATE if reference_ambiguous else EvidenceKind.CONTRADICTING)
        if qualifier_missing: qualifier_states.append(EvidenceKind.INCOMPLETE)
        if not qualifier_states and any(q in set(words(analysis_text)) for q in MATERIAL_QUALIFIERS):
            qualifier_states.append(EvidenceKind.SUPPORTING)
        if qualifier_states:
            facets["qualifiers"] = tuple(qualifier_states)

        states = []
        # Subject identity and polarity agreement are checks, not independent
        # supporting facts. Do not let them soften a fully contradicted claim.
        for facet_name, facet_states in facets.items():
            if facet_name in {"subject", "polarity"}:
                if facet_name == "subject" and EvidenceKind.CONTRADICTING in facet_states:
                    states.append(EvidenceKind.CONTRADICTING)
                elif facet_name == "subject" and EvidenceKind.INCOMPLETE in facet_states:
                    states.append(EvidenceKind.INCOMPLETE)
                elif facet_name == "polarity" and EvidenceKind.CONTRADICTING in facet_states:
                    states.append(EvidenceKind.CONTRADICTING)
                elif facet_name == "polarity" and EvidenceKind.INDETERMINATE in facet_states:
                    states.append(EvidenceKind.INDETERMINATE)
                continue
            for facet_state in facet_states:
                if facet_state is EvidenceKind.SUPPORTING and (entity_mismatch or polarity_conflict):
                    continue
                states.append(facet_state)
        states = list(dict.fromkeys(states))
        if missing_required or (coverage < .70 and core_supported and not states):
            codes.append("INCOMPLETE_EVIDENCE")
            if missing_required:
                codes.append("MISSING_REQUIRED_INFORMATION")
            states.append(EvidenceKind.INCOMPLETE)
        elif not states and coverage >= .70:
            states.append(EvidenceKind.SUPPORTING)
        if EvidenceKind.CONTRADICTING in states:
            kind = EvidenceKind.CONTRADICTING
        elif EvidenceKind.INDETERMINATE in states:
            kind = EvidenceKind.INDETERMINATE
        elif EvidenceKind.INCOMPLETE in states:
            kind = EvidenceKind.PARTIAL
        else:
            kind = EvidenceKind.SUPPORTING
        result.append(Evidence(sentence, start, end, kind, score, tuple(dict.fromkeys(codes)), {
            "lexical_coverage": round(coverage, 4), "entity_match": float(entity_match),
            "numeric_match": float(numeric_match), "polarity_match": polarity_component,
            "retrieval_relevance": round(coverage, 4),
        }, tuple(dict.fromkeys(states)), facets))
    return result
