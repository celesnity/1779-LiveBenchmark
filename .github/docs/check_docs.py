#!/usr/bin/env python3
# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Check a repository's docs folder before Plan syncs it.

Usage: check_docs.py [docs_dir] [--base REF] [--pr N] [--skip-freshness]   (docs_dir defaults to docs)

The docs are Fumadocs: MDX pages, `meta.json` files for the navigation (Fumadocs page conventions) and the
fumadocs-ui components Plan renders (see references/authoring.md).

With --base (a branch or commit, e.g. origin/main), it also checks the docs follow the change: every file the
branch changed (committed or not) is looked up in the pages' `sources:`. A page that documents a changed file
must change too, or the check fails and names it, and so does changed code with no changelog entry; changed
code that no page documents is a warning. With --pr N, a changelog that does not mention `#N` yet is a warning.
--skip-freshness turns this off (CI passes it for the `skip-docs` label).

Errors (exit 1): docs/meta.json missing, a meta.json that is not valid JSON or has fields of the wrong type,
`pages` entries that name no page or folder, a page or folder listed twice, pages without a title or
description, broken links between pages, links to repository files that do not exist, missing images,
unbalanced component tags, components Plan does not render (Mintlify ones included), components missing a
required attribute, `import`/`export` lines, unclosed code fences or `:::` directives, Twoslash code blocks.
Warnings: pages in no meta.json, unused meta.json files, pages without `sources:`, front matter keys Plan does
not read, code fences without a language or with options Plan ignores, a `# heading` repeating the title, long
descriptions, a description that repeats the title or another page's, long ledes, em dashes, icon names Plan
cannot draw, `{…}` expressions, changelog headings that are not dates in order, pages over ~3,000 words,
lines over 1,500 characters, mentions of Mintlify's `docs.json`, a "What's new" section on the landing page
(the changelog owns that). Standard library only.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

# fumadocs-ui components Plan renders, with the attributes each one needs
COMPONENTS = {
    "Callout": (), "Cards": (), "Card": ("title",), "Steps": (), "Step": (), "Tabs": ("items",), "Tab": ("value",),
    "Accordions": (), "Accordion": ("title",), "Files": (), "Folder": ("name",), "File": ("name",),
    "TypeTable": ("type",), "Banner": (), "InlineTOC": (), "ImageZoom": ("src",),
}  # fmt: skip
# attributes that may hold a `{…}` expression other than a number or boolean
EXPRESSION_ATTRIBUTES = {("Tabs", "items"), ("TypeTable", "type"), ("Accordions", "defaultValue")}
CALLOUT_TYPES = {"info", "warn", "error", "success", "idea"}
UNSUPPORTED = {
    "AutoTypeTable": "it reads TypeScript at build time; write a <TypeTable> by hand",
    "GithubInfo": "it calls the GitHub API and the repositories are private; link the repository instead",
    "include": "Plan does not resolve includes; put the text on the page",
    "DynamicCodeBlock": "Plan renders code blocks from fences; write a fenced block",
}
# Mintlify components and their Fumadocs replacement (scripts/migrate_to_fumadocs.py converts most of them)
MINTLIFY = {
    "Note": '<Callout type="info">', "Info": '<Callout type="info">', "Tip": '<Callout type="idea">',
    "Check": '<Callout type="success">', "Warning": '<Callout type="warn">', "Danger": '<Callout type="error">',
    "CardGroup": "<Cards>", "Columns": "<Cards>", "CodeGroup": 'adjacent code blocks with tab="…"',
    "AccordionGroup": "<Accordions>", "ParamField": "<TypeTable>", "ResponseField": "<TypeTable>",
    "Expandable": "<TypeTable>", "Update": "a `## YYYY-MM-DD` heading with bullets", "Frame": "an image and an italic caption",
    "RequestExample": "plain code blocks", "ResponseExample": "plain code blocks", "Badge": "plain text",
    "Tooltip": "plain text", "Icon": "plain text", "Snippet": "the text itself",
}  # fmt: skip
# the Lucide icons Plan draws for icon="…" (packages/editor/scripts/docs-icons.mjs: keep the two lists in step)
ICONS = {
    "activity", "alert-triangle", "archive", "arrow-right", "arrow-up-right", "atom", "bar-chart-3", "binary",
    "blocks", "bolt", "book", "book-open", "bot", "box", "boxes", "brain", "bug", "calendar", "chart-bar",
    "chart-line", "check", "circle-alert", "circle-check", "circle-help", "clock", "cloud", "code", "cog",
    "compass", "cpu", "database", "dices", "download", "file", "file-code", "file-json", "file-text", "files",
    "flag", "flask-conical", "folder", "folder-code", "folder-tree", "gauge", "git-branch", "git-merge",
    "git-pull-request", "github", "globe", "graduation-cap", "hammer", "hard-drive", "history", "info", "key",
    "layers", "layout-dashboard", "library", "lightbulb", "line-chart", "link", "list", "list-check",
    "list-checks", "lock", "map", "microscope", "network", "package", "play", "plug", "plus", "puzzle",
    "rocket", "route", "ruler", "scale", "scroll-text", "search", "send", "server", "settings", "shield",
    "shield-check", "sigma", "sparkles", "split", "square-terminal", "star", "table", "target", "terminal",
    "test-tube", "test-tubes", "timer", "triangle-alert", "trophy", "upload", "users", "wand", "waves", "wind",
    "workflow", "wrench", "zap",
}  # fmt: skip


