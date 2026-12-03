"""Use the numeric report and external grade-count format of the private pipeline."""

import json
from collections import defaultdict
from collections.abc import Sequence
from hashlib import sha256
from pathlib import Path
from statistics import mean, median, pstdev, quantiles
from typing import TypedDict

from filelock import FileLock

from livebench.artifacts import atomic_write
from livebench.benchmarks.ie_me.dataset import Item
from livebench.benchmarks.ie_me.numeric import chapter_accuracy, chapter_of, numeric_counts, percent
from livebench.contracts import Evaluation, Grade, Response, Run, TopicResult
from livebench.evaluation import read_saved_run
from livebench.registry import DatasetItem, Registry


def ie_me_items(items: Sequence[DatasetItem]) -> list[Item]:
    result = [item for item in items if isinstance(item, Item)]
    if len(result) != len(items):
        raise ValueError("Source scoring is available for IE/ME dataset items")
    return result


def read_grade_counts(data: bytes, items: Sequence[Item]) -> dict[str, tuple[int, int]]:
    rows = json.loads(data.decode("utf-8-sig"))
    if not isinstance(rows, list):
        raise ValueError("Source grade file must contain a JSON array")
    expected = {item.id: len(item.parts) for item in items}
    grades: dict[str, tuple[int, int]] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Each source grade must be an object")
        item_id = row.get("id")
        if not isinstance(item_id, str) or item_id not in expected or item_id in grades:
            raise ValueError(f"Unknown or repeated grade: {item_id!r}")
        correct, total = row.get("parts_correct"), row.get("parts_total")
        if (
            type(correct) is not int
            or type(total) is not int
            or not 0 <= correct <= total
            or total != expected[item_id]
        ):
            raise ValueError(f"{item_id}: invalid source grade part counts")
        grades[item_id] = (correct, total)
    if grades.keys() != expected.keys():
        raise ValueError("Source grades must cover exactly the saved response IDs")
    return grades


def response_time_stats(times: list[float]) -> dict[str, float | int]:
    """Same population statistics, inclusive percentiles and rounding as cal_latency.py."""
    if len(times) == 1:
        p90 = p95 = times[0]
    else:
        cut_points = quantiles(times, n=100, method="inclusive")
        p90, p95 = cut_points[89], cut_points[94]
    return {
        "count": len(times),
        "mean_seconds": round(mean(times), 4),
        "std_dev_seconds": round(pstdev(times), 4),
        "min_seconds": min(times),
        "median_seconds": round(median(times), 4),
        "p90_seconds": round(p90, 4),
        "p95_seconds": round(p95, 4),
        "max_seconds": max(times),
    }


def evaluate_numeric_run(registry: Registry, directory: Path, dataset_file: Path | None) -> Path:
    with FileLock(directory / ".lock", timeout=0):
        saved = read_saved_run(registry, directory, dataset_file)
        items = ie_me_items(saved.items)
        if not saved.responses:
            raise ValueError("No saved responses to score")
        answers = {response.id: response.answer for response in saved.responses}
        counts = {item.id: numeric_counts(item, answers.get(item.id, "")) for item in items}
        by_chapter: dict[int, list[float]] = defaultdict(list)
        for response in saved.responses:
            by_chapter[chapter_of(response.id)].append(response.seconds)
        chapters = [
            {
                **row,
                "response_time": (
                    response_time_stats(times)
                    if (times := by_chapter.get(row["chapter"]))
                    else None
                ),
            }
            for row in chapter_accuracy(items, answers, counts)
        ]
        report = {
            "run": directory.name,
            "standard_deviation": "population",
            "percentile_method": "linear interpolation over the observed range",
            "chapter_accuracy_method": "numeric_final_answers",
            "selection": saved.run.selection.model_dump(mode="json"),
            "responses_sha256": saved.responses_sha256,
            "models": [
                {
                    "model": saved.run.settings.model,
                    "source_files": ["responses.jsonl"],
                    **response_time_stats([row.seconds for row in saved.responses]),
                    "chapters": chapters,
                }
            ],
        }
        output = directory / "numeric-report.json"
        atomic_write(output, json.dumps(report, indent=2) + "\n")
        return output


class IEMEEvaluator:
    protocol = "ieme-source-grade-counts-v1"
    version = "1.0.0"

    def __init__(self, grades_file: Path | None = None) -> None:
        self.grades_file = grades_file

    def evaluate(
        self,
        run: Run,
        items: Sequence[DatasetItem],
        responses: Sequence[Response],
        responses_sha256: str,
    ) -> Evaluation:
        if self.grades_file is None:
            raise ValueError(
                "Provide the source grade file with --grades-file, choose --judge-model, "
                "or use --numeric-only"
            )
        source_items = ie_me_items(items)
        data = self.grades_file.read_bytes()
        judged = read_grade_counts(data, source_items)
        return Evaluation(
            selection=run.selection,
            protocol=self.protocol,
            evaluator_version=self.version,
            responses_sha256=responses_sha256,
            source_grades_sha256=sha256(data).hexdigest(),
            **score_parts(source_items, responses, judged),
        )


class ScoredParts(TypedDict):
    grades: list[Grade]
    metrics: dict[str, float]
    topics: list[TopicResult]


def score_parts(
    items: Sequence[Item], responses: Sequence[Response], judged: dict[str, tuple[int, int]]
) -> ScoredParts:
    answers = {row.id: row.answer for row in responses}
    numeric = {item.id: numeric_counts(item, answers[item.id]) for item in items}
    grades = []
    for item in items:
        correct, total = judged[item.id]
        numeric_correct, numeric_total, unparsed = numeric[item.id]
        grades.append(
            Grade(
                id=item.id,
                metrics={
                    "parts-correct": correct,
                    "parts-total": total,
                    "numeric-correct": numeric_correct,
                    "numeric-total": numeric_total,
                    "numeric-unparsed": unparsed,
                },
            )
        )
    complete = sum(correct == total for correct, total in judged.values())
    metrics: dict[str, float] = {
        "fully-correct": float(complete),
        "whole": 100 * complete / len(items),
        "judged-parts": 100
        * sum(c for c, _ in judged.values())
        / sum(t for _, t in judged.values()),
    }
    if (
        numeric_percentage := percent(
            sum(c for c, _, _ in numeric.values()), sum(t for _, t, _ in numeric.values())
        )
    ) is not None:
        metrics["numeric-parts"] = numeric_percentage
    topics = [
        TopicResult(
            id=str(row["chapter"]),
            label=f"Chapter {row['chapter']}",
            items=row["dataset_questions"],
            metrics={
                key: value
                for key, value in (
                    ("whole", row["whole_accuracy_pct"]),
                    ("parts", row["part_accuracy_pct"]),
                )
                if value is not None
            },
        )
        for row in chapter_accuracy(items, answers, numeric)
    ]
    return ScoredParts(grades=grades, metrics=metrics, topics=topics)
