"""Rebuild ACME from the pinned dbt Labs checkout. See README for usage."""
import argparse
import csv
from pathlib import Path

import duckdb
import sqlglot

from benchmark_data import check_file, destination, finish, inputs


# Keep reference labels stable across dialects. The evaluator checks column names.
LABELS = [
    ("claim_count",), ("policy_count",), ("Policy_Number", "claim_count"),
    ("policy_holder_id", "policy_count"), ("agent_id", "policy_count"),
    ("average_policy_size",), ("Policy_Number", "avg_days_to_settle"),
    ("Policy_Number", "total_premium"), ("policy_holder_id", "total_premium"),
    ("Policy_Number", "total_premium"), ("Company_Claim_Number", "total_loss_amount"),
]


def profile(db, schemas, counts):
    # The examples come only from the checked business tables.
    sections = ["""# ACME Insurance Dataset Profile

Property & Casualty insurance dataset from `dbt-labs/semantic-layer-llm-benchmarking` (ACME Insurance).

Key party role codes in `Agreement_Party_Role` / `Party_Role`: `PH` = Policy Holder, `AG` = Agent.

Loss amounts are rows in `Claim_Amount` whose `Claim_Amount_Identifier` appears in `Loss_Payment` or `Loss_Reserve`.

Premiums are rows in `Policy_Amount` whose `Policy_Amount_Identifier` appears in `Premium`.

Claim settlement time is `DATEDIFF('day', Claim_Open_Date, Claim_Close_Date)`.


## Tables"""]
    for table, fields in schemas.items():
        columns = ", ".join(f"`{name}` ({kind})" for name, kind in fields)
        rows = db.execute(f'SELECT * FROM "{table}" ORDER BY rowid LIMIT 1').fetchall()
        sample = rows[0] if rows else None
        sections.append(f"### `{table}` ({counts[table]} rows)\n\nColumns: {columns}\n\n"
                        f"Sample row: `{sample}`\n")
    return "\n\n".join(sections) + "\n"


def references(upstream):
    # The results CSV is evaluator input only. Never load it as a business table.
    unique = {}
    with (upstream / "hex_notebook/results_pt1.csv").open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            question = row["challenge_text"].strip()
            text = row["gold_query_text"].strip()
            if unique.setdefault(question, text) != text:
                raise ValueError("Reference SQL differs between repeated questions")
    pairs = list(unique.items())
    if len(pairs) != 11:
        raise ValueError("Expected 11 unique ACME questions")
    # Positions in the pinned file, in benchmark order (zero based).
    order = [0, 10, 8, 7, 4, 3, 2, 9, 5, 6, 1]
    for i, position in enumerate(order, start=1):
        question, text = pairs[position]
        query = sqlglot.parse_one(text, read="bigquery")
        if i == 7:
            # Elapsed days run from opening to closing the claim.
            query.selects[1].set("this", sqlglot.parse_one(
                "date_diff('day', claim_open_date, claim_close_date)", read="duckdb"))
        if i == 10:
            # Return the requested policy and premium, without the helper party ID.
            query.set("expressions", query.selects[1:])
        query.set("expressions", [
            sqlglot.exp.alias_(expr.unalias(), name, quoted=True)
            for expr, name in zip(query.selects, LABELS[i - 1], strict=True)
        ])
        yield f"acme_{i:02d}", question, query.sql(dialect="duckdb")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    manifest = inputs("acme", args.upstream)
    data = args.upstream / "ACME_Insurance/data"
    if {p.name for p in data.glob("*.csv")} != {f"{t}.csv" for t in manifest["tables"]}:
        raise ValueError("Expected exactly the 29 ACME business CSVs in ACME_Insurance/data")
    with destination(args.out) as root:
        database = root / "agent/acme_insurance.duckdb"
        with duckdb.connect(str(database)) as db:
            for table, spec in manifest["tables"].items():
                path = data / f"{table}.csv"
                check_file(path, spec["sha256"])
                db.execute(f'CREATE TABLE "{table}" AS SELECT * FROM read_csv_auto(?, header=true)',
                           [str(path)])
        finish(root, database, manifest, list(references(args.upstream)), 11,
               evidence=profile, schema_title="ACME Insurance (dbt-labs/semantic-layer-llm-benchmarking, "
               "29 tables in DuckDB main schema)")


if __name__ == "__main__":
    main()
