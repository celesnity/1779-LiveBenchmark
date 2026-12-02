"""Public IE/ME rows and the release's question-only prompt."""

from collections.abc import Iterator
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from livebench.contracts import Contract
from livebench.registry import DatasetItem

INSTRUCTION = (
    "Solve the following problem. "
    "Show your reasoning step by step: "
    "name each formula or method you use, "
    "substitute the values, and compute. "
    "End with a line that starts with 'Final answer:' "
    "giving the result for every part asked.\n\n"
)


class Part(Contract):
    part: str
    value: int | float | str
    unit: str


class TrapPart(Contract):
    part: str
    value: int | float | str
    unit: str | None = None


class Item(BaseModel):
    # Construction metadata remains on the Hub and is outside the runtime contract.
    model_config = ConfigDict(strict=True, allow_inf_nan=False, frozen=True)
    id: str
    split: Literal["dev", "eval"]
    question: Annotated[str, Field(min_length=1)]
    chapter: int
    parts: Annotated[list[Part], Field(min_length=1)]
    reference_solution: str
    reference_final: list[Part]
    rel_tolerance: Annotated[float, Field(gt=0, lt=1)]
    trap: str
    trap_final: list[TrapPart]


class IEMEDataset:
    def load(self, path: Path) -> Iterator[Item]:
        with path.open(encoding="utf-8") as source:
            for number, line in enumerate(source, 1):
                try:
                    yield Item.model_validate_json(line)
                except ValueError as exc:
                    raise ValueError(f"Invalid IE/ME dataset row {number}") from exc

    def prompt(self, item: DatasetItem) -> str:
        if not isinstance(item, Item):
            raise TypeError("Expected an IE/ME dataset item")
        return INSTRUCTION + item.question
