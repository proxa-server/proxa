from __future__ import annotations
import anyio, sys
from .base import ServerAdapter

class GranianAdapter(ServerAdapter):
    @property
    def name(self) -> str:
        return "granian"

    async def start_worker(self, app: str, port: int) -> anyio.abc.Process:
        cmd = [
            sys.executable, "-m", "granian", app,
            "--interface", "asgi",
            "--host", "127.0.0.1",
            "--port", str(port),
            "--log-level", "info",
        ]
        return await anyio.open_process(cmd)
