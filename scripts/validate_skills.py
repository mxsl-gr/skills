#!/usr/bin/env python3
"""Validate skills in this repo.

Checks every skills/<name>/SKILL.md:
- YAML-ish frontmatter has `name` (lowercase-hyphenated, matching dir) and `description`
- relative markdown links resolve inside the skill directory (ignores code fences/URLs)
- no unresolved placeholders are treated as files
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LINK_RE = re.compile(r"\]\(([^)\s]+)\)")
SKIP_PREFIXES = ("http://", "https://", "mailto:", "#", "file://", "conversation://", "~/")


def parse_frontmatter(text: str, path: Path) -> dict[str, str]:
    if not text.startswith("---\n"):
        raise ValueError(f"{path}: missing YAML frontmatter starting with ---")
    end = text.find("\n---", 4)
    if end == -1:
        raise ValueError(f"{path}: unterminated YAML frontmatter")
    raw = text[4:end]
    data: dict[str, str] = {}
    key = None
    for line in raw.splitlines():
        if not line.strip():
            continue
        if re.match(r"^\s", line):
            if key is None:
                raise ValueError(f"{path}: continuation line before any key")
            data[key] = (data[key] + " " + line.strip()).strip()
            continue
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not m:
            raise ValueError(f"{path}: unsupported frontmatter line: {line!r}")
        key, val = m.group(1), m.group(2).strip()
        if val in (">", ">-", "|", "|-"):
            val = ""
        data[key] = val
    return data


def strip_fences(text: str) -> str:
    out = []
    fence = None
    for line in text.splitlines():
        m = re.match(r"^\s*(```+|~~~+)", line)
        if m:
            if fence is None:
                fence = m.group(1)[:3]
            elif m.group(1).startswith(fence):
                fence = None
            continue
        if fence is None:
            out.append(line)
    return "\n".join(out)


def validate_skill(skill_dir: Path) -> list[str]:
    errors: list[str] = []
    name = skill_dir.name
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return [f"{skill_dir}: missing SKILL.md"]
    text = skill_md.read_text(encoding="utf-8")
    try:
        fm = parse_frontmatter(text, skill_md)
    except ValueError as e:
        return [str(e)]
    fm_name = fm.get("name", "").strip()
    if fm_name != name:
        errors.append(f"{skill_md}: frontmatter name {fm_name!r} != directory {name!r}")
    if not NAME_RE.match(fm_name):
        errors.append(f"{skill_md}: name {fm_name!r} must be lowercase-hyphenated")
    if not fm.get("description", "").strip():
        errors.append(f"{skill_md}: missing description")

    body = strip_fences(text)
    for rel in LINK_RE.findall(body):
        if rel.startswith(SKIP_PREFIXES) or rel.startswith("<") or "..." in rel or "…" in rel:
            continue
        target = (skill_dir / rel.split("#", 1)[0]).resolve()
        try:
            target.relative_to(skill_dir.resolve())
        except ValueError:
            errors.append(f"{skill_md}: link escapes skill dir: {rel}")
            continue
        if not target.exists():
            errors.append(f"{skill_md}: broken relative link: {rel}")
    return errors


def main() -> int:
    all_errors: list[str] = []
    skill_dirs = sorted(p for p in SKILLS.iterdir() if p.is_dir())
    if not skill_dirs:
        print(f"no skills found under {SKILLS}", file=sys.stderr)
        return 1
    for skill_dir in skill_dirs:
        errs = validate_skill(skill_dir)
        status = "ok" if not errs else "FAIL"
        print(f"[{status}] {skill_dir.name}")
        all_errors.extend(errs)
    for err in all_errors:
        print(f"  - {err}", file=sys.stderr)
    return 1 if all_errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
