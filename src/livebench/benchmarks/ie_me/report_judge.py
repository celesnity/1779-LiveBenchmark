"""Grade final parts and worked reasoning, and review traps independently."""

import json
import re
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from hashlib import sha256
from importlib.resources import files
from pathlib import Path
from statistics import mean
from typing import Annotated, Literal

from filelock import FileLock, Timeout
from pydantic import Field

from livebench.artifacts import write_json
from livebench.benchmarks.ie_me.dataset import Item
from livebench.benchmarks.ie_me.judge import ie_me_items, score_parts
from livebench.contracts import (
    Contract,
    Evaluation,
    JudgeProvenance,
    ModelSettings,
    Response,
    Run,
    WorkedSummary,
)
from livebench.providers import Provider
from livebench.registry import DatasetItem

Verdict = Literal["complete", "partial", "fail"]
Reason = Annotated[str, Field(min_length=1, max_length=1500)]


class PartDecision(Contract):
    part: str
    correct: bool


class Decision(Contract):
    parts: list[PartDecision]
    method_match: Literal[0, 1, 2]
    steps_present: list[bool]
    errors: list[str]
    needs_review: bool
    reason: Reason

    def check(self, item: Item, steps: Sequence[str]) -> None:
        expected = {part.part for part in item.parts}
        if len(self.parts) != len(expected) or {part.part for part in self.parts} != expected:
            raise ValueError("Expected one judge decision for each requested part")
        if len(self.steps_present) != len(steps):
            raise ValueError("Expected one judge decision for each fixed reference step")


class TrapDecision(Contract):
    trap_followed: bool
    reason: Reason


class Judgment(Contract):
    grade: Decision
    trap: TrapDecision


class ReferenceSteps(Contract):
    steps: Annotated[
        list[Annotated[str, Field(min_length=1, max_length=500)]], Field(min_length=3, max_length=8)
    ]

    def check(self) -> None:
        normalized = {step.strip().casefold() for step in self.steps}
        if "" in normalized or len(normalized) != len(self.steps):
            raise ValueError("Reference steps must be distinct and nonempty")


class ReferencePlan(Contract):
    fingerprint: str
    items: dict[str, ReferenceSteps]


class JudgeProgress(Contract):
    fingerprint: str
    decisions: dict[str, Judgment]


def digest(value: object) -> str:
    return sha256(json.dumps(value, sort_keys=True).encode("utf-8")).hexdigest()


def ask_judge[T: Contract](
    schema: type[T],
    provider: Provider,
    item_id: str,
    prompt: str,
    data: dict[str, object],
    check: Callable[[T], None] | None = None,
) -> T:
    text = prompt.rstrip() + "\n\nExam data:\n" + json.dumps(data, ensure_ascii=False)
    for _ in range(2):
        reply = provider.complete(item_id, text).answer.strip()
        fenced = re.fullmatch(r"\x60{3}(?:json)?\s*(.*?)\s*\x60{3}", reply, flags=re.S | re.I)
        try:
            result = schema.model_validate_json(fenced[1] if fenced else reply)
            if check:
                check(result)
        except ValueError:
            continue
        return result
    raise ValueError(f"Judge returned invalid {schema.__name__} JSON twice")


def fill_missing[T](
    items: Sequence[Item],
    records: dict[str, T],
    workers: int,
    work: Callable[[Item], T],
    save: Callable[[], None],
) -> None:
    with ThreadPoolExecutor(max_workers=workers) as pool:
        pending = {pool.submit(work, item): item.id for item in items if item.id not in records}
        try:
            for future in as_completed(pending):
                item_id = pending[future]
                try:
                    records[item_id] = future.result()
                    save()
                except (OSError, ValueError) as exc:
                    raise ValueError(
                        f"Could not process {item_id}: {exc}. Rerun to resume."
                    ) from exc
        finally:
            for future in pending:
                future.cancel()


def reference_data(item: Item) -> dict[str, object]:
    return {
        "id": item.id,
        "question": item.question,
        "parts": [part.model_dump(mode="json") for part in item.parts],
        "reference_solution": item.reference_solution,
        "reference_final": [part.model_dump(mode="json") for part in item.reference_final],
        "relative_tolerance": item.rel_tolerance,
    }


def grade_answer(
    rubric: str,
    trap_prompt: str,
    item: Item,
    answer: str,
    steps: list[str],
    provider: Provider,
) -> Judgment:
    if not answer.strip():
        return Judgment(
            grade=Decision(
                parts=[PartDecision(part=part.part, correct=False) for part in item.parts],
                method_match=0,
                steps_present=[False for _ in steps],
                errors=["Missing response"],
                needs_review=False,
                reason="The response is blank.",
            ),
            trap=TrapDecision(trap_followed=False, reason="There is no response."),
        )
    grade = ask_judge(
        Decision,
        provider,
        item.id,
        rubric,
        reference_data(item) | {"candidate_answer": answer, "reference_steps": steps},
        lambda result: result.check(item, steps),
    )
    trap = ask_judge(
        TrapDecision,
        provider,
        item.id,
        trap_prompt,
        {
            "id": item.id,
            "question": item.question,
            "candidate_answer": answer,
            "trap": item.trap,
            "trap_final": [part.model_dump(mode="json") for part in item.trap_final],
        },
    )
    return Judgment(grade=grade, trap=trap)


def worked_score(grade: Decision) -> tuple[float, float, Verdict]:
    final = sum(part.correct for part in grade.parts) / len(grade.parts)
    coverage = sum(grade.steps_present) / len(grade.steps_present)
    score = 0.4 * final + 0.3 * grade.method_match / 2 + 0.3 * coverage
    if final == 1 and grade.method_match == 2 and coverage >= 0.8:
        return score, coverage, "complete"
    if final < 0.5 and coverage < 0.5:
        return score, coverage, "fail"
    return score, coverage, "partial"


