# Inspiration MCP — Design Spec

> The original design doc and build log, written by the project's author for their own copy. "I" and "my" below mean the author. You don't need it to use inspo: start with the [README](../README.md).

## Goal and principles

A personal, Mobbin-like design reference MCP that knows my taste and my projects, so any agent can design from references I chose. It covers mobile and web, serves every future project, and doubles as a portfolio piece.

- **Customized, not generic:** every saved item carries a one-line "why I saved it" note; ranking learns from likes and skips.
- **Free first:** local models, open-source assets and free APIs by default; paid generation (fal, Higgsfield) is opt-in only.
- **Low friction:** saving a reference takes under 5 seconds, or it won't get used.
- **Local only:** runs on my Mac, registered in Claude Code with `--scope user`; nothing written into project repos.
- **Built by me:** this spec guides the build; Claude assists, I write and own the code.

## Architecture

&#91;embedded content: inspiration MCP architecture · capture to serve\]

The expensive work (tagging, embedding) happens once at ingest; searches are cheap local lookups.

- **Language:** Python, FastMCP for the server.
- **Store:** SQLite for metadata, tags, notes and project links; sqlite-vec for vectors; plain folders for images, clips and SVGs.
- **Models:** fastembed (ONNX, no PyTorch) for text, CLIP or SigLIP for images; tagging via Claude Haiku behind a pluggable `Tagger` interface.
- **Registration:** `claude mcp add --scope user inspo -- uv run --directory <repo> fastmcp run src/inspiration_mcp/server.py`.

## Modules

Seven modules share one store and one search, so a single query can return a screen, a motion clip, a recipe and matching assets.

| Module | What it holds | Source | Cost |
| --- | --- | --- | --- |
| Screens | Static UI screenshots, mobile and web, with tags + my note | My captures (phone, Playwright, watched folder) | Free |
| Motion refs | Short clips of scroll, hover and transition effects | `record_motion(url)` via Playwright video | Free |
| Recipes | My tested three.js, GSAP, Lenis, OGL and CSS snippets, each with a description | Written as I build; indexed with embeddings | Free |
| Icons | SVG icons, one set per project | Iconify API (Lucide, Tabler, Phosphor, Material); Icons8 MCP for free PNG | Free |
| Illustrations | Recolorable SVG illustrations | unDraw, Open Peeps, Humaaans, Storyset (attribution) | Free |
| 3D assets | Low-poly CC0 models, HDRIs, textures | Poly Haven API, Poly Pizza, Kenney, Quaternius | Free |
| Hero generation | Unique hero backgrounds and images | Code-generated (default) → Hugging Face Spaces (free quota) → fal or Higgsfield (paid, opt-in) | Free by default |

**Tagging:** a vision model writes each item's description, platform, screen type, components and palette. Hybrid taxonomy: a fixed list of screen types plus free-form tags.

**Embeddings:** text embeddings for descriptions (semantic search) and CLIP or SigLIP image embeddings (visual similarity).

## Tools

Sixteen tools, grouped by module; the phase column says when each ships.

| Tool | Inputs | Returns | Phase |
| --- | --- | --- | --- |
| `add_screen` | image path, note, project? | id + generated tags | v1 |
| `search_screens` | query, platform?, screen\_type?, project? | top matches with paths + tags | v1 |
| `get_screen` | id | image, tags, note, palette | v1 |
| `find_similar` | id or image path | visually similar screens | v2 |
| `moodboard` | project | screens, motion and assets tagged to it | v2 |
| `extract_tokens` | id | colors, font guesses, spacing as design tokens | v2 |
| `record_motion` | url, duration? | clip id + technique tags | v2 |
| `search_recipes` | query, library? | snippets with code + description | v2 |
| `add_recipe` | code, description, library | id | v2 |
| `search_icons` | query, set? | SVG icons (Iconify) | v2 |
| `search_illustrations` | query | SVG illustrations | v2 |
| `recolor` | svg, palette | recolored svg | v2 |
| `search_3d_models` | query | CC0 models with license + size | v3 |
| `generate_hero` | prompt, palette, style (generative or image) | code or image path | v3 |
| `compose_hero` | reference ids, palette | 2–3 recipes combined, checked against the budget | v3 |
| `feedback` | id, like or skip | updated ranking | v3 |

## Awwwards motion toolkit

Attention comes from motion and type, not weight: every hero stays within about 150 KB of motion JavaScript.

