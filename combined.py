"""Serve the unchanged Matrix routes, Swipe REST and MCP on one paid instance."""
from contextlib import asynccontextmanager
import importlib.util
from pathlib import Path
import sys

from asgiref.wsgi import WsgiToAsgi
from starlette.applications import Starlette
from starlette.routing import Mount
from matrix_api import app as matrix_app

SWIPE_ROOT = Path(__file__).with_name('swipe_brain')
sys.path.insert(0, str(SWIPE_ROOT))
from mcp_server import mcp

spec = importlib.util.spec_from_file_location('swipe_rest', SWIPE_ROOT/'main.py')
swipe_rest = importlib.util.module_from_spec(spec)
spec.loader.exec_module(swipe_rest)
mcp_app = mcp.streamable_http_app(streamable_http_path='/', json_response=True,
                                stateless_http=True, host='0.0.0.0')

@asynccontextmanager
async def lifespan(app):
    async with mcp.session_manager.run():
        yield

app = Starlette(routes=[
    Mount('/mcp', app=mcp_app),
    Mount('/swipe', app=WsgiToAsgi(swipe_rest.app)),
    Mount('/', app=WsgiToAsgi(matrix_app)),
], lifespan=lifespan)
