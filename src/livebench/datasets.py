"""Fetch immutable Hugging Face files and validate the selected dataset."""

import hashlib
from pathlib import Path

from httpx import RequestError
from huggingface_hub import hf_hub_download
from huggingface_hub.errors import HfHubHTTPError, LocalEntryNotFoundError

from livebench.contracts import Selection
from livebench.registry import DatasetItem, Release


def checksum(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def fetch(
    release: Release,
    selection: Selection,
    *,
    local_file: Path | None = None,
    offline: bool = False,
) -> Path:
    if local_file is None:
        entry = release.manifest.splits[selection.split]
        try:
            local_file = Path(
                hf_hub_download(
                    repo_id=release.manifest.dataset,
                    repo_type="dataset",
                    revision=selection.dataset_revision,
                    filename=entry.file,
                    local_files_only=offline,
                    token=False,
                )
            )
        except (HfHubHTTPError, LocalEntryNotFoundError, RequestError) as exc:
            raise ValueError(
                "Could not download the pinned dataset. Check network access or use "
                "--dataset-file with the original release file."
            ) from exc
    if checksum(local_file) != selection.dataset_sha256:
        raise ValueError(f"Dataset checksum mismatch for {local_file}")
    return local_file


def load_items(
    release: Release,
    selection: Selection,
    file: Path,
) -> list[DatasetItem]:
    items = list(release.adapter.load(file))
    if len({item.id for item in items}) != len(items):
        raise ValueError("Dataset contains duplicate item IDs")
    if len(items) != release.manifest.splits[selection.split].items:
        raise ValueError("Dataset size does not match the release manifest")
    return items