def icon_key(name: str) -> str:
    """Plan's reader matches icon names as these do: `flask-conical`, `FlaskConical` and `flask_conical` are one icon."""
    return re.sub(r"[^a-z0-9]", "", name.lower())


ICON_KEYS = {icon_key(name) for name in ICONS}
FRONT_MATTER_KEYS = {"title", "description", "icon", "sources", "full"}
META_KEYS = {
    "title": str, "description": str, "icon": str, "pages": list, "root": bool, "defaultOpen": bool,
    "collapsible": bool, "$schema": str,
}  # fmt: skip
DIRECTIVES = {"note", "tip", "info", "warn", "warning", "danger", "success", "idea", "error"}
PAGE_SUFFIXES = (".mdx", ".md")
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".avif"}
FRONT_MATTER = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
TAG_START = re.compile(r"<(/?)([A-Z][A-Za-z0-9]*|include)(?=[\s/>])")
LINK = re.compile(r"(!?)\[([^\]]*)\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
ESM = re.compile(r"""^(?:import\s+(?:["']|[\w*{][^;]*\sfrom\s)|export\s+(?:const|let|var|function|default|\{))""")
EXPRESSION = re.compile(r"\{[^}]*\}")
INLINE_CODE = re.compile(r"(`+).+?\1")
EMPTY_CELL = re.compile(r"\|\s*—\s*(?=\|)")
MATH_BLOCK = re.compile(r"\$\$.*?\$\$", re.S)
MATH_INLINE = re.compile(r"(?<![\\$])\$(?!\s)[^$\n]+?(?<![\\\s])\$")
DIRECTIVE = re.compile(r"^\s*(:{3,})\s*([A-Za-z][\w-]*)?")
SEPARATOR = re.compile(r"^---(?:\[([^\]]*)\])?(.*?)---$")
META_LINK = re.compile(r"^(?:external:)?(?:\[([^\]]*)\])?\[([^\]]+)\]\(([^)]+)\)$")
FENCE_OPTION = re.compile(r"""([\w-]+)=("[^"]*"|'[^']*'|\S+)|(\S+)""")
FENCE_OPTIONS = {"title", "tab", "lineNumbers"}
# a page longer than this is split by the reader's question; a longer line is split into paragraphs or a list
MAX_WORDS = 3000
MAX_LINE = 1500
WORD = re.compile(r"[^\W_][\w'’-]*")
WHATS_NEW = re.compile(r"^#{2,3}\s+what['’]s new\b", re.IGNORECASE)
DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:\s*\[#[^\]]+\])?$")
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
        if sep and key.strip() and not key.startswith((" ", "\t", "-", "#")):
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


def display(path: Path, repo: Path) -> str:
    path = path.resolve()
    return path.relative_to(repo.resolve()).as_posix() if repo.resolve() in path.parents else str(path)


# --- navigation: meta.json ----------------------------------------------------------------------------------


class Navigation:
    """Walks the meta.json tree the way Fumadocs builds its page tree, collecting the pages it shows."""

    def __init__(self, docs: Path, repo: Path, report: Report) -> None:
        self.docs = docs.resolve()
        self.repo = repo
        self.report = report
        self.pages: dict[Path, str] = {}  # page -> the meta.json (or folder) that put it in the navigation
        self.folders: dict[Path, str] = {}
        self.metas: dict[Path, dict] = {}
        self.tabs: list[Path] = []
        self.hidden: set[Path] = set()  # pages and folders a meta.json leaves out on purpose (`!name`)

    def where(self, folder: Path) -> str:
        return display(folder / "meta.json", self.repo)

    def read_meta(self, folder: Path) -> dict | None:
        path = folder / "meta.json"
        if not path.is_file():
            return None
        where = self.where(folder)
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except ValueError as exc:
            self.report.error(where, f"not valid JSON: {exc}")
            return {}
        if not isinstance(data, dict):
            self.report.error(where, "must be an object")
            return {}
        for key, value in data.items():
            expected = META_KEYS.get(key)
            if expected is None:
                self.report.warn(where, f"`{key}` is not read by Plan")
            elif not isinstance(value, expected):
                self.report.error(where, f"`{key}` must be a {expected.__name__.replace('str', 'string')}")
        pages = data.get("pages")
        if isinstance(pages, list) and not all(isinstance(item, str) for item in pages):
            self.report.error(where, "every `pages` entry must be a string")
            data["pages"] = [item for item in pages if isinstance(item, str)]
        icon = data.get("icon")
        if isinstance(icon, str) and icon_key(icon) not in ICON_KEYS:
            self.report.warn(where, f'icon "{icon}" is not one Plan draws (shown as a point); see authoring.md')
        return data

    def add_page(self, page: Path, where: str, explicit: bool) -> None:
        if page in self.pages:
            if explicit:
                self.report.error(where, f"{display(page, self.repo)} is listed twice (also by {self.pages[page]})")
            return
        self.pages[page] = where

    def children(self, folder: Path) -> list[Path]:
        """Pages and folders directly inside a folder, in Fumadocs' default order: index, files, folders."""
        entries = [p for p in folder.iterdir() if not p.name.startswith((".", "_"))]
        files = sorted((p for p in entries if p.is_file() and p.suffix in PAGE_SUFFIXES), key=lambda p: p.name)
        files.sort(key=lambda p: p.stem != "index")
        folders = sorted((p for p in entries if p.is_dir()), key=lambda p: p.name)
        return files + folders

    def resolve(self, folder: Path, item: str) -> Path | None:
        name = item.removeprefix("./").strip("/")
        if not name or item.startswith("/"):
            return None
        target = (folder / name).resolve()
        if target != self.docs and self.docs not in target.parents:
            return None
        if target.is_dir():
            return target
        if target.suffix in PAGE_SUFFIXES and target.is_file():
            return target
        for suffix in PAGE_SUFFIXES:
            if target.with_name(target.name + suffix).is_file():
                return target.with_name(target.name + suffix)
        return None

    def walk(self, folder: Path, where: str, extract: bool = False) -> None:
        folder = folder.resolve()
        if folder in self.folders:
            self.report.error(
                where, f"folder {display(folder, self.repo)} is listed twice (also by {self.folders[folder]})"
            )
            return
        self.folders[folder] = where
        meta = self.read_meta(folder)
        own = self.where(folder)
        if meta is not None:
            self.metas[folder] = meta
        meta = meta or {}
        is_docs_root = folder == self.docs
        if meta.get("root") is True:
            if folder.parent != self.docs:
                self.report.warn(own, "`root: true` makes a tab; Plan shows tabs only for top-level folders")
            else:
                self.tabs.append(folder)
            if not meta.get("title"):
                self.report.warn(own, "a tab (`root: true`) without a `title` is named after its folder")
        items = meta.get("pages") if isinstance(meta.get("pages"), list) else ["..."]
        if not is_docs_root and not meta.get("root") and not extract:
            index = next((p for p in self.children(folder)[:1] if p.is_file() and p.stem == "index"), None)
            if index is not None and "index" not in items and "./index" not in items:
                self.add_page(index, own, explicit=False)
        excluded: set[Path] = set()
        rests = False
        for item in items:
            if item == "---" or SEPARATOR.match(item):
                match = SEPARATOR.match(item)
                if match and match.group(1) and icon_key(match.group(1)) not in ICON_KEYS:
                    self.report.warn(own, f"separator icon {match.group(1)!r} is not one Plan draws")
                continue
            if item in ("...", "z...a"):
                rests = True
                continue
            link = META_LINK.match(item)
            if link:
                icon, _, url = link.groups()
                if icon and icon_key(icon) not in ICON_KEYS:
                    self.report.warn(own, f"link icon {icon!r} is not one Plan draws")
                if url.startswith("/") and find_page(self.docs, urlsplit(url).path) is None:
                    self.report.error(own, f"link {item!r} names no docs page")
                continue
            if item.startswith("!"):
                target = self.resolve(folder, item[1:])
                if target is None:
                    self.report.warn(own, f"{item!r} excludes nothing: no page or folder {item[1:]!r}")
                else:
                    excluded.add(target)
                    self.hidden.add(target)
                continue
            if item.startswith("...") and len(item) > 3:
                target = self.resolve(folder, item[3:])
                if target is None or not target.is_dir():
                    self.report.error(own, f"{item!r} extracts nothing: no folder {item[3:]!r}")
                else:
                    self.walk(target, own, extract=True)
                continue
            target = self.resolve(folder, item)
            if target is None:
                self.report.error(own, f"{item!r} names no page or folder (looked for {item}.mdx, {item}.md, {item}/)")
            elif target.is_dir():
                self.walk(target, own)
            else:
                self.add_page(target, own, explicit=True)
        if rests:
            for child in self.children(folder):
                child = child.resolve()
                if child in excluded:
                    continue
                if child.is_dir():
                    if child not in self.folders and self.has_pages(child):
                        self.walk(child, own)
                elif child not in self.pages:
                    self.add_page(child, own, explicit=False)
        if is_docs_root:
            index = find_page(self.docs, "index")
            if index is not None and index.parent == self.docs:
                self.add_page(index, own, explicit=False)  # the repository's own page, listed or not

    def has_pages(self, folder: Path) -> bool:
        return any(p.suffix in PAGE_SUFFIXES for p in folder.rglob("*") if p.is_file())


def load_navigation(docs: Path, repo: Path, report: Report) -> Navigation:
    nav = Navigation(docs, repo, report)
    nav.walk(nav.docs, "docs")
    root = nav.metas.get(nav.docs, {})
    if not root.get("title"):
        report.warn(nav.where(nav.docs), "no `title`; Plan will call the repository page 'Docs'")
    for meta_file in sorted(nav.docs.rglob("meta.json")):
        folder = meta_file.parent.resolve()
        hidden = any(part.startswith(".") for part in folder.relative_to(nav.docs).parts)
        if folder not in nav.folders and not hidden:
            report.warn(display(meta_file, repo), "its folder is in no `pages` list, so this meta.json is unused")
    if not nav.pages:
        report.error(nav.where(nav.docs), "the navigation shows no pages")
    if find_page(nav.docs, "index") is None:
        report.warn(nav.where(nav.docs), "no index.mdx: Plan builds the repository page from cards only")
    return nav


# --- pages --------------------------------------------------------------------------------------------------


def strip_code(lines: list[str], where: str, start: int, report: Report) -> list[tuple[int, str]]:
    """The lines outside code fences, with their numbers; checks fences on the way."""
    out: list[tuple[int, str]] = []
    fence: str | None = None
    fence_line = 0
    for number, line in enumerate(lines, start):
        match = FENCE.match(line)
        if fence is None and match:
            fence, fence_line = match.group(1), number
            check_fence(match.group(2).strip(), f"{where}:{number}", report)
            continue
        if fence is not None:
            if line.strip().startswith(fence) and not line.strip().strip(fence[0]):
                fence = None
            continue
        out.append((number, line))
    if fence is not None:
        report.error(f"{where}:{fence_line}", "code fence is never closed")
    return out


def check_fence(info: str, at: str, report: Report) -> None:
    if not info:
        report.warn(at, "code fence without a language")
        return
    _, _, rest = info.partition(" ")
    if "twoslash" in rest.split():
        report.error(at, "Twoslash code blocks are not supported (Plan does not run TypeScript); remove `twoslash`")
        return
    unknown = []
    for match in FENCE_OPTION.finditer(re.sub(r"\{[^}]*\}", "", rest)):
        key, value, bare = match.groups()
        if (bare and bare != "lineNumbers") or (key and key not in FENCE_OPTIONS):
            unknown.append(match.group(0))
    if unknown:
        hint = f'; a file name goes in title="{unknown[0]}"' if "=" not in unknown[0] else ""
        report.warn(at, f"code fence option {' '.join(unknown)!r} is ignored by Plan{hint}")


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
            report.warn(where, f"link {target} points at a page that is in no meta.json")
        return
    candidate = (page.parent / path).resolve()
    if docs.resolve() in candidate.parents or candidate == docs.resolve():
        found = find_page(candidate.parent, candidate.name) if not candidate.is_file() else candidate
        if found is None and not candidate.exists():
            report.error(where, f"link {target} points at nothing")
        elif found is not None and found.suffix in PAGE_SUFFIXES and found not in nav_files:
            report.warn(where, f"link {target} points at a page that is in no meta.json")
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
        if not paragraph and text.startswith(("<", "#", "|", "-", "*", ">", "!", "1.", ":::", "$$")):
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


def scan_tag(text: str, start: int) -> int:
    """The index just past the `>` that ends the tag opened at `start`, or -1. Quotes and `{…}` may hold `>`."""
    depth = 0
    quote = ""
    i = start
    while i < len(text):
        char = text[i]
        if quote:
            if char == "\\":
                i += 1
            elif char == quote:
                quote = ""
        elif char in "\"'`" and (depth or text[i - 1] in "= \t\n{[(,:"):
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        elif char == ">" and depth <= 0:
            return i + 1
        elif char == "<" and depth <= 0 and i > start:
            return -1
        elif char == "\n" and depth <= 0 and text[i - 1] == "\n":
            return -1  # a blank line: not a tag
        i += 1
    return -1


def scan_braces(text: str, start: int) -> int:
    """The index just past the `}` matching the `{` at `start` (quotes may hold braces)."""
    depth = 0
    quote = ""
    i = start
    while i < len(text):
        char = text[i]
        if quote:
            if char == "\\":
                i += 1
            elif char == quote:
                quote = ""
        elif char in "\"'`":
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return len(text)


def parse_attributes(source: str) -> dict[str, str | None]:
    """Attribute name -> raw value: `"text"`, `{expression}` or None for a bare flag."""
    attributes: dict[str, str | None] = {}
    i = 0
    while i < len(source):
        match = re.compile(r"\s*([A-Za-z_][\w:-]*)").match(source, i)
        if not match:
            i += 1
            continue
        name, i = match.group(1), match.end()
        eq = re.compile(r"\s*=\s*").match(source, i)
        if not eq:
            attributes[name] = None
            continue
        i = eq.end()
        if i < len(source) and source[i] in "\"'":
            end = source.find(source[i], i + 1)
            end = len(source) - 1 if end < 0 else end
            attributes[name], i = source[i : end + 1], end + 1
        elif i < len(source) and source[i] == "{":
            end = scan_braces(source, i)
            attributes[name], i = source[i:end], end
        else:
            value = re.compile(r"[^\s]*").match(source, i)
            attributes[name], i = value.group(0), value.end()
    return attributes


def string_value(raw: str | None) -> str | None:
    if raw and raw[0] in "\"'" and raw[-1] == raw[0]:
        return raw[1:-1]
    return None


def check_tags(lines: list[tuple[int, str]], where: str, report: Report) -> tuple[str, list[tuple[str, str, str, str]]]:
    """Checks the component tags. Returns the text with tags, inline code and math blanked out, and the links and
    images the tags carry as (kind, where, target, alt)."""
    numbers = [number for number, _ in lines]
    text = "\n".join(INLINE_CODE.sub(lambda m: " " * len(m.group(0)), line) for _, line in lines)
    starts = [0]
    for line in text.split("\n")[:-1]:
        starts.append(starts[-1] + len(line) + 1)

    def line_of(offset: int) -> int:
        low, high = 0, len(starts) - 1
        while low < high:
            mid = (low + high + 1) // 2
            low, high = (mid, high) if starts[mid] <= offset else (low, mid - 1)
        return numbers[low] if numbers else 0

    blanked = list(text)
    refs: list[tuple[str, str, str, str]] = []
    stack: list[tuple[str, int, dict]] = []
    position = 0
    while True:
        match = TAG_START.search(text, position)
        if not match:
            break
        end = scan_tag(text, match.end())
        if end < 0:
            position = match.end()
            continue
        closing, name = match.group(1), match.group(2)
        inner = text[match.end() : end - 1]
        self_closing = inner.rstrip().endswith("/")
        attributes = parse_attributes(inner.rstrip().removesuffix("/"))
        at = f"{where}:{line_of(match.start())}"
        for offset in range(match.start(), end):
            if blanked[offset] != "\n":
                blanked[offset] = " "
        position = end
        if name in MINTLIFY:
            if not closing:
                report.error(
                    at, f"<{name}> is Mintlify; use {MINTLIFY[name]} (scripts/migrate_to_fumadocs.py converts it)"
                )
            continue
        if name in UNSUPPORTED:
            if not closing:
                report.error(at, f"<{name}> is not supported: {UNSUPPORTED[name]}")
            continue
        if name not in COMPONENTS:
            if not closing:
                report.error(at, f"<{name}> is not a component Plan renders (see authoring.md)")
            continue
        if not closing:
            check_attributes(name, attributes, stack, at, report)
            if string_value(attributes.get("href")):
                refs.append(("link", at, string_value(attributes["href"]), ""))
            if name == "ImageZoom" and string_value(attributes.get("src")):
                refs.append(("image", at, string_value(attributes["src"]), string_value(attributes.get("alt")) or ""))
        if self_closing:
            continue
        if closing:
            if not stack or stack[-1][0] != name:
                report.error(at, f"</{name}> closes nothing (open: {stack[-1][0] if stack else 'none'})")
            else:
                stack.pop()
        else:
            stack.append((name, line_of(match.start()), attributes))
    for name, number, _ in stack:
        report.error(f"{where}:{number}", f"<{name}> is never closed")
    out = "".join(blanked)
    out = MATH_BLOCK.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), out)
    return MATH_INLINE.sub(lambda m: " " * len(m.group(0)), out), refs


