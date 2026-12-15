# Query-phase reliability

The result tables report **explicit error flags per recorded event**. This measurement describes tool traffic. Accuracy and refusals are reported separately in the [scoring rubric](RUBRIC.md).

## Counting rules

Use only the selected query sessions for each suite and arm. Exclude build sessions. Include repeated calls and calls to the evidence reader. Count an invocation once and include tool-discovery records (`tools_list`). Count an error when the event has `is_error = true`. Do not infer an explicit flag from text, a refusal or a later wrong answer.

In each JSON file, `query_tool_errors.total_calls` is the historical field for **all these events**, including discovery. The field `queries` counts query-session records. The accuracy field `counted` counts scored questions. For BEAVER, Malloy has 81 records and 80 scored questions because one answer was indeterminate. RawSQL has 82 records and 81 scored questions. The aggregate does not identify the reason for the extra record.

For a set of suites, sum integer counts before rounding.

```text
error rate = sum(total_errors) / sum(total_calls)
percent without an explicit error = 100 × (1 − error rate)
```

The six semantic layers share BIRD, BEAVER and LiveSQLBench. On those suites, Semantic Rails had 2 flagged events out of 4,910, or 99.96% without a flag. Adding ACME and Contoso gives 2 out of 6,048, or 99.97%. Only Semantic Rails and RawSQL ran on all five suites. Compare systems over the same suites.

## Why the session-level metric differs

The session scorer excludes discovery events. It also recognizes error messages in tool responses even when the tool returns no explicit flag. It tracks refusals separately. A call without a recorded error can still be a refusal. The two measures have different numerators and denominators.

| Semantic Rails 0.4.2 | Explicit flags / events | Session errors / invocations | Difference in denominators |
|---|---:|---:|---:|
| BIRD | 0 / 764 | 2 / 564 | 200 |
| BEAVER | 2 / 2,495 | 8 / 2,333 | 162 |
| LiveSQLBench | 0 / 1,651 | 1 / 1,451 | 200 |
| ACME | 0 / 107 | 0 / 85 | 22 |
| Contoso | 0 / 1,031 | 2 / 839 | 192 |
| **All five** | **2 / 6,048** | **13 / 5,272** | **776** |

The session measure gives 99.75% of invocations without a recorded error. This table reconciles the two definitions for Semantic Rails. Use the explicit-flag column for comparisons with the other published arms.

## Verification

Run `uv run --no-project python scripts/check_results.py` to check the aggregates. For a new run, pass one JSONL file per query session from a single arm to `--events`. Each line must be a discovery event or an invocation with a boolean error flag. The script prints totals without printing arguments or responses.

The ACME and Contoso event records reconcile to the published totals across all three arms, including two discovery events per session. For the other three suites, the Semantic Rails totals differ by two records per session as well. Public files provide aggregate checks only. They do not include session traces or allow independent reconstruction of every flag.
