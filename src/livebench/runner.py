"""Execute a benchmark without coupling the runner to a provider or dataset format."""

from collections.abc import Callable, Sequence
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from pathlib import Path

from filelock import FileLock

from livebench.artifacts import read_responses, read_run, write_json
from livebench.contracts import Response, Run
from livebench.providers import Provider
from livebench.registry import DatasetAdapter, DatasetItem


def run_benchmark(
    run: Run,
    items: Sequence[DatasetItem],
    adapter: DatasetAdapter,
    provider: Provider,
    directory: Path,
    workers: int,
    progress: Callable[[str], None],
) -> int:
    if workers < 1:
        raise ValueError("Workers must be positive")
    directory.mkdir(parents=True, exist_ok=True)
    with FileLock(directory / ".lock", timeout=0):
        manifest = directory / "run.json"
        log = directory / "responses.jsonl"
        if manifest.exists():
            previous = read_run(directory)
            if previous.selection != run.selection or previous.settings != run.settings:
                raise ValueError("This output directory belongs to a different run")
        else:
            if log.exists():
                raise ValueError("Response log has no run manifest")
            write_json(manifest, run)
        completed = {row.id for row in read_responses(log, recover=True)}
        if not completed <= {item.id for item in items}:
            raise ValueError("Response log contains IDs outside the selected dataset")
        remaining = [item for item in items if item.id not in completed]
        progress(f"{len(completed)}/{len(items)} complete · {len(remaining)} remaining")
        failures = run_items(remaining, adapter, provider, log, workers, progress)
        progress(f"{len(items) - failures}/{len(items)} complete")
        return failures


def run_items(
    items: Sequence[DatasetItem],
    adapter: DatasetAdapter,
    provider: Provider,
    log: Path,
    workers: int,
    progress: Callable[[str], None],
) -> int:
    failures = 0
    remaining = iter(items)
    pending: dict[Future[Response], str] = {}
    with log.open("a", encoding="utf-8") as target, ThreadPoolExecutor(workers) as pool:

        def queue_next() -> None:
            if (item := next(remaining, None)) is not None:
                pending[pool.submit(provider.complete, item.id, adapter.prompt(item))] = item.id

        for _ in range(min(workers, len(items))):
            queue_next()
        while pending:
            finished, _ = wait(pending, return_when=FIRST_COMPLETED)
            for future in finished:
                item_id = pending.pop(future)
                try:
                    response = future.result()
                    if response.id != item_id:
                        raise ValueError("Provider changed the response ID")
                except ValueError as exc:
                    progress(f"Failed {item_id}: {exc}")
                    failures += 1
                else:
                    target.write(response.model_dump_json() + "\n")
                    target.flush()
                    progress(f"Saved {item_id}")
                queue_next()
    return failures
