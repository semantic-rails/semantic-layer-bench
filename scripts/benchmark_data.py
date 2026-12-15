"""Shared checks and output layout for the two public dataset builders."""
import hashlib
import json
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb


def check_file(path, digest):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"Input checksum mismatch for {path.name}. Use the pinned snapshot.")


def inputs(name, upstream):
    manifest = json.loads(Path(__file__).with_name(f"{name}_inputs.json").read_text())
    for filename, digest in manifest["inputs"].items():
        check_file(upstream / filename, digest)
    return manifest


@contextmanager
def destination(out):
    """Publish a complete build only. Leave pre-existing output alone."""
    out = out.absolute()
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.is_symlink() or (out.exists() and (not out.is_dir() or any(out.iterdir()))):
        raise FileExistsError(f"Choose a new or empty output directory: {out}")
    with TemporaryDirectory(dir=out.parent) as scratch:
        root = Path(scratch) / "build"
        (root / "agent").mkdir(parents=True)
        (root / "evaluator").mkdir()
        yield root
        root.rename(out)


def write_jsonl(path, rows):
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            print(json.dumps(row, default=str, allow_nan=False), file=stream)


def finish(root, database, manifest, cases, expected_tasks, *, evidence, schema_title, expected_columns=None):
    """Run references after closing the writer. Only the evaluator receives SQL and rows."""
    counts = {t: spec["rows"] for t, spec in manifest["tables"].items()}
    if len(cases) != expected_tasks or len({tid for tid, _, _ in cases}) != expected_tasks:
        raise ValueError("Unexpected task count or duplicate task IDs")
    config = {"enable_external_access": "false", "threads": 1}
    with duckdb.connect(str(database), read_only=True, config=config) as db:
        actual = {t for t, in db.execute("SHOW TABLES").fetchall()}
        if actual != set(counts):
            raise ValueError(f"Unexpected table set: {actual ^ set(counts)}")
        for name, count in counts.items():
            if db.execute(f'SELECT count(*) FROM "{name}"').fetchall() != [(count,)]:
                raise ValueError(f"Unexpected row count in {name}")
        columns = db.execute("SELECT count(*) FROM information_schema.columns").fetchall()[0][0]
        if expected_columns is not None and columns != expected_columns:
            raise ValueError(f"Unexpected column count: {columns}")
        schemas = {}
        ddl = [f"-- {schema_title}"]
        for name in counts:
            fields = db.execute(f'DESCRIBE "{name}"').fetchall()
            schemas[name] = [(field, kind) for field, kind, *_ in fields]
            definitions = ",\n".join(f'  "{field}" {kind}' for field, kind in schemas[name])
            ddl.append(f'CREATE TABLE "{name}" (\n{definitions}\n);')
        agent = root / "agent"
        (agent / "schema.sql").write_text("\n\n".join(ddl) + "\n", encoding="utf-8")
        (agent / "docs.md").write_text(evidence(db, schemas, counts), encoding="utf-8")
        questions, answers = [], []
        for tid, question, sql in cases:
            statements = db.extract_statements(sql)
            if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
                raise ValueError(f"Expected a single reference query for {tid}")
            result = db.execute(sql)
            names = [column[0] for column in result.description]
            rows = result.fetchall()
            if not 1 <= len(rows) <= 50_000:
                raise ValueError(f"Unexpected reference size for {tid}: {len(rows)}")
            questions.append({"task_id": tid, "question": question})
            answers.append({"task_id": tid, "duckdb_sql": sql, "columns": names,
                            "row_count": len(rows), "rows": rows})
    write_jsonl(root / "tasks.jsonl", questions)
    write_jsonl(root / "evaluator/gold.jsonl", answers)
    summary = {"database": database.name, "upstream_revision": manifest["revision"],
               "duckdb": duckdb.__version__, "tables": len(counts), "columns": columns,
               "total_rows": sum(counts.values()), "row_counts": counts, "tasks": len(cases)}
    (root / "manifest.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"{database.name}: {len(counts)} tables, {columns} columns, "
          f"{sum(counts.values()):,} rows, {len(cases)} reference queries executed")
