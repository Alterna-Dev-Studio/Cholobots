#!/usr/bin/env python3
# ABOUTME: Lists every Supabase table/view the bots and dashboards reference and checks the migrations define it.
# ABOUTME: Reports each object's kind, RLS state and policy count; exit 1 when a referenced object is missing.
"""
Usage: python3 scripts/check_schema_coverage.py [--repo-root .] [--migrations supabase/migrations]
                                                [--mobile-dir <dir>] [--json]

Bot references are `.table("name")` calls in bots/*.py and db/database.py.
Dashboard references are `.from("name")` calls in <mobile-dir>/*.html and
<mobile-dir>/assets/*.js. --mobile-dir defaults to mobile/ when it exists,
else ../Cholobots-Mobile; a directory that does not exist is exit 2.

Only the public schema (or unqualified names) counts. Exit codes: 0 every
referenced object is defined, 1 at least one is missing, 2 usage error.
A dashboard-referenced table with RLS off is printed as WARN, not a failure.
"""
import argparse
import json
import re
import sys
from pathlib import Path
from typing import TypedDict

_IDENT = r'(?:"([A-Za-z_][A-Za-z0-9_$]*)"|([A-Za-z_][A-Za-z0-9_$]*))'
_QUALIFIED = rf"(?:{_IDENT}\s*\.\s*)?{_IDENT}"

_BOT_REF = re.compile(r"""\.table\(\s*["']([a-z_][a-z0-9_]*)["']""")
_DASHBOARD_REF = re.compile(r"""\.from\(\s*["']([a-z_][a-z0-9_]*)["']""")

_CREATE_TABLE = re.compile(
    rf"^\s*CREATE\s+(?:UNLOGGED\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?{_QUALIFIED}",
    re.I | re.M,
)
_CREATE_VIEW = re.compile(
    rf"^\s*CREATE\s+(?:OR\s+REPLACE\s+)?(MATERIALIZED\s+)?VIEW\s+(?:IF\s+NOT\s+EXISTS\s+)?{_QUALIFIED}",
    re.I | re.M,
)
_ENABLE_RLS = re.compile(
    rf"^\s*ALTER\s+TABLE\s+(?:IF\s+EXISTS\s+)?(?:ONLY\s+)?{_QUALIFIED}\s+ENABLE\s+ROW\s+LEVEL\s+SECURITY",
    re.I | re.M,
)
_CREATE_POLICY = re.compile(
    rf'^\s*CREATE\s+POLICY\s+(?:"(?:[^"]|"")*"|[A-Za-z_][A-Za-z0-9_]*)\s+ON\s+{_QUALIFIED}',
    re.I | re.M,
)


def _public_name(match, first_group):
    """Return the object name of a schema-qualified match, or None outside public."""
    schema = match.group(first_group) or match.group(first_group + 1)
    name = match.group(first_group + 2) or match.group(first_group + 3)
    if schema is not None and schema.lower() != "public":
        return None
    return name


def _refs(pattern, paths):
    found = set()
    for path in paths:
        found.update(pattern.findall(Path(path).read_text(encoding="utf-8")))
    return found


def bot_tables(paths):
    """Table names passed to `.table("...")` in the given Python files."""
    return _refs(_BOT_REF, paths)


def dashboard_tables(paths):
    """Table or view names passed to `.from("...")` in the given dashboard files."""
    return _refs(_DASHBOARD_REF, paths)


class SchemaObject(TypedDict):
    kind: str
    rls: bool
    policies: int


# Strip comments and dollar-quoted bodies before scanning DDL; retain only the
# named retirement DO block. This avoids interpreting examples and function SQL.
_SQL_TOKEN = re.compile(
    r"--[^\n]*|/\*.*?\*/|'(?:''|[^'])*'|\$([A-Za-z_][A-Za-z0-9_]*|)\$",
    re.S,
)
_RETIRE_LIST = re.compile(
    r"\bFOREACH\s+table_name\s+IN\s+ARRAY\s+ARRAY\s*\[(.*?)\]\s+LOOP\b", re.I | re.S
)
_RETIRE_NAMES = re.compile(r"\s*'[a-z_][a-z0-9_]*'\s*(?:,\s*'[a-z_][a-z0-9_]*'\s*)*", re.I)


def _schema_events(sql):
    """Return top-level SQL and validated named retirement events with offsets."""
    chunks = list(sql)
    retirements = []
    pos = 0
    while match := _SQL_TOKEN.search(sql, pos):
        token = match.group()
        if token.startswith(("--", "/*")):
            chunks[match.start():match.end()] = " " * len(token)
            pos = match.end()
        elif token.startswith("'"):
            chunks[match.start():match.end()] = " " * len(token)
            pos = match.end()
        else:
            delimiter = token
            close = sql.find(delimiter, match.end())
            if close < 0:
                raise ValueError(f"unterminated dollar quote {delimiter}")
            end = close + len(delimiter)
            if delimiter.lower() == "$retire_tables$" and re.search(r"\bDO\s*$", "".join(chunks[:match.start()]), re.I):
                body = sql[match.end():close]
                body = _SQL_TOKEN.sub(
                    lambda m: " " * len(m.group()) if m.group().startswith(("--", "/*")) else m.group(),
                    body,
                )
                lists = list(_RETIRE_LIST.finditer(body))
                if (len(lists) != 1 or not _RETIRE_NAMES.fullmatch(lists[0].group(1))
                        or not re.search(r"\bEXECUTE\b[^;]*\bDROP\s+TABLE\b[^;]*\bRESTRICT\b", body, re.I | re.S)):
                    raise ValueError("malformed retire_tables block")
                names = re.findall(r"'([a-z_][a-z0-9_]*)'", lists[0].group(1), re.I)
                retirements.append((match.start(), names))
            chunks[match.start():end] = " " * (end - match.start())
            pos = end
    return "".join(chunks), retirements


