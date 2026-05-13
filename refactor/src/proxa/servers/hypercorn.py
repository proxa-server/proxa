from __future__ import annotations
import anyio, sys
from .base import ServerAdapter

class HypercornAdapter(ServerAdapter):
    @property
    def name(self) -> str:
        return "hypercorn"

    async def start_worker(self, app: str, port: int) -> anyio.abc.Process:
        cmd = [
            sys.executable, "-m", "hypercorn", app, 
            "--bind", f"127.0.0.1:{port}", "--log-level", "info"
        ]
        return await anyio.open_process(cmd)
