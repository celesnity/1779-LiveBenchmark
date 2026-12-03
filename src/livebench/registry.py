"""Resolve benchmark releases and provide their dataset and evaluation adapters."""

import tomllib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import Protocol

from livebench.contracts import Benchmark, Evaluation, Response, Run, Selection


class DatasetItem(Protocol):
    @property
    def id(self) -> str: ...


class DatasetAdapter(Protocol):
    def load(self, path: Path) -> Iterable[DatasetItem]: ...
    def prompt(self, item: DatasetItem) -> str: ...


class Evaluator(Protocol):
    @property
    def version(self) -> str: ...
    @property
    def protocol(self) -> str: ...
    def evaluate(
        self,
        run: Run,
        items: Sequence[DatasetItem],
        responses: Sequence[Response],
        responses_sha256: str,
    ) -> Evaluation: ...


@dataclass(frozen=True)
class Release:
    manifest: Benchmark
    adapter: DatasetAdapter
    evaluator: Evaluator | None = None
    previous_evaluators: frozenset[tuple[str, str]] = frozenset()
    ranked_submissions: bool = True

    @property
    def submission_open(self) -> bool:
        return self.evaluator is not None and self.ranked_submissions

    def selection(self, split: str | None) -> Selection:
        name = split or self.manifest.ranking_split
        dataset = self.manifest.splits.get(name)
        if dataset is None:
            choices = ", ".join(self.manifest.splits)
            raise ValueError(f"Unknown split {name!r}. Choose one of: {choices}")
        return Selection(
            benchmark=self.manifest.id,
            version=self.manifest.version,
            split=name,
            dataset_revision=self.manifest.revision,
            dataset_sha256=dataset.sha256,
            prompt_version=self.manifest.prompt_version,
        )


@dataclass(frozen=True)
class Registry:
    releases: Mapping[tuple[str, str], Release]
    defaults: Mapping[str, str]

    def resolve(self, benchmark: str, version: str | None = None) -> Release:
        release = self.releases.get((benchmark, version or self.defaults.get(benchmark, "")))
        if release is None:
            raise ValueError(f"Unknown benchmark release: {benchmark} {version or ''}".strip())
        return release


def builtin_registry(
    grades_file: Path | None = None, *, evaluator: Evaluator | None = None
) -> Registry:
    from livebench.benchmarks.ie_me.dataset import IEMEDataset
    from livebench.benchmarks.ie_me.judge import IEMEEvaluator

    source = files("livebench.benchmarks.ie_me").joinpath("benchmark.toml")
    manifest = Benchmark.model_validate(tomllib.loads(source.read_text(encoding="utf-8")))
    release = Release(
        manifest, IEMEDataset(), evaluator or IEMEEvaluator(grades_file), ranked_submissions=False
    )
    return Registry({(manifest.id, manifest.version): release}, {manifest.id: manifest.version})
