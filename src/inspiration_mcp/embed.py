"""Text embeddings via fastembed (ONNX, CPU). The model loads lazily on first use."""

import os
import sys

# Must be set before huggingface_hub is imported (via fastembed): no telemetry in the
# user agent, and never send a stored HF token when downloading the public model.
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")

from functools import cache  # noqa: E402

from fastembed import TextEmbedding  # noqa: E402

from inspiration_mcp import DATA_DIR  # noqa: E402

MODEL_NAME = "BAAI/bge-small-en-v1.5"
MODEL_DIR = DATA_DIR / "models"


@cache
def _model() -> TextEmbedding:
    if not MODEL_DIR.exists() or not any(MODEL_DIR.iterdir()):
        # stderr only: in the MCP server, stdout is the JSON-RPC channel.
        print("downloading embedding model (~64 MB, once)...", file=sys.stderr, flush=True)
    return TextEmbedding(MODEL_NAME, cache_dir=str(MODEL_DIR))


def embed_documents(texts: list[str]) -> list[list[float]]:
    return [v.tolist() for v in _model().passage_embed(texts)]


def embed_query(text: str) -> list[float]:
    # bge expects an instruction prefix on queries; query_embed adds it.
    return next(iter(_model().query_embed(text))).tolist()
