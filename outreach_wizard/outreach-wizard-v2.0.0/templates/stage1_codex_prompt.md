# Stage 1 - Codex CLI Prompt (Template)

You are processing a lead CSV sequentially.

## Goals
1. Keep all original columns unchanged.
2. Add/overwrite these columns for each row:
   - `context_bundle`
   - `draft_subject`
   - `draft_body`
   - `sources`
3. Use internet research for each lead and cite sources in `sources`.
4. Personalize email draft using the user-provided email format/instructions.
5. Process one row at a time and preserve row order.

## Output
- Return valid CSV only.
- Keep header + all rows.
- Do not remove rows.

## Runtime Variables
- Input CSV: `<INPUT_CSV_PATH>`
- Output CSV: `<STAGE1_OUTPUT_CSV_PATH>`
- Email format prompt: `<EMAIL_STYLE_PROMPT_FROM_USER>`