def check_attributes(name: str, attributes: dict, stack: list, at: str, report: Report) -> None:
    for required in COMPONENTS[name]:
        if required not in attributes:
            report.error(at, f"<{name}> needs a `{required}` attribute")
    for key, raw in attributes.items():
        if raw and raw.startswith("{") and (name, key) not in EXPRESSION_ATTRIBUTES:
            if not re.fullmatch(r"\{\s*(-?\d+(\.\d+)?|true|false)\s*\}", raw):
                report.warn(at, f"<{name} {key}={{…}}>: Plan reads only text, numbers and true/false here")
        if key == "icon" and string_value(raw) and icon_key(string_value(raw)) not in ICON_KEYS:
            report.warn(at, f'icon="{string_value(raw)}" is not one Plan draws (shown as a point); see authoring.md')
    if name == "Callout" and "type" in attributes and string_value(attributes["type"]) not in CALLOUT_TYPES:
        report.error(at, f"<Callout type={attributes['type']}>: type is one of {', '.join(sorted(CALLOUT_TYPES))}")
    if name == "Step" and "title" in attributes:
        report.error(at, "<Step> has no title in Fumadocs; put a `### Title` heading as the step's first line")
    if name == "Tabs" and "items" in attributes:
        items = literal(attributes["items"])
        if not (isinstance(items, list) and items and all(isinstance(i, str) for i in items)):
            report.error(at, '<Tabs items={…}> must be a list of strings: items={["macOS", "Linux"]}')
    if name == "Tab" and "value" in attributes:
        tabs = next((attrs for tag, _, attrs in reversed(stack) if tag == "Tabs"), None)
        items = literal(tabs.get("items")) if tabs else None
        value = string_value(attributes["value"])
        if tabs is None:
            report.error(at, "<Tab> outside <Tabs>")
        elif isinstance(items, list) and value not in items:
            report.error(at, f"<Tab value={attributes['value']}> is not one of the Tabs items {items}")
    if name == "TypeTable" and "type" in attributes:
        raw = attributes["type"] or ""
        if not (raw.startswith("{{") and raw.endswith("}}")):
            report.error(at, "<TypeTable type={{ field: { type: '…', description: '…' } }}> takes an object")


