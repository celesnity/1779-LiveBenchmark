"""Numeric scoring used by groover-ieme-bench/script/chapter_accuracy.py."""

import math
import re
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from typing import TypedDict

from livebench.benchmarks.ie_me.dataset import Item

CHAPTER = re.compile(r"^([1-9]\d*)(?=[A-Z]?(?:\.|#|$))", re.IGNORECASE)
FINAL = re.compile(r"(?im)^[ \t]*(?:#{1,6}\s+)?(?:[-*>]\s+)?final answer\s*:")
PART = re.compile(r"\(([a-g])\)|(?:^\s*|;\s*)([a-g])[.)]\s+", re.IGNORECASE | re.MULTILINE)
NUMBER = r"[+-]?(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+)(?:e[+-]?\d+)?"
VALUE = re.compile(rf"(?<![\w.])({NUMBER})(?:\s*/\s*({NUMBER})(?!\w))?\s*(\\?%|percent\b)?", re.I)
POWER = re.compile(r"\s*(?:\\times|×)\s*10\s*\^\s*\{?([+-]?\d+)\}?")


def final_parts(answer: str) -> dict[str, str]:
    plain = answer.replace("**", "").replace("__", "").replace("−", "-")
    markers = list(FINAL.finditer(plain))
    if not markers:
        return {}
    final = plain[markers[-1].end() :].strip()
    labels = list(PART.finditer(final))
    if not labels:
        return {"a": final}
    parts: dict[str, str] = {}
    for i, label in enumerate(labels):
        end = labels[i + 1].start() if i + 1 < len(labels) else len(final)
        parts.setdefault((label[1] or label[2]).lower(), final[label.end() : end].strip())
    return parts


def numeric_value(text: str, unit: str) -> float | None:
    text = re.sub(r"_\{[^}]+\}|_\w+", "", text)
    match = VALUE.search(POWER.sub(r"e\1", text))
    if match is None:
        return None
    value = float(match[1].replace(",", ""))
    percent_unit = unit.strip().lower() in {"%", "percent", "percentage"}
    if match[2] is not None:
        divisor = float(match[2].replace(",", ""))
        if divisor == 0:
            return None
        value /= divisor
    if match[3] and not percent_unit:
        value /= 100
    elif match[2] is not None and unit.strip() == "%":
        value *= 100
    return value if math.isfinite(value) else None


def numeric_counts(item: Item, answer: str) -> tuple[int, int, int]:
    observed = final_parts(answer)
    correct = total = unparsed = 0
    for part in item.parts:
        if isinstance(part.value, str):
            continue
        total += 1
        value = numeric_value(observed.get(part.part.lower(), ""), part.unit)
        tolerance = item.rel_tolerance * (abs(part.value) or 1)
        if value is None:
            unparsed += 1
        elif abs(value - part.value) <= tolerance:
            correct += 1
    return correct, total, unparsed


def chapter_of(item_id: str) -> int:
    match = CHAPTER.match(item_id)
    if match is None:
        raise ValueError(f"Cannot extract a chapter from item ID {item_id!r}")
    return int(match[1])


class ChapterAccuracy(TypedDict):
    chapter: int
    responses: int
    dataset_questions: int
    questions_scored: int
    questions_correct: int
    parts_scored: int
    parts_correct: int
    parts_unparsed: int
    whole_accuracy_pct: float | None
    part_accuracy_pct: float | None


def percent(correct: int, total: int) -> float | None:
    return round(100 * correct / total, 4) if total else None


def chapter_accuracy(
    items: Sequence[Item],
    answers: Mapping[str, str],
    counts_by_item: Mapping[str, tuple[int, int, int]],
) -> list[ChapterAccuracy]:
    totals: dict[int, Counter[str]] = defaultdict(Counter)
    for item in items:
        chapter = totals[chapter_of(item.id)]
        correct, parts, unparsed = counts_by_item[item.id]
        whole = parts == len(item.parts) and parts > 0
        chapter["responses"] += item.id in answers
        chapter["dataset_questions"] += 1
        chapter["questions_scored"] += whole
        chapter["questions_correct"] += whole and correct == parts
        chapter["parts_scored"] += parts
        chapter["parts_correct"] += correct
        chapter["parts_unparsed"] += unparsed
    return [
        ChapterAccuracy(
            chapter=chapter,
            responses=c["responses"],
            dataset_questions=c["dataset_questions"],
            questions_scored=c["questions_scored"],
            questions_correct=c["questions_correct"],
            parts_scored=c["parts_scored"],
            parts_correct=c["parts_correct"],
            parts_unparsed=c["parts_unparsed"],
            whole_accuracy_pct=percent(c["questions_correct"], c["questions_scored"]),
            part_accuracy_pct=percent(c["parts_correct"], c["parts_scored"]),
        )
        for chapter, c in sorted(totals.items())
    ]
