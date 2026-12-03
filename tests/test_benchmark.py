import json
from dataclasses import dataclass, replace
from pathlib import Path

import httpx
import pytest
from pydantic import HttpUrl

from livebench.artifacts import read_responses, write_json
from livebench.benchmarks.ie_me.dataset import INSTRUCTION, IEMEDataset
from livebench.contracts import Evaluation, Grade, ModelSettings, Response, Run
from livebench.datasets import checksum, fetch, load_items
from livebench.evaluation import check_evaluation, evaluate_run
from livebench.providers import ChatProvider
from livebench.publication import (
    export_catalog,
    prepare_result,
    read_results,
    verify_evidence,
)
from livebench.registry import DatasetItem, Registry, builtin_registry
from livebench.runner import run_benchmark


@pytest.fixture
def example(tmp_path):
    path = tmp_path / "fixture.jsonl"
    part = {"part": "a", "value": 20, "unit": "min"}
    row = {
        "id": "14.1#001",
        "split": "eval",
        "question": "How long will the batch take?",
        "chapter": 14,
        "parts": [part],
        "reference_solution": "hidden worked solution",
        "reference_final": [part],
        "rel_tolerance": 0.01,
        "trap": "hidden wrong route",
        "trap_final": [{"part": "a", "value": 10}],
        "luna_open": "hidden past response",
    }
    path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    original = builtin_registry().resolve("1779-ie-me-reasoning-benchmark")
    entry = original.manifest.splits["full"].model_copy(
        update={"sha256": checksum(path), "items": 1}
    )
    manifest = original.manifest.model_copy(update={"splits": {"full": entry}})
    release = replace(original, manifest=manifest)
    settings = ModelSettings(backend="ollama", model="mock", endpoint=HttpUrl("http://localhost"))
    run = Run(
        selection=release.selection(None),
        settings=settings,
        started_at="2026-11-13T12:32:30+00:00",
        runner_version="0.1.0",
    )
    return path, release, run


def test_hub_fetch_pins_revision_and_checks_file(example, monkeypatch):
    path, release, run = example
    calls = []

    def download(**kwargs):
        calls.append(kwargs)
        return str(path)

    monkeypatch.setattr("livebench.datasets.hf_hub_download", download)
    assert fetch(release, run.selection, offline=True) == path
    assert calls == [
        {
            "repo_id": release.manifest.dataset,
            "repo_type": "dataset",
            "revision": run.selection.dataset_revision,
            "filename": "data.jsonl",
            "local_files_only": True,
            "token": False,
        }
    ]
    path.write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="checksum"):
        fetch(release, run.selection)


def test_prompt_and_resumption(example, tmp_path):
    path, release, run = example
    items = load_items(release, run.selection, path)
    calls = []

    class Model:
        def complete(self, item_id, prompt):
            calls.append(prompt)
            return Response(id=item_id, answer="Final answer: 20 min", seconds=1)

    output = tmp_path / "run"
    assert run_benchmark(run, items, IEMEDataset(), Model(), output, 2, lambda _: None) == 0
    log = output / "responses.jsonl"
    with log.open("ab") as result:
        result.write(b'{"id":"partial')
    assert run_benchmark(run, items, IEMEDataset(), Model(), output, 2, lambda _: None) == 0
    assert calls == [INSTRUCTION + "How long will the batch take?"]
    assert len(read_responses(log)) == 1
    other = run.model_copy(update={"settings": run.settings.model_copy(update={"model": "new"})})
    with pytest.raises(ValueError, match="different run"):
        run_benchmark(other, items, IEMEDataset(), Model(), output, 2, lambda _: None)


def test_provider_retries_and_normalizes_anthropic():
    requests = []
    sleeps = []

    def mock(request):
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(429)
        return httpx.Response(
            200,
            json={
                "content": [
                    {"type": "thinking", "thinking": "hidden"},
                    {"type": "text", "text": "Final answer: 20 min"},
                ],
                "usage": {"input_tokens": 4, "cache_read_input_tokens": 2, "output_tokens": 3},
                "stop_reason": "end_turn",
            },
        )

    settings = ModelSettings(
        backend="anthropic",
        model="test",
        endpoint=HttpUrl("https://api.anthropic.com/v1"),
        reasoning_effort="medium",
        adaptive_thinking=True,
    )
    with httpx.Client(transport=httpx.MockTransport(mock)) as client:
        response = ChatProvider(settings, client, key="dummy", sleep=sleeps.append).complete(
            "x", "q"
        )
    assert sleeps == [1]
    assert requests[-1].url.path == "/v1/messages"
    assert requests[-1].headers["x-api-key"] == "dummy"
    assert json.loads(requests[-1].content)["thinking"] == {"type": "adaptive"}
    assert response.answer == "Final answer: 20 min"
    assert response.usage.total_tokens == 9


