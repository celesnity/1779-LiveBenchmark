"""Local artifacts and resumable JSONL storage."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from pydantic import BaseModel

from livebench.contracts import Response, Run


def atomic_write(path: Path, data: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as target:
        temporary = Path(target.name)
        try:
            target.write(data)
            target.flush()
            os.fsync(target.fileno())
            target.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def write_json(path: Path, value: BaseModel) -> None:
    atomic_write(path, value.model_dump_json(indent=2) + "\n")


def read_run(directory: Path) -> Run:
    return Run.model_validate_json((directory / "run.json").read_bytes())


def read_responses(path: Path, *, recover: bool = False) -> list[Response]:
    if not path.exists():
        return []
    result: list[Response] = []
    seen: set[str] = set()
    tail_offset: int | None = None
    complete_tail = False
    with path.open("rb") as source:
        while line := source.readline():
            has_newline = line.endswith(b"\n")
            try:
                response = Response.model_validate_json(line)
            except ValueError:
                if has_newline or not recover:
                    raise ValueError(f"Invalid response record {len(result) + 1}") from None
                tail_offset = source.tell() - len(line)
                break
            if response.id in seen:
                raise ValueError(f"Duplicate response ID: {response.id}")
            seen.add(response.id)
            result.append(response)
            complete_tail = not has_newline
    if recover and tail_offset is not None:
        with path.open("r+b") as target:
            target.truncate(tail_offset)
    if recover and complete_tail:
        with path.open("ab") as target:
            target.write(b"\n")
    return result