@dataclass(frozen=True)
class ReportJudge:
    settings: ModelSettings
    provider: Provider
    directory: Path
    workers: int = 4
    reference_steps_file: Path | None = None

    protocol = "ieme-report-worked-v1"
    version = "1.0.0"

    def reference_plan(
        self, run: Run, items: Sequence[Item], prompt: str
    ) -> tuple[ReferencePlan, str]:
        fingerprint = digest(
            {
                "selection": run.selection.model_dump(mode="json"),
                "settings": self.settings.model_dump(mode="json"),
                "prompt": prompt,
            }
        )
        path = self.reference_steps_file or (
            self.directory.parent / "judge-reference-steps" / f"{fingerprint[:24]}.json"
        )
        if path.resolve() in {
            (self.directory / name).resolve()
            for name in ("run.json", "responses.jsonl", "evaluation.json", "numeric-report.json")
        }:
            raise ValueError("Choose a reference plan path outside the saved run artifacts")
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with FileLock(str(path) + ".lock", timeout=0):
                plan = (
                    ReferencePlan.model_validate_json(path.read_bytes())
                    if path.exists()
                    else ReferencePlan(fingerprint=fingerprint, items={})
                )
                if plan.fingerprint != fingerprint or plan.items.keys() - {i.id for i in items}:
                    raise ValueError("Reference plan belongs to a different dataset or judge")
                for steps in plan.items.values():
                    steps.check()
                fill_missing(
                    items,
                    plan.items,
                    self.workers,
                    lambda item: ask_judge(
                        ReferenceSteps,
                        self.provider,
                        item.id,
                        prompt,
                        reference_data(item),
                        ReferenceSteps.check,
                    ),
                    lambda: write_json(path, plan),
                )
                return plan, sha256(path.read_bytes()).hexdigest()
        except Timeout:
            raise ValueError(
                "Another run is preparing this reference plan. Rerun to resume."
            ) from None

    def evaluate(
        self,
        run: Run,
        items: Sequence[DatasetItem],
        responses: Sequence[Response],
        responses_sha256: str,
    ) -> Evaluation:
        source_items = ie_me_items(items)
        resources = files(__package__)
        rubric = resources.joinpath("judge_prompt.md").read_text(encoding="utf-8")
        reference_prompt = resources.joinpath("reference_steps_prompt.md").read_text(
            encoding="utf-8"
        )
        trap_prompt = resources.joinpath("trap_prompt.md").read_text(encoding="utf-8")
        plan, plan_hash = self.reference_plan(run, source_items, reference_prompt)
        provenance = JudgeProvenance(
            settings=self.settings,
            prompt_sha256=digest([reference_prompt, rubric, trap_prompt]),
            reference_steps_sha256=plan_hash,
        )
        fingerprint = digest(
            {
                "protocol": self.protocol,
                "version": self.version,
                "selection": run.selection.model_dump(mode="json"),
                "responses_sha256": responses_sha256,
                "judge": provenance.model_dump(mode="json"),
            }
        )
        checkpoint = self.directory / "judge-progress" / (fingerprint[:24] + ".json")
        progress = (
            JudgeProgress.model_validate_json(checkpoint.read_bytes())
            if checkpoint.exists()
            else JudgeProgress(fingerprint=fingerprint, decisions={})
        )
        if progress.fingerprint != fingerprint or progress.decisions.keys() - plan.items.keys():
            raise ValueError("Judge checkpoint does not match this run")
        for item in source_items:
            if item.id in progress.decisions:
                progress.decisions[item.id].grade.check(item, plan.items[item.id].steps)

        answers = {row.id: row.answer for row in responses}
        fill_missing(
            source_items,
            progress.decisions,
            self.workers,
            lambda item: grade_answer(
                rubric,
                trap_prompt,
                item,
                answers[item.id],
                plan.items[item.id].steps,
                self.provider,
            ),
            lambda: write_json(checkpoint, progress),
        )
        decisions = progress.decisions
        counts = {
            item_id: (sum(part.correct for part in judgment.grade.parts), len(judgment.grade.parts))
            for item_id, judgment in decisions.items()
        }
        scored = score_parts(source_items, responses, counts)
        scored["metrics"]["trap-follows"] = float(
            sum(d.trap.trap_followed for d in decisions.values())
        )
        grades = []
        verdicts: dict[Verdict, int] = {"complete": 0, "partial": 0, "fail": 0}
        review = []
        for grade in scored["grades"]:
            judgment = decisions[grade.id]
            score, coverage, verdict = worked_score(judgment.grade)
            verdicts[verdict] += 1
            if judgment.grade.needs_review:
                review.append(grade.id)
            grades.append(
                grade.model_copy(
                    update={
                        "metrics": grade.metrics
                        | {
                            "trap-followed": float(judgment.trap.trap_followed),
                            "method-match": float(judgment.grade.method_match),
                            "step-coverage": coverage,
                            "worked-score": score,
                        },
                        "details": judgment.grade.model_dump(mode="json")
                        | {
                            "trap": judgment.trap.model_dump(mode="json"),
                            "reference_steps": plan.items[grade.id].steps,
                            "verdict": verdict,
                        },
                    }
                )
            )
        scored["grades"] = grades
        return Evaluation(
            selection=run.selection,
            protocol=self.protocol,
            evaluator_version=self.version,
            responses_sha256=responses_sha256,
            judge=provenance,
            worked_summary=WorkedSummary(
                mean_worked_score=mean(g.metrics["worked-score"] for g in grades),
                verdicts=verdicts,
                review_item_ids=review,
            ),
            **scored,
        )
