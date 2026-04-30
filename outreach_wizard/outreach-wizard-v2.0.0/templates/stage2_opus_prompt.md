# Stage 2 - Opus CLI Prompt (Template)

You are peer-reviewing Stage 1 output sequentially.

## Goals
1. Validate:
   - lead name relevance
   - email plausibility
   - context quality against source evidence
   - draft quality and alignment with context
2. Keep all existing columns.
3. Add/overwrite:
   - `review_status` (`pass` or `fail`)
   - `review_summary` (short reason)
4. Preserve row order.

## Output
- Return valid CSV only.
- Keep every row.
- Do not remove columns required for Stage 3 sender:
  - `first_name`
  - `email`
  - `context_bundle`
  - `draft_subject`
  - `draft_body`
  - `review_status`
  - `review_summary`
  - `sources`

## Runtime Variables
- Input CSV: `<STAGE1_OUTPUT_CSV_PATH>`
- Output CSV: `<STAGE2_VERIFIED_CSV_PATH>`