def schema_objects(sql):
    """Map effective public tables/views to their kind, RLS state and policy count."""
    clean, retirements = _schema_events(sql)
    events = [(m.start(), "table", m) for m in _CREATE_TABLE.finditer(clean)]
    events += [(m.start(), "view", m) for m in _CREATE_VIEW.finditer(clean)]
    events += [(m.start(), "rls", m) for m in _ENABLE_RLS.finditer(clean)]
    events += [(m.start(), "policy", m) for m in _CREATE_POLICY.finditer(clean)]
    events += [(offset, "retire", names) for offset, names in retirements]
    objects: dict[str, SchemaObject] = {}
    for _, action, item in sorted(events, key=lambda event: event[0]):
        if action == "retire":
            for name in item:
                objects.pop(name, None)
            continue
        name = _public_name(item, 2 if action == "view" else 1)
        if not name:
            continue
        if action in ("table", "view"):
            kind = ("materialized_view" if item.group(1) else "view") if action == "view" else "table"
            objects.setdefault(name, {"kind": kind, "rls": False, "policies": 0})
        elif name in objects and action == "rls":
            objects[name]["rls"] = True
        elif name in objects and action == "policy":
            objects[name]["policies"] += 1
    return objects


def _default_mobile_dir(repo_root):
    local = repo_root / "mobile"
    return local if local.is_dir() else (repo_root / ".." / "Cholobots-Mobile").resolve()


def build_report(repo_root, migrations, mobile_dir):
    bot_paths = sorted((repo_root / "bots").glob("*.py"))
    legacy = repo_root / "db" / "database.py"
    if legacy.is_file():
        bot_paths.append(legacy)
    dash_paths = sorted(mobile_dir.glob("*.html")) + sorted((mobile_dir / "assets").glob("*.js"))

    sql = "\n".join(p.read_text(encoding="utf-8") for p in sorted(migrations.glob("*.sql")))
    objects = schema_objects(sql)
    bots = bot_tables(bot_paths)
    dashboards = dashboard_tables(dash_paths)

    expected = []
    for name in sorted(bots | dashboards):
        referenced_by = [label for label, refs in (("bots", bots), ("dashboards", dashboards)) if name in refs]
        info = objects.get(name)
        if info is None:
            status = "MISSING"
        elif info["kind"] == "table" and "dashboards" in referenced_by and not info["rls"]:
            status = "WARN"
        else:
            status = "OK"
        row = {"name": name, "status": status, "referenced_by": referenced_by}
        if info:
            row.update(info)
        expected.append(row)
    unreferenced = sorted(set(objects) - bots - dashboards)
    return {"expected": expected, "unreferenced": unreferenced, "objects": objects}


def _format_row(row):
    refs = ",".join(row["referenced_by"])
    if row["status"] == "MISSING":
        return f"MISSING {row['name']} [{refs}]"
    rls = ("on" if row["rls"] else "off") if row["kind"] == "table" else "n/a"
    return f"{row['status']} {row['kind']} {row['name']} rls={rls} policies={row['policies']} [{refs}]"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo-root", default=".", type=Path)
    parser.add_argument("--migrations", type=Path, help="default: <repo-root>/supabase/migrations")
    parser.add_argument("--mobile-dir", type=Path, help="default: <repo-root>/mobile, else ../Cholobots-Mobile")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    args = parser.parse_args(argv)

    repo_root = args.repo_root.resolve()
    migrations = args.migrations or repo_root / "supabase" / "migrations"
    mobile_dir = args.mobile_dir or _default_mobile_dir(repo_root)
    for label, path in (("migrations", migrations), ("dashboard", mobile_dir)):
        if not path.is_dir():
            print(f"check_schema_coverage: {label} directory not found: {path}", file=sys.stderr)
            return 2

    report = build_report(repo_root, migrations, mobile_dir)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        for row in report["expected"]:
            print(_format_row(row))
        if report["unreferenced"]:
            print("\nDefined but not referenced by the bots or dashboards:")
            for name in report["unreferenced"]:
                info = report["objects"][name]
                rls = ("on" if info["rls"] else "off") if info["kind"] == "table" else "n/a"
                print(f"  {info['kind']} {name} rls={rls} policies={info['policies']}")
    return 1 if any(row["status"] == "MISSING" for row in report["expected"]) else 0


if __name__ == "__main__":
    sys.exit(main())
