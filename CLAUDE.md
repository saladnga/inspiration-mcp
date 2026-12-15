# inspiration-mcp

Personal design reference MCP server. Agents search the user's curated screenshots, with the user's own notes on why each was saved, to design UI. Mobile + web. Small curated set, not a big library.

User guide: README.md. Original design doc and build log: docs/SPEC.md. Tickets: GitHub Issues.

## Layout
src/inspiration_mcp/   server.py (MCP tools), cli.py (`inspo`), capture.py, ingest/, store/, tagger/, taxonomy.py
tests/                 pytest, mirrors src/
scripts/               check_queries.py (search-quality check) and its example queries
data/                  the library: images, SQLite DB, models (gitignored; INSPO_DATA_DIR moves it)
docs/                  SPEC.md

## Commands
uv sync                                              # install (add --extra capture for URL saving)
uv run pytest                                        # tests
uv run ruff check . && uv run ruff format --check .  # lint
uv run fastmcp dev inspector src/inspiration_mcp/server.py  # server + MCP Inspector
uv run fastmcp run src/inspiration_mcp/server.py     # run over stdio

## Stack
- Python 3.11 (uv-managed; sqlite-vec needs SQLite extension loading), uv, FastMCP, SQLite + sqlite-vec, Pydantic, Typer, Pillow, pytest, ruff
- Embeddings: fastembed (ONNX). No PyTorch: it must run on Intel Macs.
- Tagger: pluggable `Tagger` interface (Claude, manual for --no-tag, fake for tests).
- Optional: Playwright for saving from a URL.

## Rules
- Never print() to stdout in server code; stdout is the JSON-RPC channel. Log to stderr only.
- Test-first: failing test, then code.
- pytest and ruff both pass before any PR. CI runs both on Linux and macOS.
- Small diffs. Explain non-obvious choices in 1–2 lines in the PR.
- `data/` is gitignored and private: never commit saved screenshots, the DB or secrets.
- Notes are the user's words: don't invent or rewrite one unless the user asks you to.

## Maintainer workflow
These apply to work on the maintainer's repo (github.com/saladnga/inspiration-mcp):
- The maintainer is the sole decision-maker. Ask before any design decision not in an issue or the spec.
- Work comes from GitHub issues. One branch per issue: `issue-<n>-short-name`. Never push to main.
- Open a PR titled `#<n>: …` with `Closes #<n>` in the body, then stop. The maintainer reviews and merges.
- Never add Co-Authored-By or "Generated with Claude" lines to commits or PRs.
