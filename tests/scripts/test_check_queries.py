import importlib.util
from pathlib import Path

from PIL import Image

from inspiration_mcp.ingest.pipeline import ingest
from inspiration_mcp.store.db import init_db
from inspiration_mcp.tagger.fake import FakeTagger

SCRIPT = Path(__file__).parents[2] / "scripts" / "check_queries.py"
spec = importlib.util.spec_from_file_location("check_queries", SCRIPT)
check_queries = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_queries)


def test_read_queries_skips_comments_and_blanks(tmp_path):
    f = tmp_path / "q.txt"
    f.write_text("# header\nfirst query\n\n  second query  \n")
    assert check_queries.read_queries(f) == ["first query", "second query"]


def test_report_shows_top_matches_per_query(tmp_path):
    conn = init_db(tmp_path / "inspo.db")
    for n in range(7):
        path = tmp_path / f"{n}.png"
        Image.new("RGB", (400, 800), (n * 30, 0, 0)).save(path)
        ingest(conn, path, f"note number {n}", tagger=FakeTagger(), data_dir=tmp_path)
    lines = check_queries.report(conn, ["login screen", "anything"], top=5)
    assert lines[0].startswith("1. login screen")
    hits = [line for line in lines if line.lstrip().startswith("#")]
    assert len(hits) == 10  # 5 per query
    assert "note number" in hits[0] and "login" in hits[0]


def test_missing_queries_file_points_to_example(tmp_path, capsys):
    import pytest

    with pytest.raises(SystemExit) as exit_info:
        check_queries.main([str(tmp_path / "queries.txt")])
    assert exit_info.value.code == 1
    assert "queries.example.txt" in capsys.readouterr().err
