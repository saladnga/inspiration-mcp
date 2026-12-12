import logging
import sys

from fastmcp import FastMCP

# stdout carries JSON-RPC; logs must go to stderr.
logging.basicConfig(stream=sys.stderr, level=logging.INFO)

mcp = FastMCP("inspiration-mcp")
