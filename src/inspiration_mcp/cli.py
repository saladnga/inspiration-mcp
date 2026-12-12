"""`inspo` command line: save screenshots into the reference library."""

from pathlib import Path
from typing import Annotated

import anthropic
import typer
from PIL import Image

from inspiration_mcp import DATA_DIR
from inspiration_mcp.ingest.pipeline import IngestError, ingest
from inspiration_mcp.store.db import init_db
from inspiration_mcp.tagger.claude import ClaudeTagger, TaggerError

DB_NAME = "inspo.db"
TALL_RATIO = 3  # height / width above which the 768px thumbnail crushes the image
make_tagger = ClaudeTagger  # swapped for FakeTagger in tests

app = typer.Typer(no_args_is_help=True, add_completion=False)


@app.callback()
def main() -> None:
    """Personal design reference library."""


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
) -> None:
    """Tag and save screenshots, each with your note."""
    try:
        tagger = make_tagger()
    except TaggerError as e:
        typer.echo(f"error: {e}", err=True)
        raise typer.Exit(1) from None
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = init_db(DATA_DIR / DB_NAME)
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