@dataclass(frozen=True)
class DummyItem:
    id: str


class DummyDataset:
    def load(self, path):
        return [DummyItem(id=path.read_text(encoding="utf-8").strip())]

    def prompt(self, item: DatasetItem):
        return f"Score {item.id}"


class DummyEvaluator:
    version = "1.0.0"
    protocol = "dummy-v1"

    def evaluate(self, run, items, responses, responses_sha256):
        score = 25.0
        return Evaluation(
            selection=run.selection,
            protocol=self.protocol,
            evaluator_version=self.version,
            responses_sha256=responses_sha256,
            grades=[Grade(id=item.id, metrics={"score": score}) for item in items],
            metrics={"score": score},
        )


def test_second_benchmark_evaluation_and_publication(example, tmp_path):
    path, release, run = example
    path.write_text("single-item", encoding="utf-8")
    entry = release.manifest.splits["full"].model_copy(update={"sha256": checksum(path)})
    manifest = release.manifest.model_copy(
        update={
            "id": "dummy",
            "baseline_sha256": {},
            "ranking_count_metric": None,
            "splits": {"full": entry},
            "primary_metric": "score",
            "metrics": {"score": release.manifest.metrics["whole"]},
        }
    )
    dummy = replace(release, manifest=manifest, adapter=DummyDataset(), evaluator=DummyEvaluator())
    registry = Registry({("dummy", "1.0.0"): dummy}, {"dummy": "1.0.0"})
    run = run.model_copy(update={"selection": dummy.selection(None)})
    write_json(tmp_path / "run.json", run)
    log = tmp_path / "responses.jsonl"
    log.write_text(Response(id="single-item", answer="mock", seconds=1).model_dump_json() + "\n")
    evaluation_file = evaluate_run(registry, tmp_path, path)
    evaluation = Evaluation.model_validate_json(evaluation_file.read_bytes())
    with pytest.raises(ValueError, match="exactly one"):
        check_evaluation(
            evaluation.model_copy(update={"grades": []}), dummy, {"single-item"}, checksum(log)
        )

    url = "https://huggingface.co/datasets/example/dummy/resolve/" + "a" * 40
    directory = tmp_path / "results"
    summary = prepare_result(
        registry,
        tmp_path,
        "Test model",
        "Test provider",
        HttpUrl(url + "/responses.jsonl"),
        HttpUrl(url + "/evaluation.json"),
        path,
        directory / "dummy/1.0.0/full/submissions",
    )
    verify_evidence(registry, summary, log, evaluation_file, path)
    with pytest.raises(ValueError, match="open when"):
        read_results(Registry({("dummy", "1.0.0"): replace(dummy, evaluator=None)}, {}), directory)
    catalog = tmp_path / "catalog.json"
    export_catalog(registry, directory, catalog)
    assert json.loads(catalog.read_text())[0]["results"][0]["metrics"] == {"score": 25.0}
    log.write_text('{"tampered":true}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="checksum"):
        verify_evidence(registry, summary, log, evaluation_file, path)


def test_pending_evaluator_and_published_baselines(example, tmp_path):
    path, release, run = example
    write_json(tmp_path / "run.json", run)
    registry = Registry({("1779-ie-me-reasoning-benchmark", "1.0.0"): release}, {})
    with pytest.raises(ValueError, match="official evaluator is pending"):
        evaluate_run(registry, tmp_path, path)
    published = read_results(builtin_registry(), Path("results"))[
        ("1779-ie-me-reasoning-benchmark", "1.0.0")
    ]
    assert {row.model: row.metrics["fully-correct"] for row in published} == {
        "claude-sonnet-5-5": 249,
        "claude-haiku-5-5": 149,
        "gpt-6-luna": 120,
        "gemma4-e4b": 24,
    }


def test_published_baseline_snapshot_rejects_unapproved_rows(tmp_path):
    import shutil

    source = Path("results")
    output = tmp_path / "results"
    shutil.copytree(source, output)
    baselines = output / "1779-ie-me-reasoning-benchmark/1.0.0/full/baselines"
    record = json.loads((baselines / "claude-sonnet-5-5.json").read_text())
    record["id"] = "unverified"
    (baselines / "unverified.json").write_text(json.dumps(record))
    with pytest.raises(ValueError, match="verified publication snapshot"):
        read_results(builtin_registry(), output)
