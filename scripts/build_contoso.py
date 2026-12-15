"""Rebuild the Contoso comparison from Cube fixtures and Microsoft table archives."""
import argparse
import json
import re
import shutil
import urllib.request
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import sqlglot
from sqlglot import exp

from benchmark_data import check_file, destination, finish, inputs

BASE = "https://huggingface.co/datasets/jocapc/ContosoRetailsDW/resolve/main"
# Cube REPORT.md excludes 33. The DuckDB comparison also excludes one oversized
# result (21) and two empty results (29, 39). IDs always refer to the original list.
EXCLUDED = {21, 29, 33, 39}
TYPES = {"Int32": "BIGINT", "Int64": "BIGINT", "Float64": "DOUBLE",
         "String": "VARCHAR", "Date": "DATE"}
DERIVED = {
    ("DimCustomer", "RowNum"): "row_number() OVER (ORDER BY CustomerKey::BIGINT)",
    ("DimDate", "MonthNumber"): "month(DateKey::DATE)",
    ("DimDate", "CalendarDayOfWeekNumber"): "CalendarDayOfWeek",
    ("DimEmployee", "SalaryStatus"): "if(SalariedFlag='1', 'Salaried', 'Hourly')",
    ("DimEmployee", "IsSalesPerson"): "if(SalesPersonFlag='1', 'Yes', 'No')",
    ("DimEmployee", "IsMarried"): "if(MaritalStatus='M', 'Yes', 'No')",
    ("DimSalesTerritory", "EmployeeKey"): "SalesTerritoryManager",
    ("DimStore", "EmployeeKey"): "StoreManager",
}


def profile(upstream, schemas, counts):
    # Cube's ClickHouse catalog prefix is absent from the DuckDB main schema.
    guide = (upstream / "fixtures/semantic_layer.md").read_text(encoding="utf-8")
    guide = guide.replace("retail.", "").strip()
    header = ("# Contoso Retail Semantic Context & Table Profile\n"
              "Below is the exact business-definitions handbook from "
              "`cubedevinc/semantic-layer-benchmark` (`fixtures/semantic_layer.md`), "
              "followed by table row counts.")
    stats = [f"- `{t}`: {n:,} rows ({len(schemas[t])} columns)" for t, n in counts.items()]
    return (f"{header}\n\n{guide}\n\n\n## Table Row Counts (DuckDB `main` schema)\n"
            + "\n".join(stats) + "\n")


def projection(ddl):
    tables = {}
    for table, body in re.findall(r"CREATE TABLE retail\.(\w+)\s*\((.*?)\)\s*ENGINE", ddl, re.S):
        expressions = []
        for name, kind in re.findall(r"\x60(\w+)\x60 (?:Nullable\()?(\w+)", body):
            source = DERIVED.get((table, name), f'"{name}"')
            dtype = "BIGINT" if (table, name) in DERIVED and name == "EmployeeKey" else TYPES[kind]
            if dtype == "VARCHAR" and (table, name) not in DERIVED:
                source = f"nullif(trim({source}), '')"
            expressions.append(f'CAST({source} AS {dtype}) AS "{name}"')
        tables[table] = ", ".join(expressions)
    return tables


def archive(cache, name, digest, offline):
    path = cache / f"{name}.zip"
    if path.exists():
        check_file(path, digest)
    elif offline:
        raise FileNotFoundError(path)
    else:
        with TemporaryDirectory(dir=cache) as folder:
            temp = Path(folder) / path.name
            with urllib.request.urlopen(f"{BASE}/{name}.zip", timeout=120) as response:
                with temp.open("wb") as stream:
                    shutil.copyfileobj(response, stream)
            check_file(temp, digest)
            temp.rename(path)
    return path


