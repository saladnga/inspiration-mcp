# Inspiration MCP

A personal, Mobbin-style design reference server built on the Model Context Protocol (MCP).
Save UI screenshots with a note on why you like them; any agent can then search them by
description and look at the matches while designing.

Runs locally. Images, the database and the embedding model live in `data/` (gitignored).

## Setup

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv sync
```

Tagging uses Claude Haiku, so saving needs Anthropic credentials (searching doesn't):

```sh
ant auth login   # browser sign-in; or set ANTHROPIC_API_KEY
```

`ant` here is [Anthropic's CLI](https://github.com/anthropics/anthropic-cli). If your `ant` is Apache Ant
(`Buildfile: build.xml does not exist!`), install Anthropic's with
`go install github.com/anthropics/anthropic-cli/v2/cmd/ant@latest` and run it by full path:
`$(go env GOPATH)/bin/ant auth login`.

Prefer `ant auth login` over exporting `ANTHROPIC_API_KEY` in your shell profile: Claude Code
reads that variable too and may switch to it for its own requests.

## Save screenshots

```sh
uv run inspo add hero.png gallery.png --note "oversized serif headline over a muted photo" --project portfolio
```

- The note is required. Say *what* you like, not just "nice": it is part of what search matches.
- Save long pages as sections (hero, gallery, footer…). Images taller than 3× their width
  get a warning, because the 768px thumbnail would make them unreadable.
- Re-adding a saved image returns the existing screen (and links the new `--project`).

## Use it from Claude Code

Register once for all projects:

```sh
claude mcp add --scope user inspo -- uv run --directory /path/to/inspiration-mcp fastmcp run src/inspiration_mcp/server.py
```

Then ask in any project, e.g. "find me a reference for an editorial landing hero".

| Tool | What it does |
| --- | --- |
| `search_screens(query, platform?, screen_type?, project?, limit?)` | Closest saved screens by meaning, with your notes |
| `get_screen(screen_id)` | The screen's thumbnail image plus tags, note and palette |
| `add_screen(image_path, note, project?)` | Save and auto-tag a screenshot |

The first search in a session loads the embedding model (a few seconds; downloaded once, about 64 MB).

## Development

```sh
uv run pytest                                        # tests
uv run ruff check . && uv run ruff format --check .  # lint
uv run fastmcp dev inspector src/inspiration_mcp/server.py  # MCP Inspector
```

Saved screenshots are private reference: don't publish them or commit them.
