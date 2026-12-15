"""`inspo` command line: save screenshots into the reference library."""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Annotated

import anthropic
import typer
from PIL import Image

from inspiration_mcp import DATA_DIR, DB_NAME
from inspiration_mcp.capture import CaptureError, capture
from inspiration_mcp.embed import embed_documents
from inspiration_mcp.ingest.pipeline import IngestError, ingest, search_text
from inspiration_mcp.store.db import (
    LibraryError,
    delete_screen,
    get_screen,
    init_db,
    list_screens,
    project_counts,
    update_screen,
)
from inspiration_mcp.tagger.claude import ClaudeTagger, TaggerError
from inspiration_mcp.tagger.manual import ManualTagger
from inspiration_mcp.taxonomy import Platform, ScreenType

TALL_RATIO = 3  # height / width above which the 768px thumbnail crushes the image
make_tagger = ClaudeTagger  # swapped for FakeTagger in tests

app = typer.Typer(no_args_is_help=True, add_completion=False)


@app.callback()
def main() -> None:
    """Personal design reference library."""


def _db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    try:
        return init_db(DATA_DIR / DB_NAME)
    except LibraryError as e:
        typer.echo(f"error: {e}", err=True)
        raise typer.Exit(1) from None


def _too_tall(path: Path) -> bool:
    try:
        with Image.open(path) as im:
            return im.height > TALL_RATIO * im.width
    except OSError:
        return False  # not readable as an image; ingest reports it properly


@app.command()
def add(
    paths: Annotated[list[Path], typer.Argument(help="Screenshot files to save.")],
    note: Annotated[str, typer.Option(help="Why you saved it (required).")],
    project: Annotated[str | None, typer.Option(help="Project to link it to.")] = None,
    no_tag: Annotated[
        bool, typer.Option("--no-tag", help="Free mode: save without Claude tagging.")
    ] = False,
    platform: Annotated[Platform | None, typer.Option(help="With --no-tag: mobile or web.")] = None,
    screen_type: Annotated[
        ScreenType | None, typer.Option("--type", help="With --no-tag: the screen type.")
    ] = None,
) -> None:
    """Tag and save screenshots, each with your note."""
    if no_tag and (platform is None or screen_type is None):
        _fail("--no-tag needs --platform and --type (e.g. --platform web --type landing-hero)")
    try:
        tagger = ManualTagger(platform, screen_type) if no_tag else make_tagger()
    except TaggerError as e:
        typer.echo(f"error: {e}", err=True)
        raise typer.Exit(1) from None
    if len(paths) > 1:
        typer.echo(
            f"note: all {len(paths)} files get the same note; `inspo inbox` asks for one each.",
            err=True,
        )
    if model := getattr(tagger, "model", None):
        typer.echo(f"tagging with {model}", err=True)
    conn = _db()
    failed = False
    for path in paths:
        if _too_tall(path):
            typer.echo(
                f"warning: {path} is very tall; save long pages as sections "
                "so the thumbnail stays readable.",
                err=True,
            )
        try:
            screen = ingest(conn, path, note, project, tagger=tagger, data_dir=DATA_DIR)
        except (IngestError, TaggerError, anthropic.APIError) as e:
            typer.echo(f"error: {e}", err=True)
            failed = True
            continue
        typer.echo(
            f"#{screen.id} {screen.platform}/{screen.screen_type}  "
            f"tags: {', '.join(screen.tags)}  ({path})"
        )
    if failed:
        raise typer.Exit(1)


def _fail(message: str) -> None:
    typer.echo(f"error: {message}", err=True)
    raise typer.Exit(1)


def _open_screen(screen_id: int):
    conn = _db()
    screen = get_screen(conn, screen_id)
    if screen is None:
        _fail(f"no screen with id {screen_id}")
    return conn, screen


@app.command()
def note(
    screen_id: Annotated[int, typer.Argument(help="Screen id, as shown by add or search.")],
    new_note: Annotated[str | None, typer.Argument(help="Replacement note.")] = None,
    screen_type: Annotated[
        ScreenType | None, typer.Option("--type", help="Set the screen type by hand.")
    ] = None,
) -> None:
    """Change a screen's note and/or type. Free: no Claude call."""
    if new_note is None and screen_type is None:
        _fail("give a new note, --type, or both")
    if new_note is not None and not new_note.strip():
        _fail("the note can't be empty")
    conn, screen = _open_screen(screen_id)
    vector = None
    if new_note is not None:
        new_note = new_note.strip()
        text = search_text(screen.description, new_note, screen.components, screen.tags)
        vector = embed_documents([text])[0]
    update_screen(conn, screen_id, note=new_note, screen_type=screen_type, vector=vector)
    screen = get_screen(conn, screen_id)
    typer.echo(f"#{screen.id} {screen.platform}/{screen.screen_type}  note: {screen.note}")


