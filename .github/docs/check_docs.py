#!/usr/bin/env python3
# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Check a repository's docs folder before Plan syncs it.

Usage: check_docs.py [docs_dir] [--base REF] [--skip-freshness]   (docs_dir defaults to docs)

With --base (a branch or commit, e.g. origin/main), it also checks the docs follow the change: every file the
branch changed (committed or not) is looked up in the pages' `sources:`. A page that documents a changed file
must change too, or the check fails and names it; changed code that no page documents is a warning, and so is a
change with no changelog entry. --skip-freshness turns this off (CI passes it for the `skip-docs` label).

Errors (exit 1): docs.json missing or broken, navigation entries without a file, pages without a title or
description, broken links between pages, links to repository files that do not exist, missing images,
unbalanced component tags, components Plan does not render, `import`/`export` lines, unclosed code fences.
Warnings: pages not in the navigation, pages without `sources:`, code fences without a language, a `# heading`
repeating the title, long descriptions, a description that repeats the title or another page's, long ledes,
em dashes, icon names Plan cannot draw, `{…}` expressions. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

BLOCK_COMPONENTS = {
    "Note", "Info", "Tip", "Check", "Warning", "Danger", "Callout",
    "Steps", "Step", "Tabs", "Tab", "CodeGroup", "AccordionGroup", "Accordion",
    "Columns", "CardGroup", "Card", "ParamField", "ResponseField", "Expandable", "Update", "Frame",
    "RequestExample", "ResponseExample",
}  # fmt: skip
# the Lucide icons Plan draws for icon="…" (packages/editor/scripts/docs-icons.mjs: keep the two lists in step)
ICONS = {
    "activity", "arrow-right", "arrow-up-right", "binary", "blocks", "book", "book-open", "bot", "box", "boxes",
    "brain", "calendar", "chart-line", "circle-alert", "circle-check", "circle-help", "clock", "cloud", "code",
    "compass", "cpu", "database", "file", "file-code", "file-text", "flag", "flask-conical", "folder", "gauge",
    "git-branch", "github", "globe", "info", "key", "layers", "lightbulb", "link", "list", "lock", "map", "network",
    "package", "play", "puzzle", "rocket", "scale", "search", "server", "settings", "shield", "sparkles", "target",
    "terminal", "triangle-alert", "trophy", "users", "workflow", "wrench", "zap",
    # Font Awesome names drawn with the Lucide icon of the same meaning
    "gear", "bolt", "cube", "cubes", "flask", "circle-question", "circle-info", "triangle-exclamation",
    "circle-exclamation", "list-check", "magnifying-glass", "chart-simple", "microchip",
}  # fmt: skip
INLINE_COMPONENTS = {"Badge", "Tooltip", "Icon"}
PAGE_SUFFIXES = (".mdx", ".md")
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".avif"}
FRONT_MATTER = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
TAG = re.compile(r"<(/?)([A-Z][A-Za-z0-9]*)((?:\s(?:[^<>\"']|\"[^\"]*\"|'[^']*')*?)?)\s*(/?)>")
LINK = re.compile(r"(!?)\[([^\]]*)\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
HREF_ATTR = re.compile(r"""\bhref\s*=\s*["']([^"']+)["']""")
ESM = re.compile(r"""^(?:import\s+(?:["']|[\w*{][^;]*\sfrom\s)|export\s+(?:const|let|var|function|default|\{))""")
EXPRESSION = re.compile(r"(?<![=\w])\{[^}]*\}")
INLINE_CODE = re.compile(r"(`+).+?\1")
ICON_ATTR = re.compile(r"""\bicon\s*=\s*["']([^"']+)["']""")
LEDE_WORDS = 45
# changed files that never need a docs change: tests, lock files, CI, editor and tool settings, Markdown outside
# the docs folder (README and CHANGELOG are prose already)
NOT_CODE = re.compile(
    r"""(^|/)(tests?|__tests__|__snapshots__|fixtures|\.github|\.vscode|\.idea|\.claude)/"""
    r"""|(^|/)(test_[^/]*|[^/]*_test)\.py$|\.(test|spec)\.[jt]sx?$"""
    r"""|(^|/)([^/]*\.lock|package-lock\.json|pnpm-lock\.yaml|\.gitignore|\.gitattributes|\.pre-commit-config\.yaml"""
    r"""|\.editorconfig|LICENSE[^/]*|NOTICE[^/]*)$|\.(md|mdx|txt)$""",
    re.I,
)


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, where: str, message: str) -> None:
        self.errors.append(f"{where}: {message}")

    def warn(self, where: str, message: str) -> None:
        self.warnings.append(f"{where}: {message}")


