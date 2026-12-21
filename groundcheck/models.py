"""Public data models used by verification and evaluation."""

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any, Optional


class Verdict(str, Enum):
    SUPPORTED = "SUPPORTED"
    PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
    UNSUPPORTED = "UNSUPPORTED"


class EvidenceKind(str, Enum):
    SUPPORTING = "supporting"
    INCOMPLETE = "incomplete"
    # Legacy primary-kind value retained for existing callers.
    PARTIAL = "partially_supporting"
    CONTRADICTING = "contradicting"
    INDETERMINATE = "indeterminate"


@dataclass(frozen=True)
class Evidence:
    text: str
    start: int
    end: int
    kind: EvidenceKind
    score: float
    reason_codes: tuple[str, ...]
    score_components: dict[str, float]
    states: tuple[EvidenceKind, ...] = ()
    facets: Optional[dict[str, tuple[EvidenceKind, ...]]] = None


@dataclass(frozen=True)
class ClaimResult:
    claim: str
    start: int
    end: int
    verdict: Verdict
    score: float
    reason_codes: tuple[str, ...]
    evidence: tuple[Evidence, ...]


@dataclass(frozen=True)
class VerificationReport:
    claims: tuple[ClaimResult, ...]
    overall_verdict: Optional[Verdict] = None


def to_dict(value: Any) -> Any:
    """Convert dataclasses/enums/tuples to JSON-compatible values."""
    if isinstance(value, Enum):
        return value.value
    if hasattr(value, "__dataclass_fields__"):
        return {k: to_dict(v) for k, v in asdict(value).items()}
    if isinstance(value, (tuple, list)):
        return [to_dict(v) for v in value]
    if isinstance(value, dict):
        return {k: to_dict(v) for k, v in value.items()}
    return value
