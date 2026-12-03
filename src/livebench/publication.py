"""Validate score artifacts and export the catalog consumed by the static site."""

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

from filelock import FileLock
from pydantic import HttpUrl

from livebench.artifacts import atomic_write, read_responses, read_run, write_json
from livebench.contracts import (
    Evaluation,
    Evidence,
    EvidenceFile,
    Result,
)
from livebench.datasets import checksum, fetch, load_items
from livebench.evaluation import check_evaluation
from livebench.metrics import check_aggregate, check_topics
from livebench.registry import Registry, Release

IMMUTABLE_PATH = re.compile(r"/(?:resolve|raw)/[0-9a-f]{40}/|^/[^/]+/[^/]+/[0-9a-f]{40}/")


def check_evidence(evidence: Evidence) -> None:
    for file in (evidence.responses, evidence.grades):
        url = file.url
        if url.scheme != "https" or url.username or url.password or url.query or url.fragment:
            raise ValueError(
                "Use a public HTTPS artifact URL without credentials, query or fragment"
            )
        hosts = {"huggingface.co", "raw.githubusercontent.com"}
        if url.host not in hosts or not IMMUTABLE_PATH.search(url.path or ""):
            raise ValueError("Use a full commit SHA in a Hugging Face or raw GitHub file URL")


def safe_endpoint(url: HttpUrl) -> None:
    if url.username or url.password or url.query or url.fragment:
        raise ValueError("Endpoint URLs cannot contain credentials, query parameters or fragments")


def result_id(result: Result) -> str:
    if result.run is None:
        raise ValueError("Submission requires run metadata")
    settings = result.run.settings.model_dump(mode="json")
    key = json.dumps([result.protocol, settings], sort_keys=True, separators=(",", ":"))
    return "run-" + hashlib.sha256(key.encode()).hexdigest()[:24]


def check_result(result: Result, release: Release) -> None:
    manifest = release.manifest
    split = manifest.ranking_split
    if result.selection != release.selection(split) or result.items != manifest.splits[split].items:
        raise ValueError("Results must cover the ranking split for the selected release")
    check_aggregate(result.metrics, manifest, result.items)
    check_topics(result.topics, manifest, result.items)
    if not result.model.strip() or not result.name.strip() or not result.provider.strip():
        raise ValueError("Result requires model and provider labels")
    if result.origin == "baseline":
        if (
            result.protocol != manifest.baseline_protocol
            or result.source != manifest.report
            or result.run is not None
            or result.evidence is not None
            or result.evaluator_version is not None
        ):
            raise ValueError("Baseline provenance must match the published benchmark report")
        return
    if release.evaluator is None or not release.submission_open:
        raise ValueError("Ranked submissions open when an official ranking configuration is available")
    approved = release.previous_evaluators | {
        (release.evaluator.protocol, release.evaluator.version)
    }
    if (result.protocol, result.evaluator_version) not in approved:
        raise ValueError("Submission requires an approved evaluator")
    if not result.run or not result.evidence or result.run.selection != result.selection:
        raise ValueError("Submission requires matching run metadata and public evidence")
    if result.model != result.run.settings.model or result.id != result_id(result):
        raise ValueError("Submission identity does not match the run settings")
    if datetime.fromisoformat(result.run.started_at).utcoffset() is None:
        raise ValueError("Run timestamp must include its time zone")
    safe_endpoint(result.run.settings.endpoint)
    check_evidence(result.evidence)


def prepare_result(
    registry: Registry,
    directory: Path,
    name: str,
    provider: str,
    responses_url: HttpUrl,
    grades_url: HttpUrl,
    dataset_file: Path | None,
    output: Path,
) -> Path:
    with FileLock(directory / ".lock", timeout=0):
        run = read_run(directory)
        release = registry.resolve(run.selection.benchmark, run.selection.version)
        if not release.submission_open:
            raise ValueError("Ranked submissions open when an official ranking configuration is available")
        if run.selection != release.selection(release.manifest.ranking_split):
            raise ValueError("Only a full ranking-split run is eligible for submission")
        log = directory / "responses.jsonl"
        evaluation_file = directory / "evaluation.json"
        evaluation = Evaluation.model_validate_json(evaluation_file.read_bytes())
        path = fetch(release, run.selection, local_file=dataset_file)
        ids = {i.id for i in load_items(release, run.selection, path)}
        if evaluation.selection != run.selection or {r.id for r in read_responses(log)} != ids:
            raise ValueError("Run or evaluation does not match the full ranking cohort")
        digest = checksum(log)
        check_evaluation(evaluation, release, ids, digest)
        result = Result(
            id="pending",
            selection=run.selection,
            model=run.settings.model,
            name=name,
            provider=provider,
            items=len(ids),
            protocol=evaluation.protocol,
            origin="submission",
            metrics=evaluation.metrics,
            topics=evaluation.topics,
            run=run,
            evaluator_version=evaluation.evaluator_version,
            evidence=Evidence(
                responses=EvidenceFile(url=responses_url, sha256=digest),
                grades=EvidenceFile(url=grades_url, sha256=checksum(evaluation_file)),
            ),
        )
        result = result.model_copy(update={"id": result_id(result)})
        check_result(result, release)
        path = output / (result.id + ".json")
        write_json(path, result)
        return path