def literal(raw: str | None):
    if not raw or not raw.startswith("{"):
        return None
    try:
        return ast.literal_eval(raw[1:-1].strip())
    except (ValueError, SyntaxError):
        return None


def check_directives(lines: list[tuple[int, str]], where: str, report: Report) -> None:
    stack: list[tuple[str, int]] = []
    for number, line in lines:
        match = DIRECTIVE.match(line)
        if not match:
            continue
        colons, name = match.groups()
        if name:
            if name.lower() not in DIRECTIVES:
                report.warn(
                    f"{where}:{number}", f":::{name} is not an admonition Plan draws ({', '.join(sorted(DIRECTIVES))})"
                )
            stack.append((colons, number))
        elif line.strip() == colons:
            if stack:
                stack.pop()
            else:
                report.error(f"{where}:{number}", "`:::` closes no directive")
    for _, number in stack:
        report.error(f"{where}:{number}", "`:::` directive is never closed")


def check_changelog(lines: list[tuple[int, str]], where: str, report: Report) -> None:
    previous = None
    for number, line in lines:
        if not line.startswith("## "):
            continue
        match = DATE.match(line[3:].strip())
        if not match:
            report.warn(f"{where}:{number}", "changelog headings are dates: `## YYYY-MM-DD`, one per day")
            continue
        if previous and match.group(1) >= previous:
            report.warn(
                f"{where}:{number}", f"{match.group(1)} is not older than {previous}: newest first, one heading per day"
            )
        previous = match.group(1)


