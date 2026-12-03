"""Versioned contracts shared by the runner, evaluators, and publication."""

from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    JsonValue,
    NonNegativeFloat,
    NonNegativeInt,
    model_validator,
)

Slug = Annotated[str, Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")]
Version = Annotated[str, Field(pattern=r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")]
Commit = Annotated[str, Field(pattern=r"^[a-f0-9]{40}$")]
Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
Backend = Literal["openai", "anthropic", "ollama"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False, frozen=True)


class DatasetSplit(Contract):
    file: Annotated[str, Field(pattern=r"^[a-zA-Z0-9_.-]+\.jsonl$")]
    sha256: Digest
    items: Annotated[int, Field(gt=0)]


class Metric(Contract):
    label: str
    unit: Literal["percentage", "count", "seconds"]
    direction: Literal["higher", "lower"]


class Benchmark(Contract):
    id: Slug
    title: str
    description: str
    version: Version
    dataset: Annotated[str, Field(pattern=r"^[\w.-]+/[\w.-]+$")]
    revision: Commit
    report: HttpUrl
    license: str
    prompt_version: Version
    response_time_precision: NonNegativeInt | None = None
    ranking_split: Slug
    primary_metric: Slug
    baseline_protocol: Slug
    baseline_sha256: dict[Slug, Digest] = Field(default_factory=dict)
    ranking_count_metric: Slug | None = None
    item_label: str = "items"
    topic_note: str | None = None
    splits: dict[Slug, DatasetSplit]
    metrics: dict[Slug, Metric]
    topic_metrics: dict[Slug, Metric]

    @model_validator(mode="after")
    def check_ranking(self) -> "Benchmark":
        if self.ranking_split not in self.splits:
            raise ValueError("Ranking split must be declared in the manifest")
        if self.primary_metric not in self.metrics:
            raise ValueError("Primary metric must be declared in the manifest")
        if self.ranking_count_metric is not None:
            count_metric = self.metrics.get(self.ranking_count_metric)
            if not count_metric or count_metric.unit != "count":
                raise ValueError("Ranking count metric must be a declared count")
            if self.metrics[self.primary_metric].unit != "percentage":
                raise ValueError("Rankings derived from a count must use a percentage")
        return self


class Selection(Contract):
    benchmark: Slug
    version: Version
    split: Slug
    dataset_revision: Commit
    dataset_sha256: Digest
    prompt_version: Version


class ModelSettings(Contract):
    backend: Backend
    model: Annotated[str, Field(min_length=1)]
    model_revision: str | None = None
    endpoint: HttpUrl
    max_output_tokens: Annotated[int, Field(gt=0)] = 16384
    num_ctx: Annotated[int, Field(gt=0)] | None = None
    reasoning_effort: str | None = None
    adaptive_thinking: bool = False


class Run(Contract):
    schema_version: Literal[1] = 1
    selection: Selection
    settings: ModelSettings
    started_at: Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}T")]
    runner_version: Version


class Usage(Contract):
    prompt_tokens: NonNegativeInt | None = None
    completion_tokens: NonNegativeInt | None = None
    total_tokens: NonNegativeInt | None = None


class Response(Contract):
    id: Annotated[str, Field(min_length=1)]
    answer: str
    finish_reason: str | None = None
    usage: Usage = Field(default_factory=Usage)
    seconds: NonNegativeFloat


class TopicResult(Contract):
    id: str
    label: str
    items: NonNegativeInt
    metrics: dict[Slug, NonNegativeFloat]


class Grade(Contract):
    id: str
    metrics: dict[Slug, NonNegativeFloat]
    details: dict[str, JsonValue] = Field(default_factory=dict)


class JudgeProvenance(Contract):
    settings: ModelSettings
    prompt_sha256: Digest
    reference_steps_sha256: Digest | None = None


class WorkedSummary(Contract):
    mean_worked_score: Annotated[float, Field(ge=0, le=1)]
    verdicts: dict[Literal["complete", "partial", "fail"], NonNegativeInt]
    review_item_ids: list[str]


class Evaluation(Contract):
    schema_version: Literal[1] = 1
    selection: Selection
    protocol: Slug
    evaluator_version: Version
    responses_sha256: Digest
    grades: list[Grade]
    metrics: dict[Slug, NonNegativeFloat]
    topics: list[TopicResult] = Field(default_factory=list)
    source_grades_sha256: Digest | None = None
    judge: JudgeProvenance | None = None
    worked_summary: WorkedSummary | None = None


class EvidenceFile(Contract):
    url: HttpUrl
    sha256: Digest


class Evidence(Contract):
    responses: EvidenceFile
    grades: EvidenceFile


class Result(Contract):
    schema_version: Literal[1] = 1
    id: Slug
    selection: Selection
    model: str
    name: str
    provider: str
    items: NonNegativeInt
    protocol: Slug
    origin: Literal["baseline", "submission"]
    metrics: dict[Slug, NonNegativeFloat]
    topics: list[TopicResult] = Field(default_factory=list)
    source: HttpUrl | None = None
    run: Run | None = None
    evaluator_version: Version | None = None
    evidence: Evidence | None = None
