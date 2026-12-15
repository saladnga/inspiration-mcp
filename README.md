# inspo: taste memory for your coding agent

[![CI](https://github.com/saladnga/inspiration-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/saladnga/inspiration-mcp/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Save the UI you like, with a note on **why** you like it. Then ask your agent (Claude Code, Cursor, Claude Desktop, any MCP client) to design something. It searches *your* references, reads your notes, and blends ideas from the ones that fit.

> "Redesign my portfolio hero. Use inspo to find references I've saved."
>
> The agent ran six searches on its own and picked three saved screens: a dark hero with a 3D cube cluster, a page with one huge sentence as the headline (whose note says "the 3D head follows the cursor", a detail no screenshot shows), and a homepage built around GitHub data. It proposed a hero that took one idea from each and fit them to the existing code.

<!-- Before/after screenshots of the author's own portfolio hero go here:
     docs/images/hero-before.png and docs/images/hero-after.png -->

Everything runs on your machine: screenshots, database and search stay in a local folder. The only network calls are to Anthropic, once per screenshot for tagging (skip with free mode), and a one-time model download.

## Is it for you?

| Good fit | Not a good fit |
| --- | --- |
| You build UI with coding agents regularly | You design a site once a year |
| You have design opinions and already save references | Whatever looks modern is fine |
| You're comfortable in a terminal | You want a one-click app |

**When not to use it:**
- **One known reference:** paste the screenshot or URL straight into Claude.
- **About 15 screenshots:** a Claude Project with them uploaded works.

inspo pays off once your library grows past what fits in a chat (50+ references), when you want the same taste in every project and tool, and when you want the agent to *find* the right reference instead of being handed one.

**Why not just paste a screenshot into Claude?** Pasting gives one reference for one session. inspo remembers your taste across all of them, finds references by intent ("dark minimal", "interactive 3D"), keeps your reasons, and lets the agent combine several references instead of cloning one site.

## Quickstart (about 5 minutes)

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and git.

```sh
git clone https://github.com/saladnga/inspiration-mcp.git
cd inspiration-mcp
uv sync
```

**1. Sign in for tagging** (see [Claude API setup](#claude-api-setup); or skip it and use [free mode](#free-mode-no-account)):

```sh
ant auth login        # or: export ANTHROPIC_API_KEY=sk-ant-...
```

**2. Save your first references.** Put a few screenshots in the inbox folder, then go through them:

```sh
mkdir -p data/inbox      # drop your screenshots in here
uv run inspo inbox
```

Each image opens; type one line about why you saved it, and press Enter. Enter on its own skips an image, and `q` quits.

**3. Connect it to Claude Code** (once, for every project). Replace the path with where you cloned it:

```sh
claude mcp add --scope user inspo -- uv run --directory /absolute/path/to/inspiration-mcp fastmcp run src/inspiration_mcp/server.py
```

For other MCP clients, run the same command (`uv run --directory … fastmcp run src/inspiration_mcp/server.py`) as a stdio server.

**4. Use it.** In any project, ask something like:

> Design the hero section of my site. First call inspo's taste_summary, then search my references (try a few searches), show me the 2–3 screens you'd draw from and what you'd take from each, and wait for my OK before writing code.

## Daily use

| To… | Run |
| --- | --- |
| Save a folder of screenshots, one note each | `uv run inspo inbox` (default folder `data/inbox/`, or `inspo inbox <folder>`) |
| Save one file | `uv run inspo add shot.png --note "why I like it"` |
| Save a web page | `uv run inspo add-url https://example.com --note "why"` (see [Saving from a URL](#saving-from-a-url)) |
| See what's saved, with ids | `uv run inspo list` (filters: `--project`, `--type`) |
| Fix a note | `uv run inspo note 12 "new note"` |
| Fix a screen type | `uv run inspo note 12 --type landing-hero` |
| Delete a screen | `uv run inspo remove 12` (asks first; `--yes` skips) |
| Group screens | add `--project portfolio` when saving; re-adding a saved image just links the project |

You can also just tell your agent: *"save https://example.com to inspo, I like the cursor-following head"*.

- **Don't edit or delete files in `data/screens/` or the database by hand.** The database still points at them; use `inspo note` and `inspo remove`.
- `inspo add a.png b.png --note "…"` gives every file the **same** note. Use `inspo inbox` for one note each.
- Re-running a save is always safe: an image that's already saved is detected and skipped.

### Writing good notes

The note is the most important part: it's your taste, and search weighs it alongside what the tagger sees.

- Say **why**, not just "nice": *"one huge sentence as the headline, lots of breathing room"*.
- **Describe motion and interaction.** The tagger only sees a still frame, so your note is the only place this can come from: *"cursor-following 3D head"*, *"scroll-triggered reveal"*, *"draggable cards"*, *"hover distortion"*.
- Use your own words. Agents are told to ask you for a reason rather than invent one.

## Claude API setup

Tagging (description, screen type, components, colours, style tags) uses Claude. Search and the MCP tools never call Claude: they run locally.

**Option 1: browser sign-in (recommended)**

```sh
ant auth login
```

This signs in to a **Claude Console** account. That's separate from a claude.ai subscription, and usage is billed to your Console organization. Install the `ant` CLI from the [Claude docs](https://docs.claude.com).

- **Name clash:** if `ant --version` prints *Apache Ant*, that's a different tool (a Java build system). Install Anthropic's `ant` and make sure it comes first on your PATH.
- **Claude Code users:** if Claude Code warns that its own `/login` is expiring, run `/login` there first. Otherwise Claude Code may switch to this Console sign-in and bill your conversations to that organization.

**Option 2: API key**

Create a key at [console.anthropic.com](https://console.anthropic.com), then `export ANTHROPIC_API_KEY=sk-ant-...` in the terminal where you run `inspo`. Prefer exporting it per session over putting it in your shell profile: Claude Code reads that variable too and may use it for its own requests.

**Option 3: no account.** See [free mode](#free-mode-no-account).

**Cost:** tagging uses Claude Haiku by default, at well under a cent per screenshot. A few dollars of credit covers thousands. Saving from a URL and searching cost nothing extra.

### Changing the model

Set `INSPO_TAGGER_MODEL` to any current Claude model that accepts images, for example a larger one for richer descriptions:

```sh
INSPO_TAGGER_MODEL=claude-sonnet-5-5 uv run inspo add shot.png --note "…"
```

`inspo add` prints which model it's tagging with. For the MCP server's `add_screen` tools, pass it when registering: `claude mcp add --scope user -e INSPO_TAGGER_MODEL=claude-sonnet-5-5 inspo -- …`. Older models such as Haiku 4.5 reject a setting inspo uses (`effort`); an unknown model name gives a clear error.

### Free mode (no account)

Save without tagging: no Claude call, nothing leaves your machine. You set the platform and type; search then works from your note alone, so make it descriptive.

```sh
uv run inspo add shot.png --note "why I like it" --no-tag --platform web --type landing-hero
```

## Saving from a URL

Optional, because it needs a headless browser (about 110 MB, downloaded once):

```sh
uv sync --extra capture
uv run playwright install chromium
```

Then `uv run inspo add-url <url> --note "…"`, or ask your agent to save a page. It screenshots the first screen at 1440×900, after giving intro animations a moment to settle. One page at a time: it never crawls or follows links.

## MCP tools

| Tool | What it does |
| --- | --- |
| `taste_summary(project?)` | Overview: common screen types, tags and colours, plus every note. Agents should call it first. |
| `search_screens(query, platform?, screen_type?, project?, limit?)` | Closest saved screens by meaning, with your notes |
| `get_screen(screen_id)` | The screen's thumbnail image plus tags, note and palette |
| `add_screen(image_path, note, project?)` | Save and tag a screenshot file |
| `add_screen_from_url(url, note, project?)` | Screenshot a page and save it (needs the capture extra) |

Search `score` is for ranking only (higher is closer). Typical values are 0.6–0.8; it isn't a percentage match.

## Screen types

Every screen gets one type, which you can filter by. Platforms are `mobile` and `web`.

| Type | Meaning |
| --- | --- |
| `onboarding` | Intro screens that explain an app before or right after sign-up |
| `login` | Sign-in screen |
| `signup` | Account creation screen |
| `dashboard` | Overview of data or activity: stats, charts, widgets |
| `settings` | Preferences and account options |
| `profile` | A person's or account's profile page |
| `checkout` | Payment and order confirmation steps |
| `cart` | Items chosen for purchase, before checkout |
| `empty-state` | A screen or area with no content yet, and what to do about it |
| `pricing` | Plans and prices compared |
| `landing-hero` | The first screen of a site or landing page, before scrolling |
| `search` | Search input and results |
| `list-feed` | A scrolling list or feed of items |
| `detail` | One item shown in full: product, article, record |
| `form` | Data entry other than login or sign-up |
| `error` | Error page or failure state, e.g. 404 |
| `notifications` | Alerts, activity or inbox list |
| `chat` | Messaging or conversation interface |
| `modal-sheet` | Dialog, modal or bottom sheet over other content |
| `navigation` | Nav bars, tab bars, sidebars as the main subject |
| `case-study` | A project write-up page in a portfolio |
| `portfolio-grid` | A grid or list of projects or work, as the main content |
| `about` | About page: bio, story, team |
| `footer` | Site footer as the main subject |
| `section` | One content or feature block from further down a longer page |
| `menu-overlay` | Full-screen navigation menu opened over the page |

**Your own types:** create `data/types.toml` (in your data folder):

```toml
[types]
lab = "Experimental playground page of small interactive pieces"
```

Names are lowercase-hyphenated and can't reuse a built-in name. The tagger, filters, `inspo note --type` and agents all see your types. To remove a custom type that saved screens still use, re-type those screens first. inspo stops with a message naming the type rather than losing data.

## Where your library lives

Everything is in `data/` inside the repo by default: screenshots (`screens/`), the database (`inspo.db`), the embedding model (`models/`) and your inbox. It's gitignored, so it never ends up in commits.

To keep it somewhere else, such as iCloud, Dropbox or an external drive, set `INSPO_DATA_DIR`:

```sh
export INSPO_DATA_DIR=~/Library/Mobile\ Documents/com~apple~CloudDocs/inspo
```

For the MCP server, pass it when registering: `claude mcp add --scope user -e INSPO_DATA_DIR=/path/to/library inspo -- …`.

## Privacy

- Screenshots, notes and the database stay on your machine.
- Each screenshot is **sent to Anthropic once** for tagging (downscaled to 1568 px). Free mode (`--no-tag`) sends nothing.
- The first search downloads a ~64 MB embedding model from Hugging Face, with telemetry off and no tokens sent.
- Screenshots of other people's sites belong to their owners. Keep your library private, and use references for inspiration, not copying. Don't scrape sites like Mobbin or Awwwards; inspo saves only pages you choose.

## Checking search quality

Want to know whether search finds what you mean? Write 10 queries you'd actually type, **before** looking at results:

```sh
cp scripts/queries.example.txt data/queries.txt   # then rewrite them in your own words
uv run python scripts/check_queries.py
```

It prints the top 5 screens for each query. Count how many queries have a useful match. A small library makes this easy to pass (top 5 of 20 is a quarter of everything), so re-check as it grows.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `warning: VIRTUAL_ENV=… does not match the project environment` | Harmless: another tool set it. `unset VIRTUAL_ENV` to silence it. |
| `ant auth login` says `Buildfile: build.xml does not exist` | That's Apache Ant. See [Claude API setup](#claude-api-setup). |
| `No Anthropic credentials` | Sign in or set a key ([setup](#claude-api-setup)), or use `--no-tag`. |
| `Python was built without SQLite extension support` | Run through uv (`uv run inspo …`). The project uses uv's own Python, which has it. |
| First search is slow | It's downloading the embedding model once (~64 MB). |
| A save failed halfway | Re-run the same command. Saved images are detected, so nothing is duplicated. |
| Huge screenshots | Handled: images are downscaled before tagging. Save very long pages as separate sections. |

## Development

```sh
uv run pytest                                        # tests (CI runs them on Linux and macOS)
uv run ruff check . && uv run ruff format --check .  # lint
uv run fastmcp dev inspector src/inspiration_mcp/server.py  # try the tools in MCP Inspector
```

The design doc and build log are in [docs/SPEC.md](docs/SPEC.md). In server code, never print to stdout: it carries the MCP protocol.

## License

[MIT](LICENSE). The code is open source; your saved screenshots are yours and never part of the repo.