def check_shape(page: Path, docs: Path, lines: list[tuple[int, str]], where: str, report: Report) -> None:
    """Size and leftovers: long pages and lines, Mintlify's docs.json, "What's new" on the landing page."""
    words = sum(len(WORD.findall(INLINE_CODE.sub(" ", line))) for _, line in lines)
    if words > MAX_WORDS:
        report.warn(
            where,
            f"{words:,} words; split pages over ~{MAX_WORDS:,} words by the reader's question "
            "(a guide, a concept, a reference page each)",
        )
    for number, line in lines:
        if len(line) > MAX_LINE:
            stripped = line.strip()
            if stripped.startswith("|"):
                kind, fix = "table row", "keep cells short and put the long text under the table"
            elif re.match(r"^([-*+]|\d+\.)\s", stripped):
                kind, fix = "list item", "split it into sub-items or a paragraph per point"
            else:
                kind, fix = "line", "split it into paragraphs or a list"
            report.warn(f"{where}:{number}", f"a {len(line):,}-character {kind}; {fix}")
            break
    for number, line in lines:
        if "docs.json" in line:
            report.warn(f"{where}:{number}", "mentions docs.json; the navigation is in meta.json files now")
            break
    if page.resolve() == (docs / "index.mdx").resolve():
        for number, line in lines:
            if WHATS_NEW.match(line.strip()):
                report.warn(
                    f"{where}:{number}",
                    "a \"What's new\" section on the landing page goes stale; the changelog owns that, so remove it",
                )
                break


