#!/usr/bin/env python3
"""Validate a podcast cut plan before submitting it to BaoCut.

The input is a JSON object with a ``cuts`` array, or the array itself.
Each cut uses source-asset seconds and has the shape
``{"from": 12.3, "to": 13.0, "ref": "filler-0001"}``.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple


def finite_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def load_cuts(path: Path) -> List[Any]:
    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if isinstance(payload, dict):
        cuts = payload.get("cuts")
    else:
        cuts = payload
    if not isinstance(cuts, list):
        raise ValueError("JSON must be an array or an object containing a cuts array")
    return cuts


def validate(
    cuts: Sequence[Any],
    source_duration: float,
    max_delete_ratio: float,
    require_ref: bool,
) -> Tuple[Dict[str, Any], List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []
    normalised: List[Tuple[float, float, int]] = []
    seen_refs: Dict[str, int] = {}

    for index, cut in enumerate(cuts):
        label = "cuts[%d]" % index
        if not isinstance(cut, dict):
            errors.append("%s must be an object" % label)
            continue

        start = cut.get("from")
        end = cut.get("to")
        if not finite_number(start) or not finite_number(end):
            errors.append("%s.from and %s.to must be finite numbers" % (label, label))
            continue

        start_value = float(start)
        end_value = float(end)
        if start_value < 0 or end_value <= 0:
            errors.append("%s times must be non-negative" % label)
        if start_value >= end_value:
            errors.append("%s.from must be less than %s.to" % (label, label))
        if end_value > source_duration:
            errors.append(
                "%s.to %.6f exceeds source duration %.6f"
                % (label, end_value, source_duration)
            )

        ref = cut.get("ref")
        if ref is None:
            if require_ref:
                errors.append("%s.ref is required for a traceable podcast plan" % label)
        elif not isinstance(ref, str) or not ref.strip():
            errors.append("%s.ref must be a non-empty string when present" % label)
        else:
            clean_ref = ref.strip()
            if clean_ref in seen_refs:
                errors.append(
                    "%s.ref %r duplicates cuts[%d]"
                    % (label, clean_ref, seen_refs[clean_ref])
                )
            else:
                seen_refs[clean_ref] = index

        if start_value < end_value and end_value <= source_duration:
            normalised.append((start_value, end_value, index))

    normalised.sort(key=lambda item: (item[0], item[1], item[2]))
    previous_end: Optional[float] = None
    previous_index: Optional[int] = None
    for start, end, index in normalised:
        if previous_end is not None and start < previous_end:
            errors.append(
                "cuts[%d] overlaps cuts[%d]: %.6f < %.6f"
                % (index, previous_index, start, previous_end)
            )
        previous_end = end
        previous_index = index

    ordered_input = [
        float(cut["from"])
        for cut in cuts
        if isinstance(cut, dict)
        and finite_number(cut.get("from"))
        and finite_number(cut.get("to"))
        and float(cut["from"]) < float(cut["to"])
    ]
    if ordered_input != sorted(ordered_input):
        errors.append("cuts must be supplied in ascending source-time order")

    deleted = sum(end - start for start, end, _ in normalised)
    remaining = max(0.0, source_duration - deleted)
    ratio = deleted / source_duration if source_duration > 0 else 0.0
    if ratio > max_delete_ratio:
        errors.append(
            "deleted ratio %.3f exceeds allowed maximum %.3f"
            % (ratio, max_delete_ratio)
        )
    if cuts and ratio == 0:
        warnings.append("no valid deletion seconds were found")

    summary = {
        "ok": not errors,
        "cutCount": len(cuts),
        "validCutCount": len(normalised),
        "deletedSeconds": round(deleted, 6),
        "deletedRatio": round(ratio, 6),
        "remainingSeconds": round(remaining, 6),
        "sourceDurationSeconds": round(source_duration, 6),
        "maxDeleteRatio": max_delete_ratio,
        "errors": errors,
        "warnings": warnings,
    }
    return summary, errors, warnings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate a source-time podcast cut plan before BaoCut addCuts."
    )
    parser.add_argument("plan", type=Path, help="JSON plan containing a cuts array")
    parser.add_argument(
        "--source-duration",
        required=True,
        type=float,
        help="source asset duration in seconds",
    )
    parser.add_argument(
        "--max-delete-ratio",
        type=float,
        default=0.40,
        help="maximum deleted fraction of the source (default: 0.40)",
    )
    parser.add_argument(
        "--allow-missing-ref",
        action="store_true",
        help="allow cuts without a stable ref (not recommended for editorial review)",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if not math.isfinite(args.source_duration) or args.source_duration <= 0:
        print("source duration must be a positive finite number", file=sys.stderr)
        return 2
    if (
        not math.isfinite(args.max_delete_ratio)
        or args.max_delete_ratio < 0
        or args.max_delete_ratio > 1
    ):
        print("max delete ratio must be between 0 and 1", file=sys.stderr)
        return 2

    try:
        cuts = load_cuts(args.plan)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print("failed to read plan: %s" % exc, file=sys.stderr)
        return 2

    summary, errors, _warnings = validate(
        cuts,
        source_duration=args.source_duration,
        max_delete_ratio=args.max_delete_ratio,
        require_ref=not args.allow_missing_ref,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if not errors else 2


if __name__ == "__main__":
    raise SystemExit(main())
