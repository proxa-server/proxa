from __future__ import annotations
import anyio, psutil, time
from typing import Optional

class WorkerInfo:
    def __init__(self, process: anyio.abc.Process, port: int) -> None:
        self.process = process
        self.pid = process.pid
        self.port = port
        self.started_ts = time.time()
        try:
            self.ps = psutil.Process(self.pid)
        except psutil.Error:
            self.ps = None  # type: ignore[assignment]
        self.cpu_percent = 0.0
        self.memory_mb = 0.0
        self.last_update = 0.0

    async def terminate(self) -> None:
        try:
            self.process.terminate()
            with anyio.move_on_after(3):
                await self.process.aclose()
        finally:
            if self.ps and self.ps.is_running():
                try:
                    self.ps.kill()
                except psutil.Error:
                    pass

async def stop_worker(w: WorkerInfo) -> None:
    await w.terminate()