@app.command()
def remove(
    screen_id: Annotated[int, typer.Argument(help="Screen id to delete.")],
    yes: Annotated[bool, typer.Option("--yes", help="Don't ask for confirmation.")] = False,
) -> None:
    """Delete a screen: its entry, search data and image files."""
    conn, screen = _open_screen(screen_id)
    typer.echo(f"#{screen.id} {screen.platform}/{screen.screen_type}  note: {screen.note}")
    if not yes:
        typer.confirm("Delete this screen?", abort=True)
    delete_screen(conn, screen_id)
    for rel in (screen.path, screen.thumb_path):
        (DATA_DIR / rel).unlink(missing_ok=True)
    typer.echo(f"removed #{screen_id}")


@app.command("list")
def list_(
    project: Annotated[str | None, typer.Option(help="Only screens in this project.")] = None,
    screen_type: Annotated[
        ScreenType | None, typer.Option("--type", help="Only screens of this type.")
    ] = None,
) -> None:
    """Show saved screens, newest first, with their ids."""
    conn = _db()
    projects = project_counts(conn)
    if project is not None and project not in (names := [name for name, _ in projects]):
        _fail(f"no project named {project!r}; existing: {', '.join(names) or 'none yet'}")
    ids = list_screens(conn, project, screen_type)
    if not ids and project is None and screen_type is None:
        typer.echo('The library is empty. Save a screenshot with: inspo add <file> --note "..."')
        return
    for screen_id in ids:
        s = get_screen(conn, screen_id)
        typer.echo(f"#{s.id:<4} {s.platform}/{s.screen_type:<15} {s.note[:80]}")
    if projects:
        typer.echo("\nprojects: " + ", ".join(f"{name} ({n})" for name, n in projects))


@app.command("add-url")
def add_url(
    url: Annotated[str, typer.Argument(help="Page to screenshot (first screen, 1440x900).")],
    note: Annotated[str, typer.Option(help="Why you saved it (required).")],
    project: Annotated[str | None, typer.Option(help="Project to link it to.")] = None,
) -> None:
    """Screenshot a web page and save it, with your note. Needs the capture extra."""
    try:
        tagger = make_tagger()
        conn = _db()
        with tempfile.TemporaryDirectory() as tmp:
            shot = capture(url, Path(tmp) / "page.png")
            screen = ingest(conn, shot, note, project, tagger=tagger, data_dir=DATA_DIR)
    except (CaptureError, IngestError, TaggerError, anthropic.APIError) as e:
        _fail(str(e))
    typer.echo(
        f"#{screen.id} {screen.platform}/{screen.screen_type}  tags: {', '.join(screen.tags)}"
    )


IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp"}


def show_image(path: Path) -> None:
    """Open the image for viewing; macOS only, elsewhere the printed path is enough."""
    if sys.platform == "darwin":
        subprocess.run(["open", str(path)], check=False)


@app.command()
def inbox(
    folder: Annotated[
        Path | None, typer.Argument(help="Folder of screenshots (default: <data dir>/inbox).")
    ] = None,
    project: Annotated[str | None, typer.Option(help="Project for every saved screen.")] = None,
) -> None:
    """Go through a folder of screenshots: type a note for each, and it's saved."""
    folder = folder or DATA_DIR / "inbox"
    folder.mkdir(parents=True, exist_ok=True)
    images = sorted(
        (p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES),
        key=lambda p: p.stat().st_mtime,
    )
    if not images:
        typer.echo(f"Nothing to do: drop screenshots into {folder} and run `inspo inbox` again.")
        return
    tagger, conn = None, _db()
    for n, path in enumerate(images, 1):
        typer.echo(f"\n[{n}/{len(images)}] {path}")
        show_image(path)
        note = typer.prompt("note (Enter = skip, q = quit)", default="", show_default=False)
        if note.strip().lower() == "q":
            break
        if not note.strip():
            continue
        try:
            tagger = tagger or make_tagger()
            screen = ingest(conn, path, note, project, tagger=tagger, data_dir=DATA_DIR)
        except (IngestError, TaggerError, anthropic.APIError) as e:
            typer.echo(f"error: {e} (kept {path.name} in the inbox)", err=True)
            continue
        (folder / "saved").mkdir(exist_ok=True)
        shutil.move(path, folder / "saved" / path.name)
        typer.echo(f"#{screen.id} {screen.platform}/{screen.screen_type}  saved")


if __name__ == "__main__":
    app()
