from inspiration_mcp import embed
from inspiration_mcp.store.db import EMBEDDING_DIM, init_db, insert_vector, knn


def test_vectors_match_store_dimension():
    assert [len(v) for v in embed.embed_documents(["a", "b"])] == [EMBEDDING_DIM] * 2


def test_query_ranks_matching_description_first(tmp_path):
    conn = init_db(tmp_path / "inspo.db")
    login, pricing = embed.embed_documents(
        [
            "Login screen with email and password fields and a sign-in button",
            "Pricing page comparing three subscription tiers",
        ]
    )
    insert_vector(conn, 1, login)
    insert_vector(conn, 2, pricing)
    assert [screen_id for screen_id, _ in knn(conn, embed.embed_query("login form"), k=2)] == [
        1,
        2,
    ]


def test_model_cached_in_data_models():
    embed.embed_query("warm up")
    assert embed.MODEL_DIR.name == "models" and embed.MODEL_DIR.parent.name == "data"
    assert any(embed.MODEL_DIR.iterdir())


def test_hub_telemetry_and_implicit_token_disabled():
    from huggingface_hub import constants

    assert constants.HF_HUB_DISABLE_TELEMETRY
    assert constants.HF_HUB_DISABLE_IMPLICIT_TOKEN


def test_first_download_is_announced_on_stderr(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(embed, "MODEL_DIR", tmp_path / "models")
    monkeypatch.setattr(embed, "TextEmbedding", lambda *a, **k: object())
    embed._model.cache_clear()
    try:
        embed._model()
    finally:
        embed._model.cache_clear()
    out = capsys.readouterr()
    assert out.out == "" and "downloading" in out.err