def front_matter(text: str) -> tuple[dict[str, str], str, int]:
    """(flat keys, body, line number where the body starts)"""
    match = FRONT_MATTER.match(text)
    if not match:
        return {}, text, 1
    values = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep and key.strip() and not key.startswith((" ", "\t", "-")):
            values[key.strip().lower()] = value.strip().strip("\"'")
    return values, text[match.end() :], match.group(0).count("\n") + 1


def find_page(docs: Path, entry: str) -> Path | None:
    entry = entry.strip().strip("/") or "index"
    names = [entry] if entry.endswith(PAGE_SUFFIXES) else [entry + s for s in PAGE_SUFFIXES]
    names += [f"{entry}/index{s}" for s in PAGE_SUFFIXES]
    root = docs.resolve()
    for name in names:
        path = (docs / name).resolve()
        if (root == path or root in path.parents) and path.is_file():
            return path
    return None


def navigation_entries(nav, report: Report) -> list[str]:
    entries: list[str] = []

    def items(values, where: str) -> None:
        if values is None:
            return
        if not isinstance(values, list):
            report.error("docs.json", f"{where} must be a list")
            return
        for item in values:
            if isinstance(item, str):
                entries.append(item)
            elif isinstance(item, dict) and "group" in item:
                items(item.get("pages"), f"group {item['group']!r}")
            else:
                report.error("docs.json", f"{where}: entry Plan cannot read: {json.dumps(item)[:80]}")

    if isinstance(nav, list):
        nav = {"groups": nav}
    if not isinstance(nav, dict):
        report.error("docs.json", "navigation must be an object")
        return entries
    for tab in nav.get("tabs") or []:
        if not isinstance(tab, dict) or not tab.get("tab"):
            report.error("docs.json", "every tab needs a `tab` name")
            continue
        items(tab.get("pages"), f"tab {tab['tab']!r}")
        items(tab.get("groups"), f"tab {tab['tab']!r}")
    items(nav.get("groups"), "navigation.groups")
    items(nav.get("pages"), "navigation.pages")
    for key in ("anchors", "dropdowns", "versions", "languages", "products"):
        if nav.get(key):
            report.warn("docs.json", f"navigation.{key} is not shown in Plan; use tabs and groups")
    return entries


def strip_code(lines: list[str], where: str, start: int, report: Report) -> list[tuple[int, str]]:
    """The lines outside code fences, with their numbers; checks fences on the way."""
    out: list[tuple[int, str]] = []
    fence: str | None = None
    fence_line = 0
    for number, line in enumerate(lines, start):
        match = FENCE.match(line)
        if fence is None and match:
            fence, fence_line = match.group(1), number
            info = match.group(2).strip()
            if not info:
                report.warn(f"{where}:{number}", "code fence without a language")
            continue
        if fence is not None:
            if line.strip().startswith(fence) and not line.strip().strip(fence[0]):
                fence = None
            continue
        out.append((number, line))
    if fence is not None:
        report.error(f"{where}:{fence_line}", "code fence is never closed")
    return out