def check_page(page: Path, docs: Path, repo: Path, nav_files: set[Path], report: Report) -> dict[str, str]:
    """Check one page; returns its front matter."""
    where = display(page, repo)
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
    extra = sorted(set(meta) - FRONT_MATTER_KEYS)
    if extra:
        report.warn(
            where, f"front matter {', '.join(extra)} is not read by Plan (title, description, icon, sources, full)"
        )
    if meta.get("icon") and icon_key(meta["icon"]) not in ICON_KEYS:
        report.warn(where, f'icon "{meta["icon"]}" is not one Plan draws (shown as a point); see authoring.md')
    if "full" in meta and meta["full"] not in ("true", "false"):
        report.warn(where, "`full` is true or false")

    lines = strip_code(body.splitlines(), where, start, report)
    check_lede(lines, where, report)
    check_directives(lines, where, report)
    if is_changelog:
        check_changelog(lines, where, report)
    # an `archive` folder is dated history, kept as written: no style warning there
    archived = "archive" in page.resolve().relative_to(docs.resolve()).parts[:-1]
    if not archived and not is_changelog:
        check_shape(page, docs, lines, where, report)
    # a table cell of only "—" means "no value", not a dash in a sentence
    dashes = [number for number, line in lines if "—" in EMPTY_CELL.sub("|", INLINE_CODE.sub("", line))]
    if dashes and not archived:
        report.warn(
            f"{where}:{dashes[0]}",
            f"{len(dashes)} line(s) with an em dash; use a comma, a colon, parentheses or two sentences",
        )
    for number, line in lines:
        if ESM.match(line.strip()):
            report.error(f"{where}:{number}", "`import`/`export` lines are not rendered by Plan; remove them")
        if re.match(r"^#\s", line) and meta.get("title"):
            report.warn(f"{where}:{number}", "a `# heading` repeats the page title; start sections at `##`")
    plain, refs = check_tags(lines, where, report)
    for (number, _), line in zip(lines, plain.split("\n")):
        at = f"{where}:{number}"
        if EXPRESSION.search(line) and not re.search(r"\[#[^\]]*\]\s*$", line):
            report.warn(at, "`{…}` is shown as text in Plan; MDX expressions are not evaluated")
    for number, line in lines:
        at = f"{where}:{number}"
        unquoted = INLINE_CODE.sub("", line)
        for match in LINK.finditer(unquoted):
            is_image, _, target = match.groups()
            if is_image:
                check_image(target, match.group(2), page, docs, at, report)
            else:
                check_link(target, page, docs, repo, nav_files, at, report)
    for kind, at, target, alt in refs:
        if kind == "image":
            check_image(target, alt, page, docs, at, report)
        else:
            check_link(target, page, docs, repo, nav_files, at, report)
    return meta