def verify_evidence(
    registry: Registry,
    summary: Path,
    responses_file: Path,
    evaluation_file: Path,
    dataset_file: Path | None,
) -> None:
    result = Result.model_validate_json(summary.read_bytes())
    release = registry.resolve(result.selection.benchmark, result.selection.version)
    check_result(result, release)
    if result.evidence is None:
        raise ValueError("A submission summary with evidence is required")
    digest = checksum(responses_file)
    if digest != result.evidence.responses.sha256:
        raise ValueError("Response evidence checksum does not match the summary")
    if checksum(evaluation_file) != result.evidence.grades.sha256:
        raise ValueError("Grade evidence checksum does not match the summary")
    value = Evaluation.model_validate_json(evaluation_file.read_bytes())
    if (
        value.selection != result.selection
        or value.metrics != result.metrics
        or value.topics != result.topics
        or value.protocol != result.protocol
        or value.evaluator_version != result.evaluator_version
    ):
        raise ValueError("Grade evidence does not match the result summary")
    path = fetch(release, result.selection, local_file=dataset_file)
    ids = {item.id for item in load_items(release, result.selection, path)}
    if {response.id for response in read_responses(responses_file)} != ids:
        raise ValueError("Response evidence must cover exactly the full ranking cohort")
    check_evaluation(value, release, ids, digest)


def read_results(registry: Registry, directory: Path) -> dict[tuple[str, str], list[Result]]:
    grouped: dict[tuple[str, str], list[Result]] = {}
    seen: set[tuple[str, str, str, str]] = set()
    imported: dict[tuple[str, str], set[str]] = {}
    if not directory.is_dir():
        raise ValueError(f"Results directory does not exist: {directory}")
    for path in sorted(directory.rglob("*.json")):
        try:
            result = Result.model_validate_json(path.read_bytes())
            selection = result.selection
            group = (selection.benchmark, selection.version)
            release = registry.resolve(*group)
            check_result(result, release)
            expected = Path(*group, selection.split, result.origin + "s", result.id + ".json")
            if path.relative_to(directory) != expected:
                raise ValueError(f"Expected result path: {expected}")
            if result.origin == "baseline":
                if release.manifest.baseline_sha256.get(result.id) != checksum(path):
                    raise ValueError("Baseline is outside the verified publication snapshot")
                imported.setdefault(group, set()).add(result.id)
            key = (*group, result.protocol, result.id)
            if key in seen:
                raise ValueError("Duplicate result ID")
        except ValueError as exc:
            raise ValueError(f"{path}: {exc}") from exc
        seen.add(key)
        grouped.setdefault(group, []).append(result)
    for group, release in registry.releases.items():
        if set(release.manifest.baseline_sha256) != imported.get(group, set()):
            raise ValueError(f"Missing verified baselines for {group[0]} {group[1]}")
    return grouped


def export_catalog(registry: Registry, results: Path, output: Path) -> None:
    grouped = read_results(registry, results)
    catalog = []
    for key, release in sorted(registry.releases.items()):
        benchmark = release.manifest
        catalog.append(
            {
                **benchmark.model_dump(mode="json"),
                "current": registry.defaults.get(benchmark.id) == benchmark.version,
                "evaluation_available": release.evaluator is not None,
                "submission_open": release.submission_open,
                "active_protocol": (
                    release.evaluator.protocol
                    if release.submission_open and release.evaluator
                    else benchmark.baseline_protocol
                ),
                "results": [
                    r.model_dump(mode="json", exclude_none=True) for r in grouped.get(key, [])
                ],
            }
        )
    atomic_write(output, json.dumps(catalog, ensure_ascii=False, indent=2) + "\n")
