#!/usr/bin/env python
"""
Format SQL blocks embedded in Python triple-quoted strings.

Targets strings that start with:
    \"\"\"--sql
or:
    '''
    --sql

The formatter:
- keeps --sql marker on its own line (SQL safety)
- formats SQL via sqlparse
- re-indents SQL to match Python block indentation
"""

from __future__ import annotations

import argparse
import sys
import textwrap
from pathlib import Path

import sqlparse


def _indent_of(line: str) -> str:
    return line[: len(line) - len(line.lstrip(" "))]


def _format_sql_body(sql_lines: list[str], base_indent: str) -> list[str]:
    raw_sql = "\n".join(sql_lines).strip("\n")
    if not raw_sql.strip():
        return []

    formatted_sql = sqlparse.format(
        raw_sql,
        reindent=True,
        keyword_case="upper",
        strip_comments=False,
    )
    dedented = textwrap.dedent(formatted_sql).strip("\n")
    inner_indent = base_indent + "    "
    return [inner_indent + line if line.strip() else "" for line in dedented.splitlines()]


def format_file(path: Path) -> tuple[bool, int]:
    src = path.read_text(encoding="utf-8")
    lines = src.splitlines()
    out: list[str] = []
    i = 0
    changed = False
    blocks = 0

    while i < len(lines):
        line = lines[i]
        if '"""--sql' in line or "'''--sql" in line:
            quote = '"""' if '"""--sql' in line else "'''"
            base_indent = _indent_of(line)
            out.append(line)
            i += 1

            sql_body: list[str] = []
            while i < len(lines):
                current = lines[i]
                if quote in current:
                    formatted_lines = _format_sql_body(sql_body, base_indent)
                    out.extend(formatted_lines)

                    if _indent_of(current) != base_indent:
                        current = base_indent + current.lstrip(" ")
                        changed = True
                    out.append(current)
                    blocks += 1
                    i += 1
                    break

                sql_body.append(current)
                i += 1
            continue

        out.append(line)
        i += 1

    new_src = "\n".join(out) + ("\n" if src.endswith("\n") else "")
    if new_src != src:
        path.write_text(new_src, encoding="utf-8")
        changed = True
    return changed, blocks


def collect_python_files(targets: list[Path]) -> list[Path]:
    files: list[Path] = []
    for target in targets:
        if target.is_file() and target.suffix == ".py":
            files.append(target)
        elif target.is_dir():
            files.extend(sorted(target.rglob("*.py")))
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description="Format --sql blocks in Python files.")
    parser.add_argument("paths", nargs="+", help="Python files and/or directories to process.")
    args = parser.parse_args()

    targets = [Path(p).resolve() for p in args.paths]
    files = collect_python_files(targets)
    if not files:
        print("No Python files found.")
        return 0

    changed_count = 0
    block_count = 0
    for file_path in files:
        changed, blocks = format_file(file_path)
        block_count += blocks
        if changed:
            changed_count += 1
            print(f"formatted {file_path}")

    print(f"files_changed={changed_count}, blocks_processed={block_count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
