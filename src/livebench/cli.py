"""Command-line interface for running and publishing 1779 Lab benchmarks."""

import argparse
import math
import os
import sys
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

import httpx
from filelock import Timeout
from pydantic import HttpUrl

from livebench.contracts import ModelSettings, Run
from livebench.datasets import fetch, load_items
from livebench.evaluation import evaluate_run
from livebench.providers import ChatProvider
from livebench.publication import (
    export_catalog,
    prepare_result,
    read_results,
    safe_endpoint,
    verify_evidence,
)
from livebench.registry import Registry, builtin_registry
from livebench.runner import run_benchmark

ENDPOINTS = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com/v1",
    "ollama": "http://localhost:11434",
}
API_KEYS = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY", "ollama": "API_KEY"}


def run_settings(args: argparse.Namespace) -> ModelSettings:
    backend = args.backend
    endpoint = (args.endpoint or os.getenv("BASE_URL") or ENDPOINTS[backend]).rstrip("/")
    if backend == "ollama":
        endpoint = endpoint.removesuffix("/v1")
    effort = args.reasoning_effort or os.getenv("REASONING_EFFORT")
    adaptive = args.adaptive_thinking or (backend == "anthropic" and bool(effort))
    settings = ModelSettings(
        backend=backend,
        model=args.model,
        model_revision=args.model_revision,
        endpoint=HttpUrl(endpoint),
        max_output_tokens=args.max_output_tokens,
        num_ctx=(args.num_ctx or 65536) if backend == "ollama" else None,
        reasoning_effort=effort,
        adaptive_thinking=adaptive,
    )
    safe_endpoint(settings.endpoint)
    if args.num_ctx is not None and (backend != "ollama" or args.num_ctx < 1):
        raise ValueError("--num-ctx must be positive and is available for Ollama")
    if settings.num_ctx is not None and settings.max_output_tokens >= settings.num_ctx:
        raise ValueError("--max-output-tokens must be smaller than --num-ctx for Ollama")
    if adaptive and backend != "anthropic":
        raise ValueError("--adaptive-thinking is available for Anthropic")
    return settings


