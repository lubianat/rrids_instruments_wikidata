# RRID Instruments Scraper

Exports SciCrunch RRID instrument records to TSV, plus a Mix'n'Match-ready TSV.

Catalog: https://mix-n-match.toolforge.org/#/catalog/7511

## Setup
- Python 3.10+ and [uv](https://github.com/astral-sh/uv) installed.
- Install deps from the lockfile: `uv sync`
- Set API key via `export SCICRUNCH_API_KEY=...` or define `API_KEY` in `login.py`.

## Run
- `python get_scicrunch_rrids.py`
- Outputs:
  - `rrid_instruments.tsv` (full fields)
  - `rrid_instruments_mixnmatch.tsv` with `id`, `name`, `desc` (desc trimmed to 255 chars, falls back to keywords if empty)

Use `max_results`/`show_progress`/paths by calling `write_tsv()` or `write_mixnmatch_tsv()` with arguments inside the script.