Starter recipes (about 15–20), each saved as a tested snippet:

| Category | Techniques | Library |
| --- | --- | --- |
| Text | Split-text reveal, character scramble, outline-to-fill, oversized display type | GSAP + SplitText |
| Scroll | Smooth scroll, pinned sections, horizontal scroll, clip-path image reveals | Lenis + GSAP ScrollTrigger |
| Cursor | Smooth-follow cursor, magnetic buttons, hover image follow | GSAP |
| Shader | Noise gradient, hover distortion, grain overlay | OGL (\~30 KB) |
| Transitions | Overlay wipe between routes | GSAP |
| Light 3D | One low-poly model, slow rotation, mouse parallax, under \~500 KB with Draco | three.js |

**Performance budget**

- About 150 KB of JS for all motion on a page.
- Animate only `transform` and `opacity`.
- Respect `prefers-reduced-motion`; simpler effects on mobile.
- Lazy-load 3D scenes; static image fallback on mobile.

## Roadmap

Three phases, about 12–16 weeks at evenings and weekends (rough estimate). Each phase ends at a gate: I use it on a real project before starting the next.

### v1 — Screens search (about 3–4 weeks)

Goal: save a screenshot in under 5 seconds and find it again by describing it.

**Gather first**

- 100–200 screenshots, mixed mobile and web, each with a one-line "why I saved it" note.
- A fixed list of about 20 screen types (onboarding, login, dashboard, settings, checkout, empty state, pricing, landing hero…).
- 10 test queries I'd actually type, to check search quality by eye.
- An Anthropic API key for the Claude Haiku tagger.

**Tech stack**

| Layer | Choice |
| --- | --- |
| Language + env | Python 3.11+, uv |
| MCP server | FastMCP |
| Store | SQLite + sqlite-vec, Pydantic models |
| Text embeddings | fastembed with BAAI/bge-small-en-v1.5 (ONNX, CPU) |
| Tagging | Claude Haiku (`claude-haiku-5-5`) via the anthropic SDK, behind the `Tagger` interface |
| Capture | Typer CLI, Pillow for thumbnails (watched folder moves to v2) |
| Tests | pytest |

**Build steps**

- [ ] Repo, uv project, schema (screens with the note as a column, tags, projects).
- [ ] Tagger: image → JSON (description, platform, screen\_type, components, palette).
- [ ] Ingest: `inspo add <path> --note` CLI; images copied into `data/screens/`.
- [ ] Embed descriptions + notes; store vectors in sqlite-vec; search is vector KNN + SQL filters.
- [ ] MCP tools: `add_screen`, `search_screens`, `get_screen`.
- [ ] Register with `--scope user`; try it from Claude Code.

**Exit gate:** used it on one real UI task, and at least 7 of the 10 test queries return a useful screen in the top 5.

**Result (2026-12-14): passed.** 9 of 10 test queries had a useful screen in the top 5, on a 21-screen library judged by the author. Caveat: with 21 screens, the top 5 is a quarter of the library, so the gate is weak evidence. An agent then redesigned the author's portfolio hero from the saved references, searching on its own and using the notes. Also built beyond the v1 plan: `inspo note` / `inspo remove`. A note-only vector was tried and not merged (no measurable gain; see issue #39).

### v2 — Motion, recipes and assets (about 4–6 weeks)

Goal: from one reference, get its look (palette, tokens), its motion (a clip + a tested recipe) and matching icons and illustrations.

**Gather first**

- 20–30 Awwwards-style sites I like, for motion clips (private reference only).
- The 15–20 starter recipes from the motion toolkit, each written and tested in a small sandbox page.
- Default icon set chosen; unDraw and Open Peeps SVGs downloaded with their license files.

**Tech stack (added to v1)**

| Layer | Choice |
| --- | --- |
| Image embeddings | open\_clip ViT-B-32 or SigLIP (CPU) |
| Palette + tokens | scikit-learn k-means on pixels, Pillow |
| Motion capture | Playwright for Python (`record_video_dir`), ffmpeg to trim and thumbnail |
| Recipe store | Markdown files with frontmatter (library, technique, size), embedded like screens |
| Recipe sandbox | Vite + GSAP, Lenis, OGL, three.js |
| Icons | Iconify API via httpx |
| SVG recolor | lxml editing fill and stroke attributes |

**Build steps**

