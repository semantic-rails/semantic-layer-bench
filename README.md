# Semantic layer benchmarks

Five suites cover 388 questions across 32 databases. BIRD Mini-Dev, BEAVER and LiveSQLBench compare six semantic layers with a RawSQL control. ACME compares Semantic Rails with dbt MetricFlow and Contoso compares Semantic Rails with Cube. Both include the same control.

All arms used `gpt-6.3-astra` with high reasoning effort. An architect agent built a package for each semantic layer. A fresh query agent answered each question through the assigned interface. RawSQL queried the data directly. Each comparison used the same evidence and underlying data across arms.

- [Check the aggregates and rebuild two datasets](#reproduce-the-data)
- [Scoring and adjudication](RUBRIC.md) covers the five outcomes and 1,171 final rulings.
- [Reliability](RELIABILITY.md) defines the error counts and distinguishes discovery events from invocations.
- [Model footprint](results/footprint.json) reports source lines and package size separately.

Versions were Semantic Rails 0.4.2, Cube 1.6.28, Malloy 4.0 and dbt MetricFlow 0.212.7. The warehouse interfaces were Snowflake Semantic Views and Databricks Unity Catalog Metric Views.

## Shared suites

Effective accuracy includes exact and equivalent answers. Error fractions count explicit error flags over recorded query-phase events, including tool discovery. Wall time is in seconds. Token figures measure usage. Medians and 90th percentiles are per query unless otherwise indicated.

| Metric | Semantic Rails `0.4.2` | Databricks | Snowflake | Cube `1.6.28` | Malloy `4.0` | dbt MetricFlow |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| LiveSQLBench Held-Out (100, 18 DBs) Effective | 66.0% | 65.0% | 64.0% | 64.0% | 63.0% | 60.0% |
| BIRD Mini-Dev (100, 11 DBs) Exact / Effective | 82.0% / 95.0% | 78.0% / 94.0% | 77.0% / 94.0% | 62.0% / 94.0% | 79.0% / 94.0% | 62.0% / 95.0% |
| BEAVER DW (81, 97 tables) Effective | 23.5% | 21.0% | 23.5% | 23.5% | 16.2% | 22.2% |
| Flagged events / events (281 questions) | 2 / 4,910 (0.04%) | 1,203 / 4,845 (24.8%) | 980 / 4,367 (22.4%) | 1,111 / 5,175 (21.5%) | 57 / 4,732 (1.2%) | 138 / 4,807 (2.9%) |
| BEAVER Query Latency / Tokens (med) | 87.9s / 612k | 126.1s / 1,103k | 103.9s / 758k | 123.6s / 1,436k | 92.2s / 874k | 164.7s / 691k |
| Total source LOC (30 databases) | 14,664 (`1.0x`) | 30,624 (`2.09x`) | 15,214 (`1.04x`) | 16,859 (`1.15x`) | 26,503 (`1.81x`) | 21,769 (`1.48x`) |

---

## 1. Held-Out LiveSQLBench (`n=100`, 18 unseen databases)

The held-out sample covers 100 questions on 18 databases. [Aggregate results and Wilson 95% intervals](results/wave1b_livesqlbench.json) include 387 rulings. The held-out questions, SQL and reference answers are withheld.

| Arm | Exact | Effective | Refused | Warned Wrong | Confidently wrong | Med Wall | Med Tokens | Flagged events |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Semantic Rails `0.4.2` | 29% | 66% | 4 | 10 | 20% | 43.2s | 234.5k | 0 / 1,651 (0.0%) |
| Databricks (Standard configuration) | 32% | 65% | 4 | 13 | 18% | 46.1s | 168.6k | 62 / 1,087 (5.7%) |
| Snowflake (Standard configuration) | 32% | 64% | 4 | 14 | 18% | 46.5s | 136.0k | 65 / 1,037 (6.3%) |
| Cube `1.6.28` | 26% | 64% | 3 | 14 | 19% | 45.4s | 365.8k | 338 / 1,579 (21.4%) |
| Malloy `4.0` | 28% | 63% | 3 | 14 | 20% | 59.4s | 542.1k | 17 / 1,727 (1.0%) |
| dbt MetricFlow | 15% | 60% | 3 | 16 | 21% | 70.6s | 250.3k | 36 / 1,575 (2.3%) |
| RawSQL (ungoverned ref) | 32% | 68% | 3 | 12 | 17% | 36.0s | 137.2k | 1 / 1,079 (0.1%) |

Snowflake and Databricks used their native SQL interfaces, `SEMANTIC_VIEW(...)` and `MEASURE(...)`. Their Standard configuration omitted a tier override. The other arms requested Priority. The runtime did not report the served tiers. Compare latency within each configuration.

---

## 2. BIRD Mini-Dev (`n=100`, 11 DBs) & BEAVER DW (`n=81`, 97-table warehouse)

BIRD Mini-Dev and BEAVER are non-held-out comparisons. All seven arms requested Priority. The served tier was unavailable. [Aggregate results and Wilson 95% intervals](results/wave1a_bird_beaver.json) include 594 rulings across these two suites.

### BIRD Mini-Dev (`n=100`)

One Cube build initially failed, leaving nine questions unanswered. The reported results include a successful rerun of that database and its nine questions. Three answers from the rerun required adjudication. The [warning review](RUBRIC.md#bird-and-beaver) explains how the final labels were selected.

| Arm | Exact | Effective | Refused | Confidently wrong | Med Wall | Med Tokens | Flagged events |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Semantic Rails `0.4.2` | 82% | 95% | 1 | 1% | 17.3s | 53.6k | 0 / 764 (0.0%) |
| dbt MetricFlow | 62% | 95% | 1 | 1% | 30.6s | 77.8k | 19 / 872 (2.2%) |
| Malloy `4.0` | 79% | 94% | 1 | 1% | 31.9s | 193.3k | 6 / 1,061 (0.6%) |
| Databricks | 78% | 94% | 1 | 1% | 18.3s | 62.4k | 7 / 683 (1.0%) |
| Snowflake | 77% | 94% | 1 | 1% | 19.5s | 59.0k | 9 / 687 (1.3%) |
| Cube `1.6.28` | 62% | 94% | 1 | 1% | 21.5s | 110.4k | 60 / 764 (7.8%) |
| RawSQL (ungoverned ref) | 81% | 95% | 0 | 1% | 16.8s | 40.1k | 0 / 603 (0.0%) |

### BEAVER Enterprise DW (`n=81`, 97 tables)

| Arm | Exact | Effective | Refused | Confidently wrong | Med Wall | Med Tokens | Flagged events (`med / p90`) | Model Footprint (`LOC / package KB`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Semantic Rails `0.4.2` | 7.4% | 23.5% | 10 | 27.2% | 87.9s | 612.4k | 2 (0.0 / 0) | 882 LOC / 79 KB |
| Snowflake | 9.9% | 23.5% | 20 | 27.2% | 103.9s | 757.9k | 906 (6.0 / 36) | 2,233 LOC / 148 KB |
| Cube `1.6.28` | 3.7% | 23.5% | 12 | 22.2% | 123.6s | 1,435.9k | 713 (6.0 / 20) | 676 LOC / 94 KB |
| dbt MetricFlow | 1.2% | 22.2% | 14 | 22.2% | 164.7s | 691.3k | 83 (1.0 / 2) | 1,620 LOC / 4,454 KB |
| Databricks | 8.6% | 21.0% | 22 | 23.5% | 126.1s | 1,102.9k | 1,134 (10.0 / 37) | 2,309 LOC / 125 KB |
| Malloy `4.0` (n=80) | 8.8% | 16.2% | 7 | 27.5% | 92.2s | 874.3k | 34 (0.0 / 1) | 1,723 LOC / 114 KB |
| RawSQL (ungoverned ref) | 11.1% | 23.5% | 4 | 27.2% | 62.2s | 235.4k | 40 (0.0 / 2) | - |

Cube used JavaScript loops to generate models. Source LOC counts the generator code. Malloy had one indeterminate case, leaving 80 scored answers. See [reliability](RELIABILITY.md) for the query-record denominators.

---

## 3. ACME and Contoso

### A. dbt Labs ACME Insurance (`11` tasks, `29` tables)
[dbt Labs source](https://github.com/dbt-labs/semantic-layer-llm-benchmarking/tree/ac20c9292fa88ec44d30aeeae61ee41a51e31748) · [Builder](scripts/build_acme.py) · [Aggregate results](results/competitor_dbt_acme.json)

| Arm | Effective Acc. | Med Query Wall | Med Query Tokens | Build Time | Footprint (`LOC / package KB`) | Flagged events |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Semantic Rails `0.4.2` | 11/11 (100%) | 21.3s | 62.6k | 7.3m | 489 LOC / 24.8 KB | 0 / 107 |
| dbt MetricFlow | 11/11 (100%) | 34.9s | 89.3k | 12.2m | 750 LOC / 1,952 KB | 1 / 100 |
| RawSQL (ref) | 11/11 (100%) | 24.4s | 61.4k | - | - | 0 / 77 |

Each arm had nine exact matches and two equivalents. The [ACME scoring breakdown](RUBRIC.md#acme) explains the six non-exact answers.

### B. Cube ContosoRetailDW (`96` tasks, `25` tables, `34.3M` rows)
[Cube source](https://github.com/cubedevinc/semantic-layer-benchmark/tree/4c37310f9fae65255f6d0015475b430ceea3ab1f) · [Builder](scripts/build_contoso.py) · [Aggregate results](results/competitor_cube_contoso.json)

| Arm | Exact | Effective Acc. | Confidently wrong | Med / p90 Query Tokens | Med / p90 Query Wall | Flagged events | Build Time | Footprint (`LOC / package KB`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Semantic Rails `0.4.2` | 25/96 (26.0%) | 69/96 (71.9%) | 7.3% | 86.2k / 217.8k | 33.7s / 95.7s | 0 / 1,031 (0.0%) | 11.3m | 535 LOC / 31.6 KB |
| Cube `1.6.28` | 27/96 (28.1%) | 69/96 (71.9%) | 7.3% | 204.4k / 634.1k | 36.3s / 114.9s | 241 / 1,118 (21.6%) | 11.8m | 555 LOC / 52.5 KB |
| RawSQL (ref) | 26/96 (27.1%) | 71/96 (74.0%) | 6.2% | 65.4k / 106.3k | 30.6s / 51.6s | 3 / 718 (0.4%) | - | - |

Cube published 100 questions and [excluded Q33](https://github.com/cubedevinc/semantic-layer-benchmark/blob/4c37310f9fae65255f6d0015475b430ceea3ab1f/REPORT.md#L97) because the reference exceeded its memory limit. The DuckDB comparison also excludes Q21 (over 50,000 rows) and Q29 and Q39 (empty results). The [replay policy](RUBRIC.md#contoso-replays) describes the handling of 21 sessions before scoring. Contoso had 190 rulings.

ACME and Contoso used the default tier configuration. The served tier was unavailable. Build times refer to completed builds. Two earlier Semantic Rails Contoso build attempts ended in infrastructure errors and are excluded.

## Reproduce the data

Use Python 3.12 and uv. From the repository root, run the following commands to test the builders with synthetic inputs and check the reported outcome counts, event rates, pooled totals and lines of code.

```sh
uv run --no-project python scripts/check_results.py
uv run --python 3.12 --with duckdb==2.0.1 --with sqlglot==30.40.0 python scripts/test_benchmark.py
```

The builders reconstruct DuckDB data, evidence guides, schemas, questions and reference results from public inputs. Model sessions and adjudication are separate steps. BIRD, BEAVER and LiveSQLBench are supplied as aggregate results only.

### ACME

```sh
mkdir -p work
git clone https://github.com/dbt-labs/semantic-layer-llm-benchmarking work/dbt
git -C work/dbt checkout --detach ac20c9292fa88ec44d30aeeae61ee41a51e31748
uv run --python 3.12 --with duckdb==2.0.1 --with sqlglot==30.40.0 python scripts/build_acme.py --upstream work/dbt --out work/acme
```

Expected output is 29 tables, 162 columns, 977 rows and 11 reference results. Only `ACME_Insurance/data` supplies tables. The evaluator extracts the questions and SQL from the pinned notebook results file. It measures elapsed days from claim opening to closure on question 7 and omits an extra party identifier on question 10. It uses the benchmark’s column aliases for all 11 results. The agent guide includes business definitions, column types and a sample row per business table.

### Contoso

```sh
mkdir -p work
git clone https://github.com/cubedevinc/semantic-layer-benchmark work/cube
git -C work/cube checkout --detach 4c37310f9fae65255f6d0015475b430ceea3ab1f
uv run --python 3.12 --with duckdb==2.0.1 --with sqlglot==30.40.0 python scripts/build_contoso.py --upstream work/cube --raw-dir work/archives --out work/contoso
```

Expected output is 25 tables, 244 columns, 34,326,475 rows and 96 reference results. The script downloads missing [ContosoRetailDW archives](https://huggingface.co/datasets/jocapc/ContosoRetailsDW) and verifies their SHA-256 digests. Add `--offline` to the script arguments when all ZIP files are cached. The [input manifest](scripts/contoso_inputs.json) lists raw column order from the [Microsoft Contoso warehouse schema](https://github.com/microsoft/sql-server-samples/tree/master/samples/databases/contoso-data-warehouse). The builder projects Cube’s retail schema and translates ClickHouse queries to DuckDB. It preserves the original question IDs. The agent guide uses Cube’s pinned `fixtures/semantic_layer.md` with DuckDB table names and appends per-table counts. The repository license covers the code here. Consult the upstream sources for their separate data and documentation terms.

### Separate the evaluator from the agent

Choose a new or empty output directory. Each build checks source digests, table names, counts and reference execution. It generates these files.

| Path | Use |
|---|---|
| `agent/*.duckdb`, `agent/schema.sql` and `agent/docs.md` | Expose the business data, schema and evidence guide read-only. |
| `tasks.jsonl` | The runner supplies one question at a time. |
| `evaluator/gold.jsonl` | The evaluator receives SQL, column names, row counts and results. |
| `manifest.json` | Check the source revision and dataset counts. |

Keep the upstream checkout, cache, full task list and evaluator output outside the agent’s accessible filesystem. Only mount the `agent/` subdirectory. The upstream notebook contains answers. Successful reference execution checks the dataset build and does not establish model accuracy.
