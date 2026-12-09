#!/usr/bin/env python3
"""Sync a repository's Fumadocs `docs/` folder (meta.json + MDX/MD) to Paperclip Project Pages.

Zero third-party dependencies (Python 3.10+ stdlib only) so GitHub Actions `ubuntu-latest`
and local machines can run it directly without `pip install`.

 leaves existing Plane `docs-sync` (`docs.yml`) untouched â€” designed to run alongside it
via `.github/workflows/docs-paperclip-sync.yml`.

Environment / CLI configuration:
  PAPERCLIP_URL            Base URL, e.g. https://paperclip.celesnity.com
  PAPERCLIP_API_KEY        Paperclip Board API key (`Authorization: Bearer ...`)
  PAPERCLIP_PROJECT_ID     Destination Paperclip project UUID
  PAPERCLIP_COMPANY_PREFIX Optional UI org prefix for links (default: CEL)
  PAPERCLIP_PROJECT_SLUG   Optional UI project slug for links (defaults to PAPERCLIP_PROJECT_ID)
  PAPERCLIP_PARENT_PAGE_ID Optional parent page UUID to nest this repo's root page under
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

PAGE_SUFFIXES = (".mdx", ".md")
META_FILENAME = "meta.json"
MAX_PAGES = 1000
MAX_TITLE_LEN = 200
MAX_BODY_LEN = 245_000  # Paperclip schema max is 250_000 chars

FRONT_MATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", re.DOTALL)
HEADING_RE = re.compile(r"^\s*#\s+(.+?)\s*$", re.MULTILINE)
SEPARATOR_RE = re.compile(r"^---(?:\[([^\]]+)\])?(.*?)---$")
META_LINK_RE = re.compile(r"^(external:)?(?:\[([^\]]*)\])?\[([^\]]+)\]\(([^)\s]+)\)$")
SYNC_MARKER_RE = re.compile(r"<!--\s*docs-paperclip-sync:\s*(\{.*?\})\s*-->")
FENCE_SPLIT_RE = re.compile(r"(```[\s\S]*?```|~~~[\s\S]*?~~~)")


class DocsPaperclipSyncError(Exception):
    """Fatal error parsing docs/meta.json or calling Paperclip Pages API."""


@dataclass
class Node:
    key: str
    title: str
    kind: str  # "root" | "folder" | "page"
    parent: Node | None = None
    path: Path | None = None
    description: str = ""
    icon: str = ""
    meta: dict[str, Any] = field(default_factory=dict)
    children: list[Node] = field(default_factory=list)
    paperclip_id: str | None = None

    def external_id(self, repo: str, root: Path, docs_dir: str) -> str:
        if self.kind == "root":
            name = "#root"
        elif self.path is None:
            name = self.key
        else:
            rel = self.path.resolve().relative_to(root.resolve()).as_posix()
            name = rel if docs_dir in ("", ".") else f"{docs_dir}/{rel}"
        val = f"{repo}:{name}"
        return val if len(val) <= 255 else f"{repo}:#sha1/{hashlib.sha1(name.encode()).hexdigest()}"


def _norm_title(title: str) -> str:
    return re.sub(r"\s+", " ", title.strip()).lower()


def _scalar(val: str) -> Any:
    val = val.strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
        return val[1:-1]
    if val in ("true", "false"):
        return val == "true"
    return val


def parse_front_matter(text: str) -> dict[str, Any]:
    m = FRONT_MATTER_RE.match(text)
    if not m:
        return {}
    values: dict[str, Any] = {}
    cur_key: str | None = None
    for line in m.group(1).splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("- ") and cur_key is not None:
            if not isinstance(values.get(cur_key), list):
                values[cur_key] = []
            values[cur_key].append(_scalar(s[2:]))
            continue
        name, sep, rest = line.partition(":")
        if not sep or not name.strip() or line.startswith((" ", "\t")):
            continue
        cur_key = name.strip().lower()
        rest = rest.strip()
        if rest.startswith("[") and rest.endswith("]"):
            values[cur_key] = [_scalar(v) for v in rest[1:-1].split(",") if v.strip()]
        else:
            values[cur_key] = _scalar(rest)
    return values


def strip_front_matter_and_h1(text: str) -> tuple[str, str, str, dict[str, Any]]:
    meta = parse_front_matter(text)
    m = FRONT_MATTER_RE.match(text)
    body = text[m.end() :] if m else text
    title = meta.get("title") if isinstance(meta.get("title"), str) else ""
    desc = meta.get("description") if isinstance(meta.get("description"), str) else ""
    h1 = HEADING_RE.search(body[:4000])
    if not title and h1:
        title = h1.group(1).strip()
        body = HEADING_RE.sub("", body, count=1)
    elif title and h1 and _norm_title(h1.group(1)) == _norm_title(title):
        body = HEADING_RE.sub("", body, count=1)
    return body.strip("\n") + "\n", title, desc, meta


def _inside(root: Path, candidate: Path) -> bool:
    r = root.resolve()
    c = candidate.resolve()
    return c == r or r in c.parents


def _normalise_posix(p: PurePosixPath) -> str | None:
    parts: list[str] = []
    for part in p.parts:
        if part in ("", "."):
            continue
        if part == "..":
            if not parts:
                return None
            parts.pop()
        else:
            parts.append(part)
    return "/".join(parts)


def find_doc(root: Path, entry: str) -> Path | None:
    entry = entry.strip().strip("/") or "index"
    candidates = [entry] if entry.endswith(PAGE_SUFFIXES) else [entry + s for s in PAGE_SUFFIXES]
    candidates += [f"{entry}/index{s}" for s in PAGE_SUFFIXES]
    for c in candidates:
        p = (root / c).resolve()
        if _inside(root, p) and p.is_file():
            return p
    return None


def page_key(root: Path, path: Path) -> str:
    rel = PurePosixPath(path.resolve().relative_to(root.resolve()).as_posix())
    return str(rel.with_suffix(""))


def _doc_file(base: Path, name: str) -> Path | None:
    for s in PAGE_SUFFIXES:
        p = base / f"{name}{s}"
        if p.is_file():
            return p.resolve()
    return None


def _has_docs(folder: Path) -> bool:
    return (folder / META_FILENAME).is_file() or any(
        p.is_file() and p.suffix in PAGE_SUFFIXES for p in folder.rglob("*") if not p.name.startswith(".")
    )


def _listing(folder: Path) -> dict[str, Path]:
    names: dict[str, Path] = {}
    for p in sorted(folder.iterdir(), key=lambda x: (x.suffix != ".mdx", x.name)):
        if not p.name.startswith(".") and p.is_file() and p.suffix in PAGE_SUFFIXES:
            names.setdefault(p.stem, p)
    for p in sorted(folder.iterdir()):
        if not p.name.startswith(".") and p.is_dir() and p.name not in names and _has_docs(p):
            names[p.name] = p
    return names


def _title_from_name(name: str) -> str:
    return name.replace("-", " ").replace("_", " ").capitalize()


def read_meta(root: Path, folder: Path) -> dict[str, Any] | None:
    p = folder / META_FILENAME
    if not p.is_file():
        return None
    rel = p.relative_to(root).as_posix()
    try:
        obj = json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        raise DocsPaperclipSyncError(f"{rel} is not valid JSON: {exc}") from exc
    if not isinstance(obj, dict):
        raise DocsPaperclipSyncError(f"{rel} must be a JSON object")
    if "pages" in obj and not isinstance(obj["pages"], list):
        raise DocsPaperclipSyncError(f"{rel}: `pages` must be a list")
    return obj


def build_tree(root: Path, warnings: list[str], fallback_title: str) -> Node:
    root = root.resolve()
    meta = read_meta(root, root)
    if meta is None:
        raise DocsPaperclipSyncError(f"meta.json not found in {root}")
    idx = find_doc(root, "index")
    idx_title, idx_desc, idx_meta = "", "", {}
    if idx is not None:
        _, idx_title, idx_desc, idx_meta = strip_front_matter_and_h1(
            idx.read_bytes().decode("utf-8-sig", errors="replace")
        )
    tree = Node(
        key="index",
        title=(meta.get("title") if isinstance(meta.get("title"), str) and meta.get("title") else "")
        or idx_title
        or fallback_title,
        kind="root",
        path=idx,
        description=(meta.get("description") if isinstance(meta.get("description"), str) else "") or idx_desc,
        meta=idx_meta,
    )
    seen: set[str] = {"index"} if idx is not None else set()
    count = [1]

    def warn(msg: str) -> None:
        if len(warnings) < 100:
            warnings.append(msg)

    def make_page(p: Path, parent: Node) -> Node | None:
        k = page_key(root, p)
        if k in seen:
            if k != "index":
                warn(f"meta.json lists {k!r} more than once; kept first position")
            return None
        if count[0] >= MAX_PAGES:
            raise DocsPaperclipSyncError(f"More than {MAX_PAGES} pages in docs folder")
        seen.add(k)
        count[0] += 1
        _, t, d, fm = strip_front_matter_and_h1(p.read_bytes().decode("utf-8-sig", errors="replace"))
        return Node(
            key=k,
            title=(t or _title_from_name(p.stem))[:MAX_TITLE_LEN],
            kind="page",
            parent=parent,
            path=p,
            description=d,
            meta=fm,
        )

    def make_folder(p: Path, parent: Node) -> Node | None:
        rel = p.relative_to(root).as_posix()
        fmeta = read_meta(root, p) or {}
        fidx = _doc_file(p, "index")
        node = Node(key=f"#folder/{rel}", title="", kind="folder", parent=parent)
        it, idesc = "", ""
        if fidx is not None:
            k = page_key(root, fidx)
            if k not in seen:
                seen.add(k)
                count[0] += 1
                node.path = fidx
                node.key = k
                _, it, idesc, node.meta = strip_front_matter_and_h1(
                    fidx.read_bytes().decode("utf-8-sig", errors="replace")
                )
        ftitle = fmeta.get("title") if isinstance(fmeta.get("title"), str) else ""
        fdesc = fmeta.get("description") if isinstance(fmeta.get("description"), str) else ""
        node.title = (ftitle or it or _title_from_name(p.name))[:MAX_TITLE_LEN]
        node.description = fdesc or idesc
        fill(node, p, fmeta)
        if not node.children and node.path is None:
            warn(f"{rel}/ has no pages; skipped")
            return None
        return node

    def resolve_entry(name: str, base: Path, parent: Node) -> list[Node]:
        target = base / name
        if not _inside(root, target):
            warn(f"meta.json entry {name!r} leaves docs root; skipped")
            return []
        df = _doc_file(base, name)
        if df is not None:
            n = make_page(df, parent)
            return [n] if n else []
        if target.is_dir() and _has_docs(target):
            n = make_folder(target.resolve(), parent)
            return [n] if n else []
        where = (base / META_FILENAME).relative_to(root).as_posix() if (base / META_FILENAME).is_file() else base.name
        warn(f"{where} lists {name!r} but no matching file or folder exists")
        return []

    def fill(node: Node, base: Path, fmeta: dict[str, Any]) -> None:
        listing = _listing(base)
        listing.pop("index", None)
        pages = fmeta.get("pages")
        is_root = node.kind == "root"
        if pages is None:
            pages = (["index"] if is_root and idx is not None else []) + ["..."]
        names = [x for x in pages if isinstance(x, str)]
        excluded = {n[1:].removeprefix("./") for n in names if n.startswith("!")}
        listed = {
            n.removeprefix("./").split("/")[0]
            for n in names
            if not n.startswith(("!", "---", "[", "external:")) and n not in ("...", "z...a")
        }
        listed |= {n[3:].removeprefix("./") for n in names if n.startswith("...") and n != "..."}
        rest = sorted(n for n in listing if n not in listed and n not in excluded)

        for name in names:
            if name.startswith("!"):
                continue
            if name in ("...", "z...a"):
                seq = list(reversed(rest)) if name == "z...a" else rest
                for other in seq:
                    node.children.extend(resolve_entry(other, base, node))
                rest = []
                continue
            if SEPARATOR_RE.match(name) or META_LINK_RE.match(name):
                continue
            if name.startswith("..."):
                target = (base / name[3:].removeprefix("./")).resolve()
                if not (target.is_dir() and _inside(root, target)):
                    warn(f"meta.json: {name!r} names no folder")
                    continue
                inner = make_folder(target, node)
                if inner is None:
                    continue
                sub_children, inner.children = inner.children, []
                if inner.path is not None:
                    inner.kind = "page"
                    node.children.append(inner)
                for ch in sub_children:
                    ch.parent = node
                    node.children.append(ch)
                continue
            clean = name.removeprefix("./")
            if clean == "index":
                continue
            node.children.extend(resolve_entry(clean, base, node))

    fill(tree, root, meta)
    if not tree.children and tree.path is None:
        raise DocsPaperclipSyncError("meta.json lists no pages")
    return tree


def walk(node: Node):
    yield node
    for ch in node.children:
        yield from walk(ch)


def canonical_marker_id(external_id: str, repo: str, docs_dir: str) -> str:
    """Map seeded Windows file IDs to repo-local IDs, never by basename alone."""
    prefix = f"{repo}:"
    if not external_id.startswith(prefix):
        return external_id
    name = external_id[len(prefix):].replace("\\", "/")
    if not re.match(r"^[A-Za-z]:/", name):
        return external_id
    anchor = f"/{repo.rsplit('/', 1)[-1]}/{docs_dir.strip('/')}/"
    parts = name.split(anchor)
    if (len(parts) != 2 or not parts[1].endswith(PAGE_SUFFIXES)
            or any(p in ("", ".", "..") for p in parts[1].split("/"))):
        raise DocsPaperclipSyncError("Unrecognized legacy marker path; check destination markers privately")
    return f"{prefix}{docs_dir}/{parts[1]}"


def match_moves(new_ids: list[str], old_ids: list[str]) -> dict[str, str]:
    def parts(ext_id: str) -> list[str] | None:
        name = ext_id.split(":", 1)[1] if ":" in ext_id else ext_id
        if name.startswith("#"):
            return None
        p = name.split("/")
        p[-1] = p[-1].rsplit(".", 1)[0]
        if p[-1] == "index":
            p.pop()
        return p or None

    def common_end(a: list[str], b: list[str]) -> int:
        n = 0
        while n < min(len(a), len(b)) and a[-1 - n] == b[-1 - n]:
            n += 1
        return n

    taken = set(new_ids)
    orphans = {old: parts(old) for old in old_ids if old not in taken and parts(old)}
    moves: dict[str, str] = {}
    for new in new_ids:
        if new in old_ids or not (np := parts(new)):
            continue
        scores = {old: common_end(np, op) for old, op in orphans.items() if op}
        best = max(scores.values(), default=0)
        winners = [old for old, s in scores.items() if s == best]
        if best >= 1 and len(winners) == 1:
            moves[new] = winners[0]
            del orphans[winners[0]]
    return moves


def convert_mdx_to_markdown(
    node: Node,
    root: Path,
    repo: str,
    ref: str,
    docs_dir: str,
    page_urls: dict[str, str],
    warnings: list[str],
) -> str:
    def resolve_href(href: str) -> str:
        href = href.strip()
        parts = urllib.parse.urlsplit(href)
        if not href or href.startswith("#") or parts.scheme or parts.netloc:
            return href
        base = node.path.parent if node.path is not None else root
        base_rel = PurePosixPath(base.resolve().relative_to(root.resolve()).as_posix())
        frag = f"#{parts.fragment}" if parts.fragment else ""
        target = urllib.parse.unquote(parts.path)
        if not target:
            return href
        if target.startswith("/"):
            in_docs = _normalise_posix(PurePosixPath(target.lstrip("/")))
            in_repo = _normalise_posix(PurePosixPath(docs_dir) / target.lstrip("/")) if docs_dir not in ("", ".") else in_docs
        else:
            in_docs = _normalise_posix(base_rel / target)
            in_repo = _normalise_posix(PurePosixPath(docs_dir) / base_rel / target)
        if in_docs is not None:
            found = find_doc(root, in_docs)
            if found is not None:
                k = page_key(root, found)
                if k in page_urls:
                    return page_urls[k] + frag
        if in_repo is not None:
            return f"https://github.com/{repo}/blob/{urllib.parse.quote(ref)}/{urllib.parse.quote(in_repo)}{frag}"
        return href

    if node.path is None:
        raw_lines = [node.description, ""] if node.description else []
        for ch in node.children:
            u = page_urls.get(ch.key, "")
            desc = f" â€” {ch.description}" if ch.description else ""
            raw_lines.append(f"- **[{ch.title}]({u})**{desc}" if u else f"- **{ch.title}**{desc}")
        raw_body = "\n".join(raw_lines) + "\n"
        rel_source = docs_dir
    else:
        raw_text = node.path.read_bytes().decode("utf-8-sig", errors="replace")
        raw_body, _, _, _ = strip_front_matter_and_h1(raw_text)
        rel_in_docs = node.path.resolve().relative_to(root.resolve()).as_posix()
        rel_source = rel_in_docs if docs_dir in ("", ".") else f"{docs_dir}/{rel_in_docs}"

    def transform_prose(chunk: str) -> str:
        # Drop top-level ESM import/export lines outside fences
        chunk = re.sub(r"(?m)^(import|export)\s+[^\n]+$", "", chunk)

        # Convert <Card title="..." href="...">desc</Card>
        def repl_card(m: re.Match[str]) -> str:
            attrs, inner = m.group(1), m.group(2).strip()
            tm = re.search(r'title=["\']([^"\']+)["\']', attrs)
            hm = re.search(r'href=["\']([^"\']+)["\']', attrs)
            t = tm.group(1).strip() if tm else "Link"
            h = resolve_href(hm.group(1)) if hm else ""
            inner_clean = re.sub(r"\s+", " ", inner)
            suffix = f" â€” {inner_clean}" if inner_clean else ""
            return f"- **[{t}]({h})**{suffix}" if h else f"- **{t}**{suffix}"

        chunk = re.sub(r"<Card\b([^>]*)>([\s\S]*?)</Card>", repl_card, chunk)
        chunk = re.sub(r"</?(?:Cards|Columns)\b[^>]*>", "", chunk)

        # Convert <Callout type="..." title="...">...</Callout>
        def repl_callout(m: re.Match[str]) -> str:
            attrs, inner = m.group(1), m.group(2).strip()
            tm = re.search(r'type=["\']([^"\']+)["\']', attrs)
            ttm = re.search(r'title=["\']([^"\']+)["\']', attrs)
            kind = (tm.group(1).lower() if tm else "note")
            alert = {"warn": "WARNING", "warning": "WARNING", "error": "CAUTION", "danger": "CAUTION", "tip": "TIP"}.get(kind, "NOTE")
            head = f"> [!{alert}]" + (f" {ttm.group(1)}" if ttm else "")
            quoted = "\n".join(f"> {ln}" if ln.strip() else ">" for ln in inner.splitlines())
            return f"{head}\n{quoted}"

        chunk = re.sub(r"<Callout\b([^>]*)>([\s\S]*?)</Callout>", repl_callout, chunk)

        # Convert :::note / :::warning admonitions
        def repl_admonition(m: re.Match[str]) -> str:
            kind = m.group(1).lower()
            title = (m.group(2) or "").strip()
            inner = m.group(3).strip()
            alert = {"warn": "WARNING", "warning": "WARNING", "caution": "CAUTION", "danger": "CAUTION", "tip": "TIP", "important": "IMPORTANT"}.get(kind, "NOTE")
            head = f"> [!{alert}]" + (f" {title}" if title else "")
            quoted = "\n".join(f"> {ln}" if ln.strip() else ">" for ln in inner.splitlines())
            return f"{head}\n{quoted}"

        chunk = re.sub(r"(?m)^:::(note|tip|info|warn|warning|caution|danger|important)(?:[ \t]+([^\n]*))?\n([\s\S]*?)^:::[ \t]*$", repl_admonition, chunk)

        # Rewrite standard Markdown links [label](href) & ![alt](href)
        def repl_md_link(m: re.Match[str]) -> str:
            bang, label, target = m.group(1), m.group(2), m.group(3)
            # handle optional title: (url "title")
            url_part, sep, rest = target.strip().partition(" ")
            new_url = resolve_href(url_part)
            return f"{bang}[{label}]({new_url}{sep}{rest})"

        chunk = re.sub(r"(!?)\[([^\]]*)\]\(([^)]+)\)", repl_md_link, chunk)
        return chunk

    segments = FENCE_SPLIT_RE.split(raw_body)
    out_segments = [seg if idx % 2 == 1 else transform_prose(seg) for idx, seg in enumerate(segments)]
    cleaned = "".join(out_segments).strip()

    short_ref = ref[:7] if re.fullmatch(r"[0-9a-fA-F]{12,40}", ref) else ref
    source_url = f"https://github.com/{repo}/blob/{urllib.parse.quote(ref)}/{urllib.parse.quote(rel_source)}"
    commit_url = f"https://github.com/{repo}/commit/{urllib.parse.quote(ref)}"

    header_lines = [
        f"> **Synced from Git** (`docs-paperclip-sync`) Â· [`{repo}`](https://github.com/{repo}) Â· [`{rel_source}`]({source_url}) Â· [`{short_ref}`]({commit_url})",
    ]
    if node.description:
        header_lines.append(f">\n> {node.description}")
    sources = node.meta.get("sources")
    if isinstance(sources, list) and sources:
        src_links = ", ".join(
            f"[`{s}`](https://github.com/{repo}/blob/{urllib.parse.quote(ref)}/{urllib.parse.quote(str(s))})"
            for s in sources[:8]
        )
        header_lines.append(f">\n> **Tracked sources:** {src_links}")

    assembled = "\n".join(header_lines) + "\n\n" + cleaned
    if len(assembled) > MAX_BODY_LEN - 400:
        assembled = (
            assembled[: MAX_BODY_LEN - 600]
            + f"\n\n---\n*(Truncated to fit Paperclip 250 KB page limit â€” [view full file on GitHub]({source_url}))*\n"
        )
    return assembled


class PaperclipPagesClient:
    def __init__(self, base_url: str, api_key: str, project_id: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key.strip()
        self.project_id = project_id.strip()

    def _req(self, method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
        url = f"{self.base_url}{path}"
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "User-Agent": "celesnity-docs-paperclip-sync/1.0",
        }
        if data is not None:
            headers["Content-Type"] = "application/json"
        for attempt in range(4):
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            try:
                with urllib.request.urlopen(req, timeout=45) as resp:
                    raw = resp.read().decode("utf-8")
                    return json.loads(raw) if raw else None
            except urllib.error.HTTPError as err:
                err.close()  # Error bodies may echo confidential page content.
                if err.code in (429, 502, 503, 504) and attempt < 3:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise DocsPaperclipSyncError(f"Paperclip API {method} -> HTTP {err.code}") from err
            except urllib.error.URLError as err:
                if attempt < 3:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise DocsPaperclipSyncError(f"Paperclip API {method} network error") from err

    def list_pages(self) -> list[dict[str, Any]]:
        return self._req("GET", f"/api/projects/{self.project_id}/pages")

    def get_page(self, page_id: str) -> dict[str, Any]:
        return self._req("GET", f"/api/projects/{self.project_id}/pages/{page_id}")

    def create_page(self, title: str, body: str, parent_id: str | None) -> dict[str, Any]:
        return self._req(
            "POST",
            f"/api/projects/{self.project_id}/pages",
            {"title": title[:MAX_TITLE_LEN], "body": body, "parentId": parent_id, "ownerOnly": False},
        )

    def update_page(self, page_id: str, title: str, body: str, expected_revision: int) -> dict[str, Any]:
        return self._req(
            "PATCH",
            f"/api/projects/{self.project_id}/pages/{page_id}",
            {"title": title[:MAX_TITLE_LEN], "body": body, "expectedRevision": expected_revision},
        )


def last_sync_marker(body: str) -> re.Match[str] | None:
    # The stamp follows the rendered Markdown, which can itself contain marker examples.
    return next(reversed(list(SYNC_MARKER_RE.finditer(body or ""))), None)


def extract_sync_marker(body: str) -> dict[str, Any] | None:
    m = last_sync_marker(body)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except Exception:
        return None


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def body_drift(body: str, marker: dict[str, Any]) -> bool:
    match = last_sync_marker(body)
    assert match is not None
    before = body[:match.start()].removesuffix("\n\n")
    # Legacy stamps hashed before rstrip; renderers could end in one or two newlines.
    hashes = {content_hash(before + suffix) for suffix in ("", "\n", "\n\n")}
    return bool(body[match.end():].strip()) or marker.get("sha") not in hashes


def stamp_body(content: str, repo: str, external_id: str) -> tuple[str, str]:
    sha = content_hash(content)
    marker = json.dumps({"repo": repo, "external_id": external_id, "sha": sha}, separators=(",", ":"))
    return f"{content.rstrip()}\n\n<!-- docs-paperclip-sync: {marker} -->\n", sha


def sync_docs_to_paperclip(
    *,
    docs_dir_path: Path,
    repo: str,
    ref: str,
    docs_dir_label: str,
    base_url: str,
    api_key: str,
    project_id: str,
    company_prefix: str = "CEL",
    project_slug: str = "",
    parent_page_id: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    warnings: list[str] = []
    repo_short = repo.split("/", 1)[-1]
    tree = build_tree(docs_dir_path, warnings, fallback_title=repo_short)
    nodes = list(walk(tree))

    client = PaperclipPagesClient(base_url, api_key, project_id)
    existing_summaries = client.list_pages()

    # Fetch page bodies to inspect existing sync markers for this repo (or adopt Plane-migrated tree)
    details_by_id: dict[str, dict[str, Any]] = {}
    repo_marked: dict[str, dict[str, Any]] = {}  # external_id -> page detail

    # First index children by parentId + normalized title for adoption lookup
    by_parent_title: dict[tuple[str | None, str], list[dict[str, Any]]] = {}
    for s in existing_summaries:
        key = (s.get("parentId"), _norm_title(s["title"]))
        by_parent_title.setdefault(key, []).append(s)

    # Read page details concurrently (316 pages in ~1.5s)
    def _fetch_detail(summary: dict[str, Any]) -> dict[str, Any]:
        return client.get_page(summary["id"])

    with ThreadPoolExecutor(max_workers=12) as pool:
        for d in pool.map(_fetch_detail, existing_summaries):
            details_by_id[d["id"]] = d
            mk = extract_sync_marker(d.get("body", ""))
            if mk and mk.get("repo") == repo and isinstance(mk.get("external_id"), str):
                key = canonical_marker_id(mk["external_id"], repo, docs_dir_label)
                if key in repo_marked:
                    raise DocsPaperclipSyncError("Duplicate destination marker identity; resolve before syncing")
                repo_marked[key] = d

    new_ext_ids = [n.external_id(repo, docs_dir_path, docs_dir_label) for n in nodes]
    moves = match_moves(new_ext_ids, list(repo_marked.keys()))
    reserved = {repo_marked[key]["id"] for key in (*new_ext_ids, *moves.values()) if key in repo_marked}

    # Match existing page IDs top-down (marker first -> move match -> title+parent adoption!)
    claimed_ids: set[str] = set()
    adopted_ids: set[str] = set()
    for n in nodes:
        ext_id = n.external_id(repo, docs_dir_path, docs_dir_label)
        matched_detail = repo_marked.get(ext_id)
        if matched_detail is None and ext_id in moves:
            matched_detail = repo_marked.get(moves[ext_id])
        if matched_detail is not None and matched_detail["id"] not in claimed_ids:
            n.paperclip_id = matched_detail["id"]
            claimed_ids.add(matched_detail["id"])
            continue

        # Fallback adoption: match existing page under expected parent with exact normalized title
        expected_parent = parent_page_id if n.kind == "root" else (n.parent.paperclip_id if n.parent else None)
        if n.kind != "root" and expected_parent is None:
            continue
        candidates = [
            c for c in by_parent_title.get((expected_parent, _norm_title(n.title)), [])
            if c["id"] not in claimed_ids and c["id"] not in reserved
        ]
        # Also match repo shortname aliases on root (e.g., "1779-sdp" vs "sdp")
        if not candidates and n.kind == "root":
            for alt in (repo_short, repo_short.removeprefix("1779-")):
                candidates = [
                    c for c in by_parent_title.get((expected_parent, _norm_title(alt)), [])
                    if c["id"] not in claimed_ids and c["id"] not in reserved
                ]
                if candidates:
                    break
        if len(candidates) == 1:
            cid = candidates[0]["id"]
            mk = extract_sync_marker(details_by_id[cid].get("body", ""))
            if not mk or mk.get("repo") == repo:
                n.paperclip_id = cid
                claimed_ids.add(cid)
                adopted_ids.add(cid)

    ui_proj = project_slug.strip() or project_id
    pages_created = 0
    pages_updated = 0
    pages_unchanged = 0
    pages_archived = 0

    actions: list[dict[str, Any]] = []

    def record(action: str, source: str | None, page_id: str | None, *flags: str) -> None:
        actions.append(dict(action=action, source=source, page_id=page_id, flags=list(flags)))

    def page_app_url(pid: str) -> str:
        return f"/{company_prefix}/projects/{ui_proj}/pages/{pid}"

    # Pass 1: create any missing pages top-down so every node has a real UUID for cross-page links
    created_nodes: set[str] = set()
    for n in nodes:
        if n.paperclip_id is not None:
            continue
        pages_created += 1
        created_nodes.add(n.key)
        if dry_run:
            n.paperclip_id = f"dry-run-{hashlib.sha1(n.key.encode()).hexdigest()[:12]}"
        else:
            p_id = parent_page_id if n.kind == "root" else (n.parent.paperclip_id if n.parent else None)
            placeholder, _ = stamp_body(
                f"> Syncing `{repo}` (`{n.key}`)â€¦",
                repo,
                n.external_id(repo, docs_dir_path, docs_dir_label),
            )
            created = client.create_page(n.title, placeholder, p_id)
            n.paperclip_id = created["id"]
            details_by_id[created["id"]] = {**created, "body": placeholder}

    page_urls = {n.key: page_app_url(n.paperclip_id) for n in nodes if n.paperclip_id}

    # Pass 2: render final Markdown with resolved cross-page links and update if changed
    for n in nodes:
        assert n.paperclip_id is not None
        ext_id = n.external_id(repo, docs_dir_path, docs_dir_label)
        rendered = convert_mdx_to_markdown(
            n,
            docs_dir_path,
            repo=repo,
            ref=ref,
            docs_dir=docs_dir_label,
            page_urls=page_urls,
            warnings=warnings,
        )
        final_body, new_sha = stamp_body(rendered, repo, ext_id)

        if n.key in created_nodes:
            record("create", ext_id, None if dry_run else n.paperclip_id)
            if not dry_run:
                cur_rev = int(details_by_id[n.paperclip_id].get("currentRevision", 1))
                updated = client.update_page(n.paperclip_id, n.title, final_body, cur_rev)
                details_by_id[n.paperclip_id] = updated
            continue

        cur_detail = details_by_id[n.paperclip_id]
        old_mk = extract_sync_marker(cur_detail.get("body", ""))
        same_sha = old_mk is not None and old_mk.get("sha") == new_sha and old_mk.get("external_id") == ext_id
        same_title = cur_detail.get("title", "").strip() == n.title[:MAX_TITLE_LEN].strip()
        flags = []
        if n.paperclip_id in adopted_ids:
            flags.append("title-only-adoption")
        elif ext_id in moves:
            flags.append("source-moved")
        elif old_mk and old_mk.get("external_id") != ext_id:
            flags.append("legacy-source-id")
        if old_mk and body_drift(cur_detail.get("body", ""), old_mk):
            flags.append("possible-human-edit")
        if not same_title:
            flags.append("title-differs")
        if same_sha and same_title:
            if flags:
                record("unchanged", ext_id, n.paperclip_id, *flags)
            pages_unchanged += 1
            continue

        record("update", ext_id, n.paperclip_id, *flags)
        pages_updated += 1
        if not dry_run:
            cur_rev = int(cur_detail.get("currentRevision", 1))
            updated = client.update_page(n.paperclip_id, n.title, final_body, cur_rev)
            details_by_id[n.paperclip_id] = updated

    # Pass 3: mark previously synced pages of THIS repo that left navigation as [Archived]
    active_ext_ids = set(new_ext_ids)
    for old_ext_id, old_detail in repo_marked.items():
        if old_ext_id in active_ext_ids or old_detail["id"] in claimed_ids:
            continue
        old_title = old_detail.get("title", "")
        if old_title.startswith("[Archived] "):
            continue
        body = old_detail.get("body", "")
        flags = ["possible-human-edit"] if body_drift(body, extract_sync_marker(body) or {}) else []
        record("archive", None, old_detail["id"], *flags)
        pages_archived += 1
        if not dry_run:
            new_title = f"[Archived] {old_title}"[:MAX_TITLE_LEN]
            client.update_page(
                old_detail["id"],
                new_title,
                old_detail.get("body", ""),
                int(old_detail.get("currentRevision", 1)),
            )

    root_id = None if dry_run and tree.key in created_nodes else tree.paperclip_id
    root_url = f"{base_url.rstrip('/')}{page_app_url(root_id)}" if root_id else None
    return {
        "repo": repo,
        "ref": ref,
        "project_id": project_id,
        "dry_run": dry_run,
        "root_page_id": root_id,
        "root_page_url": root_url,
        "pages_total": len(nodes),
        "pages_created": pages_created,
        "pages_updated": pages_updated,
        "pages_unchanged": pages_unchanged,
        "pages_archived": pages_archived,
        "actions": actions,
        "warning_count": len(warnings),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync Fumadocs docs/ folder to Paperclip Project Pages.")
    parser.add_argument("docs_dir", nargs="?", default=os.environ.get("DOCS_DIR", "docs"), help="Docs folder path")
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""), help="owner/name")
    parser.add_argument("--ref", default=os.environ.get("GITHUB_SHA", "main"), help="Git commit SHA or branch")
    parser.add_argument("--url", default=os.environ.get("PAPERCLIP_URL", "https://paperclip.celesnity.com"))
    parser.add_argument("--api-key", default=os.environ.get("PAPERCLIP_API_KEY", ""))
    parser.add_argument("--project-id", default=os.environ.get("PAPERCLIP_PROJECT_ID", ""))
    parser.add_argument("--company-prefix", default=os.environ.get("PAPERCLIP_COMPANY_PREFIX", "CEL"))
    parser.add_argument("--project-slug", default=os.environ.get("PAPERCLIP_PROJECT_SLUG", ""))
    parser.add_argument("--parent-page-id", default=os.environ.get("PAPERCLIP_PARENT_PAGE_ID", ""))
    parser.add_argument("--dry-run", action="store_true", help="Preview per-page actions without writing to Paperclip")
    parser.add_argument("--json-output", default="", help="Optional path to write result JSON")
    args = parser.parse_args()

    docs_path = Path(args.docs_dir)
    if not (docs_path / META_FILENAME).is_file():
        print(f"No {docs_path / META_FILENAME} found â€” nothing to sync.")
        return 0
    if not args.repo or "/" not in args.repo:
        print("Error: --repo (or GITHUB_REPOSITORY) must be set as owner/name.", file=sys.stderr)
        return 2
    if not args.api_key or not args.project_id:
        print(
            "Warning: PAPERCLIP_API_KEY or PAPERCLIP_PROJECT_ID not set â€” skipping Paperclip docs sync.",
            file=sys.stderr,
        )
        return 0

    try:
        res = sync_docs_to_paperclip(
            docs_dir_path=docs_path,
            repo=args.repo,
            ref=args.ref,
            docs_dir_label=PurePosixPath(args.docs_dir).as_posix(),
            base_url=args.url,
            api_key=args.api_key,
            project_id=args.project_id,
            company_prefix=args.company_prefix or "CEL",
            project_slug=args.project_slug,
            parent_page_id=args.parent_page_id.strip() or None,
            dry_run=args.dry_run,
        )
    except DocsPaperclipSyncError as exc:
        print(f"docs-paperclip-sync failed: {exc}", file=sys.stderr)
        return 1
    except (KeyError, TypeError, ValueError, OSError) as exc:
        # Parser and API schema errors can contain raw input. Log the class only.
        print(f"docs-paperclip-sync failed: {type(exc).__name__} reading sync data", file=sys.stderr)
        return 1

    if args.json_output:
        Path(args.json_output).write_text(json.dumps(res, indent=2), encoding="utf-8")

    mode = " (DRY RUN)" if res["dry_run"] else ""
    print(f"### Docs on Paperclip{mode}\n")
    if res["root_page_url"]:
        print(f"[Open the docs]({res['root_page_url']})\n")
    print(
        f"created {res['pages_created']} Â· updated {res['pages_updated']} Â· "
        f"unchanged {res['pages_unchanged']} Â· archived {res['pages_archived']} "
        f"(total {res['pages_total']})\n"
    )
    for row in res["actions"]:
        # Only source identifiers, target IDs and controlled enums reach the summary.
        keys = " ".join(f"{key}=`{urllib.parse.quote(row[key], safe='/.:#-')}`"
                        for key in ("source", "page_id") if row[key] is not None)
        print(f"- {row['action']} {keys}" + "".join(f" [{flag}]" for flag in row["flags"]))
    if res["warning_count"]:
        print(f"Navigation warnings: {res['warning_count']} (check meta.json locally).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