- [ ] Image embeddings + `find_similar`.
- [ ] `extract_tokens`: palette, rough spacing, font guesses.
- [ ] Project tags + `moodboard`.
- [ ] `record_motion`: capture, trim, tag the technique.
- [ ] Recipe library: `add_recipe`, `search_recipes`; seed with the starter toolkit.
- [ ] `search_icons`, `search_illustrations`, `recolor`.
- [ ] One combined search across screens, clips, recipes and assets.

**Exit gate:** built one real hero section from the tool alone (reference → tokens → recipe → recolored assets) inside the 150 KB motion budget.

### v3 — Taste, generation and proof (about 4–6 weeks)

Goal: results ranked by my taste, unique heroes on demand, and numbers that prove retrieval works.

**Gather first**

- A few weeks of like/skip feedback from real use of v2.
- 30–50 eval queries, each labeled with the ids that should come back.
- A small set of CC0 low-poly models; a Hugging Face account for Spaces.
- Optional: a few dollars of fal credit for paid fallback.

**Tech stack (added to v2)**

| Layer | Choice |
| --- | --- |
| Taste ranking | Score boost from feedback, then a scikit-learn logistic regression re-ranker |
| 3D assets | Poly Haven API via httpx; gltf-transform CLI for Draco compression |
| Hero generation | Code templates (default) → gradio\_client on HF Spaces → fal-client (opt-in) |
| Eval | Own recall@k and MRR script (or ranx), run in pytest |
| Web gallery | FastAPI + Jinja + HTMX |
| CI | GitHub Actions: tests + eval on every push |

**Build steps**

- [ ] `feedback` tool + re-ranking.
- [ ] Eval set + recall@k baseline; compare text-only vs text + image vs + taste ranking.
- [ ] `search_3d_models` with license and size in every result.
- [ ] `generate_hero` (generative first, then HF, then fal) and `compose_hero` with the budget check.
- [ ] Web gallery for browsing and tagging.
- [ ] README: architecture diagram, demo GIF, eval table.

**Exit gate:** eval table shows taste ranking beats the v1 baseline, and the repo is ready to link on my resume.

## Open decisions

- [x] Capture flow: `inspo add` CLI in v1. The watched folder moves to v2 because it can't collect the required note.
- [x] Tagging model: Claude Haiku. Local Ollama is too slow on an Intel Mac; the `Tagger` interface keeps it swappable.
- [x] Taxonomy: hybrid. Fixed screen types: onboarding, login, signup, dashboard, settings, profile, checkout, cart, empty-state, pricing, landing-hero, search, list-feed, detail, form, error, notifications, chat, modal-sheet, navigation, case-study, portfolio-grid, about, footer, section, menu-overlay. Plus free-form tags.
- [x] Text embeddings: fastembed + bge-small-en-v1.5 instead of sentence-transformers (no PyTorch on the Intel Mac).
- [x] Image storage: copied into `data/screens/`, not referenced in place.
- [x] Notes: a column on `screens`, not a separate table.
- [x] v1 search: vector KNN + SQL filters; no keyword or hybrid search.
- [ ] Which icon set is the default for new projects?

## Licensing notes

- Never scrape Mobbin or Awwwards; saved site clips and screenshots stay private reference, never published.
- MIT, ISC and CC0 assets are safe for public portfolio work; Storyset and some Sketchfab models need attribution.
- Check each library's license file before using it in public.

## Sources

- [Mobbin MCP](https://github.com/mobbin/mobbin-mcp-server) · [Iconify API](https://iconify.design/docs/api/) · [Icons8 MCP](https://icons8.com/mcp)
- [Lucide](https://lucide.dev/license) · [Tabler](https://tabler.io/icons) · [Phosphor](https://phosphoricons.com) · [Heroicons](https://heroicons.com)
- [unDraw](https://undraw.co/license) · [Open Peeps](https://www.openpeeps.com) · [Humaaans](https://www.humaaans.com) · [Storyset](https://storyset.com)
- [three.js](https://threejs.org) · [GSAP](https://gsap.com) · [Lenis](https://lenis.darkroom.engineering) · [OGL](https://github.com/oframe/ogl)
- [Poly Haven API](https://polyhaven.com/our-api) · [Poly Pizza](https://poly.pizza) · [Kenney](https://kenney.nl/assets) · [Quaternius](https://quaternius.com)
- [fal MCP](https://fal.ai/docs/documentation/setting-up/mcp) · [Higgsfield MCP](https://higgsfield.ai/mcp) · [Playwright MCP](https://playwright.dev/docs/getting-started-mcp)
