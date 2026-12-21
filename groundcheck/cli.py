"""Command-line interface for GroundCheck."""

import argparse
import json
from pathlib import Path

from .models import to_dict
from .verify import verify


def format_report(report) -> str:
    lines = ([f"Overall verdict: {report.overall_verdict.value}"]
             if report.overall_verdict is not None else [])
    for i, claim in enumerate(report.claims, 1):
        lines.append(f"{i}. [{claim.verdict.value}] {claim.claim}")
        lines.append(f"   Matching score: {claim.score:.4f} | Reasons: {', '.join(claim.reason_codes)}")
        if claim.evidence:
            for ev in claim.evidence:
                states = ",".join(state.value for state in ev.states) or ev.kind.value
                lines.append(f"   - {ev.kind.value} [{states}] ({ev.score:.4f}; components={ev.score_components}): {ev.text!r} [{ev.start}:{ev.end}]")
                if ev.facets:
                    facets = "; ".join(f"{name}={','.join(state.value for state in states)}"
                                        for name, states in ev.facets.items() if states)
                    if facets:
                        lines.append(f"     Facets: {facets}")
        else:
            lines.append("   - No relevant evidence found.")
    return "\n".join(lines) if lines else "No claims found."


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Verify answer claims against a plain text reference.")
    parser.add_argument("reference", type=Path, help="Path to reference text")
    parser.add_argument("answer", type=Path, help="Path to answer text")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args(argv)
    try:
        report = verify(args.reference.read_text(encoding="utf-8"), args.answer.read_text(encoding="utf-8"))
    except OSError as exc:
        parser.error(str(exc))
    print(json.dumps(to_dict(report), indent=2, ensure_ascii=False) if args.json else format_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