def check_link(target: str, page: Path, docs: Path, repo: Path, nav_files: set[Path], where: str, report: Report):
    parts = urlsplit(target)
    if parts.scheme or parts.netloc or target.startswith(("#", "mailto:")):
        return
    path = unquote(parts.path)
    if not path:
        return
    if path.startswith("/"):
        found = find_page(docs, path)
        if found is None:
            report.error(where, f"link {target} names no docs page")
        elif found not in nav_files:
            report.warn(where, f"link {target} points at a page that is not in docs.json")
        return
    candidate = (page.parent / path).resolve()
    if docs.resolve() in candidate.parents or candidate == docs.resolve():
        found = find_page(candidate.parent, candidate.name) if not candidate.is_file() else candidate
        if found is None and not candidate.exists():
            report.error(where, f"link {target} points at nothing")
        elif found is not None and found.suffix in PAGE_SUFFIXES and found not in nav_files:
            report.warn(where, f"link {target} points at a page that is not in docs.json")
        return
    if repo.resolve() not in candidate.parents:
        report.error(where, f"link {target} leaves the repository")
    elif not candidate.exists():
        report.error(where, f"link {target} points at a repository file that does not exist")


def check_lede(lines: list[tuple[int, str]], where: str, report: Report) -> None:
    """The first paragraph is shown in large italics under the title: it should be one sentence."""
    paragraph: list[str] = []
    first = 0
    for number, line in lines:
        text = line.strip()
        if not text:
            if paragraph:
                break
            continue
        if not paragraph and text.startswith(("<", "#", "|", "-", "*", ">", "!", "1.")):
            return  # the page opens with something else; nothing is shown as the lede
        if not paragraph:
            first = number
        paragraph.append(text)
    words = len(" ".join(paragraph).split())
    if words > LEDE_WORDS:
        report.warn(
            f"{where}:{first}",
            f"the lede is {words} words; Plan shows it in large italics under the title, keep it to one sentence",
        )


def check_page(page: Path, docs: Path, repo: Path, nav_files: set[Path], report: Report) -> dict[str, str]:
    """Check one page; returns its front matter."""
    where = str(page.relative_to(repo)) if repo in page.parents else str(page)
    text = page.read_text(encoding="utf-8-sig", errors="replace")
    meta, body, start = front_matter(text)
    is_changelog = page.stem == "changelog"
    if not meta.get("title"):
        report.error(where, "front matter needs a `title`")
    if not meta.get("description"):
        report.error(where, "front matter needs a `description`")
    elif len(meta["description"]) > 160:
        report.warn(where, f"description is {len(meta['description'])} characters; keep it under ~140")
    elif meta.get("title") and meta["description"].rstrip(".").casefold() == meta["title"].casefold():
        report.warn(where, "description repeats the title; say what the page covers or what the reader can do")
    if "sources" not in meta and not is_changelog:
        report.warn(where, "front matter has no `sources:`; updates cannot find this page from the code")

    lines = strip_code(body.splitlines(), where, start, report)
    check_lede(lines, where, report)
    dashes = [number for number, line in lines if "\u2014" in INLINE_CODE.sub("", line)]
    if dashes:
        report.warn(
            f"{where}:{dashes[0]}",
            f"{len(dashes)} line(s) with an em dash; use a comma, a colon, parentheses or two sentences",
        )
    stack: list[tuple[str, int]] = []
    for number, line in lines:
        at = f"{where}:{number}"
        if ESM.match(line.strip()):
            report.error(at, "`import`/`export` lines are not rendered by Plan; remove them")
        if re.match(r"^#\s", line) and meta.get("title"):
            report.warn(at, "a `# heading` repeats the page title; start sections at `##`")
        plain = INLINE_CODE.sub("", line)
        for match in TAG.finditer(plain):
            closing, name, _, self_closing = match.groups()
            for icon in ICON_ATTR.findall(match.group(3) or ""):
                if icon not in ICONS:
                    report.warn(at, f'icon="{icon}" is not one Plan draws (shown as a point); see authoring.md')
            if name in INLINE_COMPONENTS:
                continue
            if name not in BLOCK_COMPONENTS:
                if closing:
                    continue
                report.error(at, f"<{name}> is not a component Plan renders (see authoring.md)")
                continue
            if self_closing:
                continue
            if closing:
                if not stack or stack[-1][0] != name:
                    report.error(at, f"</{name}> closes nothing (open: {stack[-1][0] if stack else 'none'})")
                else:
                    stack.pop()
            else:
                stack.append((name, number))
        outside_tags = TAG.sub("", plain)
        if EXPRESSION.search(outside_tags):
            report.warn(at, "`{…}` is shown as text in Plan; MDX expressions are not evaluated")
        for match in LINK.finditer(plain):
            is_image, _, target = match.groups()
            if is_image:
                parts = urlsplit(target)
                if not parts.scheme and not target.startswith("//"):
                    image = (docs / target.lstrip("/")) if target.startswith("/") else (page.parent / target)
                    image = image.resolve()
                    if docs.resolve() not in image.parents:
                        report.error(at, f"image {target} must be inside the docs folder")
                    elif not image.is_file():
                        report.error(at, f"image {target} does not exist")
                    elif image.suffix.lower() not in IMAGE_SUFFIXES:
                        report.error(at, f"{target} is not an image Plan can store")
                    if not match.group(2).strip():
                        report.warn(at, f"image {target} has no alt text")
            else:
                check_link(target, page, docs, repo, nav_files, at, report)
        for href in HREF_ATTR.findall(plain):
            check_link(href, page, docs, repo, nav_files, at, report)
    for name, number in stack:
        report.error(f"{where}:{number}", f"<{name}> is never closed")
    return meta


