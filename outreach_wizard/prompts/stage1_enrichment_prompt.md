# Stage 1 Prompt Template (CSV Enrichment)

Use this prompt in your CLI agent for the first pass.

## Goal
Take an input CSV of leads and return an enriched CSV with exactly one extra column per lead:
- `context_bundle`

## Rules
1. Keep all original columns unchanged.
2. Add only one new column: `context_bundle`.
3. `context_bundle` should contain concise, useful context for outreach (service fit, local context, notes).
4. Keep email values lowercase and trimmed.
5. Do not remove rows.
6. Do not change row order.

## Output Format
Return valid CSV with the original header plus `context_bundle`.

## Run Inputs
- Input CSV path: `<PASTE_INPUT_CSV_PATH>`
- Output CSV path: `<PASTE_OUTPUT_CSV_PATH>`

## Prompt Body
You are enriching outreach leads for a send console workflow.
Read the CSV from `<PASTE_INPUT_CSV_PATH>` and write enriched CSV to `<PASTE_OUTPUT_CSV_PATH>`.
Add exactly one new column named `context_bundle`.
Keep every original row and column, preserve order, and output strict CSV only.