def load_table(db, table, source, columns, select, scratch):
    # ZIP member names use Windows separators. Assign local names instead.
    with TemporaryDirectory(dir=scratch) as folder, zipfile.ZipFile(source) as zf:
        paths = []
        for i, info in enumerate(zf.infolist()):
            if info.file_size and info.filename.endswith(".txt"):
                path = Path(folder) / f"part_{i:02}.txt"
                with zf.open(info) as member, path.open("wb") as target:
                    shutil.copyfileobj(member, target)
                paths.append(str(path))
        db.execute(f"""CREATE TABLE "{table}" AS SELECT {select}
            FROM read_csv(?, columns=?, delim='|', header=false, auto_detect=false,
                          quote='', escape='', nullstr='', ignore_errors=false)""",
                   [paths, {name: "VARCHAR" for name in columns.split(", ")}])


def rewrite(node):
    if isinstance(node, exp.Table) and node.db.lower() == "retail":
        node.set("db", None)
    if isinstance(node, exp.ApproxQuantile):
        return exp.Quantile(this=node.this, quantile=node.args["quantile"])
    if isinstance(node, exp.Count) and node.this is None:
        return exp.Count(this=exp.Star())
    if not isinstance(node, (exp.Anonymous, exp.CombinedAggFunc)):
        return node
    fn, args = node.name.lower(), node.expressions
    units = {"toyear": "YEAR", "tomonth": "MONTH", "toquarter": "QUARTER", "todayofweek": "ISODOW"}
    if fn in units:
        return exp.Extract(this=exp.Var(this=units[fn]), expression=args[0])
    if fn in {"todate", "toint32"}:
        return exp.cast(args[0], "DATE" if fn == "todate" else "INT")
    if fn == "laginframe":
        return exp.Lag(this=args[0])
    if fn in {"countdistinct", "uniqexact", "countdistinctif"}:
        agg = exp.Count(this=exp.Distinct(expressions=[args[0]]))
        if fn != "countdistinctif":
            return agg
    elif fn == "countif":
        agg = exp.Count(this=exp.Star())
    elif fn in {"sumif", "anyif", "avgif"}:
        agg = {"sumif": exp.Sum, "anyif": exp.AnyValue, "avgif": exp.Avg}[fn](this=args[0])
    else:
        return node
    return exp.Filter(this=agg, expression=exp.Where(this=args[-1]))


def references(upstream):
    questions = json.loads((upstream / "text_to_sql_benchmark.json").read_text())["questions"]
    if sorted(q["id"] for q in questions) != list(range(1, 101)):
        raise ValueError("Expected unique upstream question IDs 1 through 100")
    for item in questions:
        i = item["id"]
        if i not in EXCLUDED:
            tree = sqlglot.parse_one(item["expected_sql"], read="clickhouse")
            # A second pass reaches nested functions within replaced aggregates.
            sql = tree.transform(rewrite).transform(rewrite).sql(dialect="duckdb")
            yield f"contoso_{i:03d}", item["question"], sql


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--offline", action="store_true", help="Require all 25 ZIPs in the cache")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    manifest = inputs("contoso", args.upstream)
    tables = projection((args.upstream / "fixtures/retail_schema.sql").read_text())
    if tables.keys() != manifest["tables"].keys():
        raise ValueError("Cube schema and pinned archives differ")
    cases = list(references(args.upstream))
    args.raw_dir.mkdir(parents=True, exist_ok=True)
    with destination(args.out) as root:
        database = root / "agent/contoso_retail.duckdb"
        with duckdb.connect(str(database), config={"threads": 4}) as db:
            for name, spec in manifest["tables"].items():
                source = archive(args.raw_dir, name, spec["sha256"], args.offline)
                load_table(db, name, source, spec["raw_columns"], tables[name], root)
        finish(root, database, manifest, cases, 96, expected_columns=244,
               evidence=lambda db, schemas, counts: profile(args.upstream, schemas, counts),
               schema_title="ContosoRetailDW (25 tables in DuckDB main schema, "
               "matching cubedevinc/semantic-layer-benchmark)")


if __name__ == "__main__":
    main()
