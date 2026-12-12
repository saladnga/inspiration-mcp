# inspiration-mcp

Personal, Mobbin-like design reference MCP server. Agents search my curated screenshots, icons, illustrations and motion recipes to design UI for my projects.
Mobile + web. Personal tool and portfolio piece. Small curated set, not a big library.

Full spec: docs/SPEC.md. Tickets: GitHub Issues (one issue = one PR).

## Layout
src/inspiration_mcp/   server.py (MCP tools), ingest/, store/, tagger/
tests/                 pytest, mirrors src/
scripts/               one-off CLI helpers
data/                  images + SQLite DB (gitignored)
docs/                  SPEC.md

## Commands
uv sync                                              # install
uv run pytest                                        # tests
uv run ruff check . && uv run ruff format --check .  # lint
uv run fastmcp dev inspector src/inspiration_mcp/server.py  # server + MCP Inspector
uv run fastmcp run src/inspiration_mcp/server.py     # run over stdio

## Stack
- Python 3.11, uv, FastMCP, SQLite + sqlite-vec, Pydantic, Typer, Pillow, pytest, ruff
- Embeddings: fastembed (ONNX). No PyTorch: dev machine is an Intel Mac.
- Tagger: pluggable `Tagger` interface.
- Free-first: Iconify, unDraw, Open Peeps, code-generated heroes (GSAP, Lenis, OGL).

## Rules
- Never print() to stdout in server code; stdout is the JSON-RPC channel. Log to stderr only (`logging` configured to sys.stderr).
- I'm the sole author and decision-maker. Ask before any design decision not in the spec.
- Scope: v1 only (screen search) until I say otherwise.
- One branch per issue: `issue-<n>-short-name`. Never push to main.
- Test-first: failing test, then code.
- Before opening a PR: pytest and ruff both pass.
- Open a PR titled `#<n>: …` with `Closes #<n>` in the body, then stop. I review and merge.
- Small diffs. Explain non-obvious choices in 1–2 lines in the PR.
- `data/` is gitignored. No secrets in code.
- Never add Co-Authored-By or "Generated with Claude" lines to commits or PRs.