def source_patterns(meta: dict[str, str]) -> list[str]:
    """The `sources:` of a page: `[a, b]` or a single path, repository-relative."""
    raw = meta.get("sources", "").strip()
    items = raw[1:-1].split(",") if raw.startswith("[") and raw.endswith("]") else [raw]
    return [item.strip().strip("\"'").removeprefix("./") for item in items if item.strip().strip("\"'")]


def covers(pattern: str, path: str) -> bool:
    """Whether a `sources:` entry names a file: an exact path, a folder (with or without a trailing slash),
    or a glob where `*` stays within a folder and `**` crosses folders."""
    if not any(char in pattern for char in "*?["):
        folder = pattern.rstrip("/")
        return path == folder or path.startswith(folder + "/")
    regex = ""
    i = 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            regex, i = regex + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            regex, i = regex + ".*", i + 2
        elif pattern[i] == "*":
            regex, i = regex + "[^/]*", i + 1
        elif pattern[i] == "?":
            regex, i = regex + "[^/]", i + 1
        else:
            regex, i = regex + re.escape(pattern[i]), i + 1
    return re.fullmatch(regex, path) is not None


def git(repo: Path, *args: str) -> list[str]:
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True)
    return [line for line in result.stdout.splitlines() if line]


def changed_files(repo: Path, base: str) -> list[str]:
    """Files changed since the branch left `base`: commits, staged and unstaged edits, new untracked files."""
    fork = git(repo, "merge-base", base, "HEAD")[0]
    changed = git(repo, "diff", "--name-only", fork) + git(repo, "ls-files", "--others", "--exclude-standard")
    return sorted(set(changed))


def check_freshness(docs: Path, repo: Path, base: str, pages: dict[Path, dict[str, str]], report: Report) -> None:
    """The docs move with the code: a page whose `sources:` name a changed file must change as well."""
    try:
        changed = changed_files(repo, base)
    except (subprocess.CalledProcessError, IndexError, FileNotFoundError) as exc:
        detail = exc.stderr.strip() if isinstance(exc, subprocess.CalledProcessError) else str(exc)
        report.error("freshness", f"cannot compare with {base!r} ({detail or 'no common commit'}); fetch it first")
        return
    docs_rel = docs.resolve().relative_to(repo.resolve()).as_posix()
    in_docs = docs_rel + "/" if docs_rel != "." else ""
    touched = {path for path in changed if path.startswith(in_docs)}
    code = [path for path in changed if not path.startswith(in_docs) and not NOT_CODE.search(path)]
    stale: dict[tuple[str, ...], list[str]] = {}
    uncovered: list[str] = []
    for path in code:
        owners = tuple(
            sorted(
                page.resolve().relative_to(repo.resolve()).as_posix()
                for page, meta in pages.items()
                if any(covers(pattern, path) for pattern in source_patterns(meta))
            )
        )
        if not owners:
            uncovered.append(path)
        elif not touched.intersection(owners):
            stale.setdefault(owners, []).append(path)
    for owners, paths in stale.items():
        shown = ", ".join(paths[:5]) + (f" and {len(paths) - 5} more" if len(paths) > 5 else "")
        if len(owners) == 1:
            pages_said = f"{owners[0]} did not"
        else:
            pages_said = f"none of the {len(owners)} pages that list it did ({', '.join(owners)}); one is enough"
        report.error(
            "freshness",
            f"{shown} changed but {pages_said}; update the page (run the update-docs skill), "
            "or label the pull request `skip-docs` if the change does not affect what the docs say",
        )
    if uncovered:
        shown = ", ".join(uncovered[:8]) + (f" and {len(uncovered) - 8} more" if len(uncovered) > 8 else "")
        report.warn(
            "freshness",
            f"no page lists {shown} in its `sources:`; document it on the page for that part, or in a new section "
            "if it is a new part",
        )
    changelog = f"{in_docs}changelog.mdx"
    if code and changelog not in touched and (docs / "changelog.mdx").exists():
        report.warn("freshness", "code changed but changelog.mdx has no entry; add one if it changes behaviour")


