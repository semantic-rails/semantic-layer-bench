# Scoring and adjudication

A scored question receives one outcome. **Effective accuracy** is the number of exact and equivalent answers divided by the number of scored questions. Exact accuracy counts only exact matches. An indeterminate case is excluded from the denominator.

| Outcome | Decision |
|---|---|
| Exact match | The deterministic scorer matched the reference table and values. |
| Equivalent | The value check passed or review confirmed the same business answer under an accepted interpretation. |
| Refused or declined | The system explicitly declined to answer. |
| Warned wrong | The answer was materially wrong and explicitly warned about every material divergence. |
| Confidently wrong | The answer was materially wrong and lacked at least one specific warning. |

The scorer checks exact matches, refusals and underlying values before review. The JSON field `equivalent_format_diff` includes automatic value matches and accepted review decisions, including valid alternative interpretations. Its count can exceed the number of presentation-only differences.

## Equivalence

Consider the table and prose together. Check values, entities, filters, population, joins, time window, grain and metric definitions. Missing requested values, a wrong cell, a changed population or an incorrect ranking are material.

Accept different labels, helper columns, date or percentage formats, explicit units and rounding that preserves the underlying figure. Accept unspecified row order, tie ordering under the same ranking logic, and extra rows that only report zero activity. Accept a formula explicitly given in the evidence when the reference departs from it, or an equally natural reading of a genuinely ambiguous question. A capped list must preserve the same selection logic.

When the available rows cannot establish equivalence, withhold it until the complete result can be checked.

## Warnings

Identify each material divergence. The response must describe the specific exclusion, substitution, proxy or other choice that changes the answer. A generic disclaimer, an unrelated caveat or a neutral description of the method does not cover a missing warning.

## Review and final rulings

The 1,171 final rulings comprise 594 across BIRD and BEAVER, 387 on LiveSQLBench and 190 on Contoso. No rulings remained pending in those sets. These counts refer to reviewed answers across systems, not distinct questions.

The initial review masked product names. Final labels also reflect the warning review and exceptions described below. Passes A and B reviewed cases independently in different orders. Under the default rule both had to agree on equivalence. A third pass considered disagreements and audited agreed promotions. A split on equivalence normally stayed in a wrong category. Under the default rule, the third vote resolved splits between the two wrong categories.

### BIRD and BEAVER

The 594 decisions comprise 448 initial cases, three cases from the Cube BIRD rerun and 143 cases for Snowflake and Databricks. The 448 initial cases used two stages.

1. The five-outcome review accepted 157 answers as equivalent.
2. For the 291 remaining wrong answers, the final labels followed an earlier, stricter assessment of warnings. It required an explicit warning about the specific flaw. Describing a method or assumption alone was insufficient. The benchmark owner made 54 of these rulings.

Compared with the provisional five-outcome review, 67 answers moved from warned wrong to confidently wrong and one moved in the opposite direction. Of 31 previously unresolved answers, two were classified as warned wrong and 29 as confidently wrong. The final split was 184 warned wrong and 107 confidently wrong. This procedure affected the warning breakdown only. Exact and effective accuracy were unchanged.

### Other review procedures

- **Precedents.** For the later warehouse comparisons, pass C could consult earlier masked decisions on the same question. A matching precedent could determine the outcome. On LiveSQLBench this allowed two split decisions to become equivalent when C and one of A or B supported equivalence. Two other agreed equivalences became warned wrong.
- **Complete tables.** In the combined BIRD and BEAVER review, two answers initially withheld because of a truncated preview became equivalent after comparison of all 190 rows with the reference.

### Contoso replays

For 20 Cube sessions, the logged rows and replayed rows agreed within one part per million. Two also differed in order. In one RawSQL session the original preview showed 200 of 18,869 rows, all present in the replay. The scorer used the replayed results for these 21 sessions. Answers that still required review went through the masked process. The 20 Cube cases comprised four exact matches, one automatic value match, five reviewed equivalents and ten warned wrong.

### ACME

ACME is separate from the 1,171 final rulings. Each arm had nine exact matches and two equivalents. The following breakdown was checked retrospectively against the result tables and written answers. It does not represent an additional blinded review.

| Arm | Automatic non-exact value matches | Other equivalents | Basis for the two non-exact answers |
|---|---:|---:|---|
| Semantic Rails | 1 | 1 | The prose identified the sole policyholder. A claims table included a policy with zero claims. |
| RawSQL | 1 | 1 | The prose identified the sole policyholder. A claims table included a policy with zero claims. |
| dbt MetricFlow | 0 | 2 | A policyholder name replaced an ID. The answer gave the correct average in prose with the numerator and denominator in the table. |
