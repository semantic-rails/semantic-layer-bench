"""Check the published aggregate files and print pooled event rates. Standard library only."""
import argparse
import json
import math
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[1] / "results"
SHARED = ("bird", "beaver", "livesqlbench")


def require(condition, label):
    if not condition:
        raise ValueError(label)


def read(stem):
    return json.loads((RESULTS / (stem + ".json")).read_text())


def load():
    a = read("wave1a_bird_beaver")
    b = read("wave1b_livesqlbench")
    contoso = read("competitor_cube_contoso")
    acme = read("competitor_dbt_acme")
    require(sum(j["adjudication_rulings_applied"] for j in (a, b, contoso)) == 1171,
            "Adjudication total differs")
    review = a["adjudication_breakdown"]
    require(sum(review[k] for k in ("initial_cases", "cube_rerun", "warehouse_cases"))
            == a["adjudication_rulings_applied"], "BIRD and BEAVER rulings differ")
    require(sum(review["initial_case_outcomes"].values()) == review["initial_cases"],
            "Initial case outcomes differ")
    for group in [a, acme, contoso, *b["arms"]]:
        require(group["service_tier_configured"] and group["service_tier_observed"] is None,
                "Expected a configured tier and no served tier")
    require(contoso["n_tasks_upstream"] - len(contoso["excluded_tasks"]) == contoso["n_tasks"],
            "Contoso exclusions do not reconcile")
    suites = {**a["benchmarks"], "livesqlbench": b, "acme": acme, "contoso": contoso}
    require(sum(s["n_tasks"] for s in suites.values()) == 388, "Question count differs")
    result = {}
    for name, suite in suites.items():
        rows = result[name] = {}
        for row in suite["arms"]:
            arm = row["arm"]
            label = f"{name}/{arm}"
            require(arm not in rows, f"{label}: duplicate arm")
            rows[arm] = row
            n, right = row["counted"], row["effective_right"]
            require(0 <= row["exact_match"] <= right <= n <= suite["n_tasks"], label)
            require(math.isclose(right / n, row["effective_rate"], abs_tol=0.000051), label)
            if name == "acme":
                require(sum(row["non_exact_breakdown"].values()) == right - row["exact_match"], label)
            else:
                require(row["exact_match"] + row["equivalent_format_diff"] == right, label)
                require(right + row["refused_or_declined"] + row["warned_wrong"]
                        + row["confidently_wrong"] == n, f"{label}: outcome count differs")
            events = row["query_tool_errors"]
            errors, total = events["total_errors"], events["total_calls"]
            require(0 <= errors <= total and total > 0, label)
            require(math.isclose(errors / total, events["error_rate"], abs_tol=0.000051),
                    f"{label}: event rate differs")
    all_arms = set(result["bird"])
    require(len(all_arms) == 7 and all(set(result[n]) == all_arms for n in SHARED),
            "Expected the same seven arms on shared suites")
    for name, comparator in (("acme", "metricflow"), ("contoso", "cube")):
        require(set(result[name]) == {"sr042", comparator, "rawsql"}, f"{name}: arm set differs")
    footprint = read("footprint")
    for arm, row in footprint["wave1_30db_totals"].items():
        total = sum(footprint["benchmarks"][s][arm]["total_source_loc"] for s in SHARED)
        require(total == row["total_source_loc"], f"{arm}: LOC differs")
    return result


def pooled(suites, names, arm):
    records = [suites[name][arm]["query_tool_errors"] for name in names]
    errors = sum(r["total_errors"] for r in records)
    total = sum(r["total_calls"] for r in records)
    return errors, total, 100 * (1 - errors / total)


def count_events(files):
    """Read one JSONL file per query session, without printing event payloads."""
    errors = calls = discoveries = 0
    for path in files:
        with path.open() as stream:
            for line in stream:
                event = json.loads(line)
                if event.get("event") == "tools_list":
                    discoveries += 1
                elif "event" not in event and isinstance(event.get("is_error"), bool):
                    calls += 1
                else:
                    raise ValueError("Expected a discovery event or a call with boolean is_error")
                errors += event.get("is_error") is True
    return errors, calls, discoveries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events", nargs="+", type=Path, help="Query-session JSONL files for one arm")
    args = parser.parse_args()
    suites = load()
    for label, names in (("Shared suites", SHARED), ("All five suites", tuple(suites))):
        print(label)
        for arm in sorted(set.intersection(*(set(suites[n]) for n in names))):
            errors, total, rate = pooled(suites, names, arm)
            print(f"  {arm:12} {errors:4}/{total:4} flagged, {rate:.2f}% without explicit error")
    if args.events:
        errors, calls, discovery = count_events(args.events)
        print(f"Input files: {errors} flagged, {calls} calls, {discovery} discovery events")


if __name__ == "__main__":
    main()