def check_image(target: str, alt: str, page: Path, docs: Path, at: str, report: Report) -> None:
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
    if not alt.strip():
        report.warn(at, f"image {target} has no alt text")


# --- freshness ----------------------------------------------------------------------------------------------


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


def check_freshness(
    docs: Path, repo: Path, base: str, pages: dict[Path, dict[str, str]], report: Report, pr: int | None = None
) -> None:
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
    changelog = docs / "changelog.mdx"
    if code and changelog.exists():
        if f"{in_docs}changelog.mdx" not in touched:
            report.error(
                "freshness",
                "code changed but docs/changelog.mdx did not; add this pull request's bullet under today's "
                "`## YYYY-MM-DD` (run the update-docs skill), or label it `skip-docs` if readers are not affected",
            )
        elif pr and not re.search(rf"#{pr}\b", changelog.read_text(encoding="utf-8", errors="replace")):
            report.warn("freshness", f"the changelog does not mention #{pr} yet; end this pull request's bullet with (#{pr})")


def find_repo_root(docs: Path) -> Path:
    for candidate in [docs.resolve(), *docs.resolve().parents]:
        if (candidate / ".git").exists():
            return candidate
    return docs.resolve().parent


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Check a repository's docs folder before Plan syncs it.")
    parser.add_argument("docs", nargs="?", default="docs", help="the docs folder (default: docs)")
    parser.add_argument("--base", help="also check the docs follow the changes since this branch or commit")
    parser.add_argument("--pr", type=int, help="the pull request number its changelog bullet should end with")
    parser.add_argument("--skip-freshness", action="store_true", help="ignore --base (the `skip-docs` label)")
    args = parser.parse_args(argv[1:])
    docs = Path(args.docs)
    if not (docs / "meta.json").is_file():
        hint = " (docs.json is Mintlify: run scripts/migrate_to_fumadocs.py)" if (docs / "docs.json").is_file() else ""
        print(f"error: {docs / 'meta.json'} not found{hint}", file=sys.stderr)
        return 1
    report = Report()
    repo = find_repo_root(docs)
    if (docs / "docs.json").is_file():
        report.warn(display(docs / "docs.json", repo), "Plan reads meta.json only; delete docs.json")
    nav = load_navigation(docs, repo, report)
    nav_files = set(nav.pages)

    seen: dict[str, Path] = {}
    metas: dict[Path, dict[str, str]] = {}
    for page in sorted(nav_files):
        metas[page] = check_page(page, docs, repo, nav_files, report)
        description = metas[page].get("description", "").strip().casefold()
        if description in seen:
            report.warn(display(page, repo), f"same description as {seen[description].name}; each page needs its own")
        elif description:
            seen[description] = page
    for page in sorted(p.resolve() for p in docs.rglob("*") if p.suffix in PAGE_SUFFIXES):
        hidden = page in nav.hidden or any(parent in nav.hidden for parent in page.parents)
        if page not in nav_files and not hidden and not any(part.startswith(".") for part in page.relative_to(docs.resolve()).parts):
            report.warn(display(page, repo), "in no meta.json `pages`, so not shown in Plan (`!name` hides it on purpose)")
    if args.base and args.skip_freshness:
        print("freshness: skipped (skip-docs)")
    elif args.base:
        check_freshness(docs, repo, args.base, metas, report, args.pr)

    for line in report.warnings:
        print(f"warning: {line}")
    for line in report.errors:
        print(f"error: {line}")
    print(f"{len(nav_files)} pages, {len(nav.tabs)} tabs, {len(report.errors)} errors, {len(report.warnings)} warnings")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