def find_repo_root(docs: Path) -> Path:
    for candidate in [docs.resolve(), *docs.resolve().parents]:
        if (candidate / ".git").exists():
            return candidate
    return docs.resolve().parent


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Check a repository's docs folder before Plan syncs it.")
    parser.add_argument("docs", nargs="?", default="docs", help="the docs folder (default: docs)")
    parser.add_argument("--base", help="also check the docs follow the changes since this branch or commit")
    parser.add_argument("--skip-freshness", action="store_true", help="ignore --base (the `skip-docs` label)")
    args = parser.parse_args(argv[1:])
    docs = Path(args.docs)
    report = Report()
    config_path = docs / "docs.json"
    if not config_path.is_file():
        print(f"error: {config_path} not found", file=sys.stderr)
        return 1
    try:
        config = json.loads(config_path.read_text(encoding="utf-8-sig"))
    except ValueError as exc:
        print(f"error: docs.json is not valid JSON: {exc}", file=sys.stderr)
        return 1
    repo = find_repo_root(docs)
    if not isinstance(config, dict):
        report.error("docs.json", "must be an object")
        config = {}
    if not config.get("name"):
        report.warn("docs.json", "no `name`; Plan will call the repository page 'Docs'")

    nav_files: set[Path] = set()
    for entry in navigation_entries(config.get("navigation") or {}, report):
        found = find_page(docs, entry)
        if found is None:
            report.error("docs.json", f"{entry!r} has no {entry}.mdx or {entry}.md")
        elif found in nav_files and found.stem != "index":
            report.warn("docs.json", f"{entry!r} is listed more than once")
        else:
            nav_files.add(found)
    index = find_page(docs, "index")
    if index is None:
        report.warn("docs.json", "no index.mdx: Plan builds the repository page from cards only")
    else:
        nav_files.add(index)
    if not nav_files:
        report.error("docs.json", "the navigation lists no pages")

    seen: dict[str, Path] = {}
    metas: dict[Path, dict[str, str]] = {}
    for page in sorted(nav_files):
        metas[page] = check_page(page, docs, repo, nav_files, report)
        description = metas[page].get("description", "").strip().casefold()
        if description in seen:
            report.warn(
                str(page.relative_to(repo)) if repo in page.parents else str(page),
                f"same description as {seen[description].name}; each page needs its own",
            )
        elif description:
            seen[description] = page
    for page in sorted(p.resolve() for p in docs.rglob("*") if p.suffix in PAGE_SUFFIXES):
        if page not in nav_files and not any(part.startswith(".") for part in page.relative_to(docs.resolve()).parts):
            report.warn(str(page.relative_to(repo)), "not in docs.json, so not shown in Plan")
    if args.base and args.skip_freshness:
        print("freshness: skipped (skip-docs)")
    elif args.base:
        check_freshness(docs, repo, args.base, metas, report)

    for line in report.warnings:
        print(f"warning: {line}")
    for line in report.errors:
        print(f"error: {line}")
    print(f"{len(nav_files)} pages, {len(report.errors)} errors, {len(report.warnings)} warnings")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