def add_selection(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("benchmark")
    parser.add_argument("--version", dest="release")
    parser.add_argument("--split")
    parser.add_argument("--dataset-file", type=Path, help="Use the original pinned JSONL file")
    parser.add_argument("--offline", action="store_true", help="Use the cached dataset")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="livebench", description=__doc__)
    parser.add_argument("--version", action="version", version=version("1779-livebench"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="List benchmark releases and their splits")
    add_selection(commands.add_parser("fetch", help="Fetch and verify a dataset"))

    run = commands.add_parser("run", help="Generate benchmark responses")
    add_selection(run)
    run.add_argument("--backend", choices=ENDPOINTS, default="ollama")
    run.add_argument("--model", required=True)
    run.add_argument("--model-revision")
    run.add_argument("--endpoint")
    run.add_argument("--reasoning-effort")
    run.add_argument("--adaptive-thinking", action="store_true")
    run.add_argument("--max-output-tokens", type=int, default=16384)
    run.add_argument("--num-ctx", type=int)
    run.add_argument("--workers", type=int, default=4)
    run.add_argument("--timeout", type=float, default=900)
    run.add_argument("--out", type=Path, required=True)
    run.add_argument(
        "--dry-run", action="store_true", help="Verify settings and dataset without inference"
    )

    evaluate = commands.add_parser(
        "eval", help="Evaluate saved responses with the official evaluator"
    )
    evaluate.add_argument("--run-dir", type=Path, required=True)
    evaluate.add_argument("--dataset-file", type=Path)

    submission = commands.add_parser("submission", help="Prepare and validate result PRs")
    actions = submission.add_subparsers(dest="action", required=True)
    prepare = actions.add_parser("prepare")
    prepare.add_argument("--run-dir", type=Path, required=True)
    prepare.add_argument("--out", type=Path, required=True)
    prepare.add_argument("--dataset-file", type=Path)
    prepare.add_argument("--name", required=True, help="Public model display name")
    prepare.add_argument("--provider", required=True, help="Public provider label")
    prepare.add_argument("--responses-url", type=HttpUrl, required=True)
    prepare.add_argument("--grades-url", type=HttpUrl, required=True)
    validate = actions.add_parser("validate")
    validate.add_argument("--results", type=Path, default=Path("results"))

    verify = actions.add_parser("verify-evidence")
    verify.add_argument("summary", type=Path)
    verify.add_argument("--responses", type=Path, required=True)
    verify.add_argument("--grades", type=Path, required=True)
    verify.add_argument("--dataset-file", type=Path)

    catalog = commands.add_parser("export-catalog", help="Generate validated data for the site")
    catalog.add_argument("--results", type=Path, default=Path("results"))
    catalog.add_argument("--out", type=Path, required=True)
    return parser


def dispatch(args: argparse.Namespace, registry: Registry) -> int:
    if args.command == "list":
        for release in registry.releases.values():
            manifest = release.manifest
            status = "ready" if release.evaluator else "pending"
            splits = ", ".join(f"{k}={v.items}" for k, v in manifest.splits.items())
            print(f"{manifest.id} {manifest.version}  {splits}  evaluator={status}")
        return 0
    if args.command == "eval":
        print(evaluate_run(registry, args.run_dir, args.dataset_file))
        return 0
    if args.command == "submission":
        if args.action == "validate":
            grouped = read_results(registry, args.results)
            print(f"Validated {sum(map(len, grouped.values()))} results")
        elif args.action == "verify-evidence":
            verify_evidence(registry, args.summary, args.responses, args.grades, args.dataset_file)
            print("Verified result evidence and item coverage")
        else:
            print(
                prepare_result(
                    registry,
                    args.run_dir,
                    args.name,
                    args.provider,
                    args.responses_url,
                    args.grades_url,
                    args.dataset_file,
                    args.out,
                )
            )
        return 0
    if args.command == "export-catalog":
        export_catalog(registry, args.results, args.out)
        return 0

    release = registry.resolve(args.benchmark, args.release)
    selection = release.selection(args.split)
    path = fetch(release, selection, local_file=args.dataset_file, offline=args.offline)
    if args.command == "fetch":
        print(path)
        return 0
    settings = run_settings(args)
    items = load_items(release, selection, path)
    if args.workers < 1 or not math.isfinite(args.timeout) or args.timeout <= 0:
        raise ValueError("Workers and timeout must be positive")
    if args.dry_run:
        print(f"Verified {len(items)} items · {settings.backend} · {settings.model}")
        return 0
    key_name = API_KEYS[settings.backend]
    key = os.getenv(key_name) or os.getenv("API_KEY")
    if not key and (settings.backend == "anthropic" or settings.endpoint.host == "api.openai.com"):
        raise ValueError(f"Set {key_name} or API_KEY")
    run = Run(
        selection=selection,
        settings=settings,
        started_at=datetime.now(UTC).isoformat(timespec="seconds"),
        runner_version=version("1779-livebench"),
    )
    with httpx.Client(timeout=args.timeout) as client:
        provider = ChatProvider(
            settings,
            client,
            key=key,
            workspace=os.getenv("ANTHROPIC_WORKSPACE_ID"),
        )
        failures = run_benchmark(
            run,
            items,
            release.adapter,
            provider,
            args.out,
            args.workers,
            print,
        )
    return int(failures > 0)


def main() -> int:
    args = build_parser().parse_args()
    try:
        return dispatch(args, builtin_registry())
    except Timeout:
        print("Error: another process holds the run directory lock", file=sys.stderr)
    except (ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
    except KeyboardInterrupt:
        print("Interrupted. Saved responses will be reused on resume.", file=sys.stderr)
        return 130
    return 1
