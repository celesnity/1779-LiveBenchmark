"""Run the registered evaluator against complete, versioned response artifacts."""

import math
from collections.abc import Sequence
from pathlib import Path

from filelock import FileLock

from livebench.artifacts import read_responses, read_run, write_json
from livebench.contracts import Benchmark, Evaluation, Response
from livebench.datasets import checksum, fetch, load_items
from livebench.metrics import check_aggregate, check_topics
from livebench.registry import Registry, Release


def check_evaluation(
    value: Evaluation,
    release: Release,
    item_ids: set[str],
    responses_hash: str,
) -> None:
    if value.responses_sha256 != responses_hash:
        raise ValueError("The evaluation and response file checksums differ")
    grade_ids = {grade.id for grade in value.grades}
    if grade_ids != item_ids or len(value.grades) != len(item_ids):
        raise ValueError("Evaluation must contain exactly one grade per dataset item")
    check_aggregate(value.metrics, release.manifest, len(item_ids))
    check_topics(value.topics, release.manifest, len(item_ids))


def response_timings(rows: Sequence[Response], manifest: Benchmark) -> dict[str, float]:
    """Compute the response percentiles defined by this release."""
    seconds = sorted(row.seconds for row in rows)
    result = {}
    for key, fraction in (("median-seconds", 0.5), ("p95-seconds", 0.95)):
        if key not in manifest.metrics or not seconds:
            continue
        index = (len(seconds) - 1) * fraction
        lo, hi = math.floor(index), math.ceil(index)
        result[key] = seconds[lo] + (seconds[hi] - seconds[lo]) * (index - lo)
    return result


def evaluate_run(registry: Registry, directory: Path, dataset_file: Path | None) -> Path:
    with FileLock(directory / ".lock", timeout=0):
        run = read_run(directory)
        release = registry.resolve(run.selection.benchmark, run.selection.version)
        evaluator = release.evaluator
        if evaluator is None:
            raise ValueError(
                "The official evaluator is pending for this benchmark release. "
                "Keep the saved run for evaluation once it is available."
            )
        if run.selection != release.selection(run.selection.split):
            raise ValueError("Run metadata does not match the benchmark manifest")
        path = fetch(release, run.selection, local_file=dataset_file)
        items = load_items(release, run.selection, path)
        log = directory / "responses.jsonl"
        responses = read_responses(log)
        ids = {item.id for item in items}
        if {row.id for row in responses} != ids:
            raise ValueError("Resume the run to finish all responses before evaluation")
        digest = checksum(log)
        response_by_id = {row.id: row for row in responses}
        evaluation = evaluator.evaluate(run, items, [response_by_id[i.id] for i in items], digest)
        if evaluation.selection != run.selection:
            raise ValueError("Evaluation selection does not match the run")
        if (evaluation.protocol, evaluation.evaluator_version) != (
            evaluator.protocol,
            evaluator.version,
        ):
            raise ValueError("Evaluation uses an unexpected grading protocol or evaluator version")
        metrics = evaluation.metrics | response_timings(responses, release.manifest)
        evaluation = evaluation.model_copy(update={"metrics": metrics})
        check_evaluation(evaluation, release, ids, digest)
        output = directory / "evaluation.json"
        write_json(output, evaluation)
        return output
