from __future__ import annotations
import anyio, time, psutil
from typing import Dict
from .process import WorkerInfo

class Metrics:
    def __init__(self) -> None:
        self.last_ts = 0.0

    async def loop_collect(self, workers: Dict[int, WorkerInfo], interval: float) -> None:
        while True:
            now = time.time()
            for w in list(workers.values()):
                if w.ps is None or not w.ps.is_running():
                    continue
                try:
                    w.cpu_percent = w.ps.cpu_percent(interval=None)
                    w.memory_mb = (w.ps.memory_info().rss or 0) / (1024 * 1024)
                    w.last_update = now
                except psutil.Error:
                    pass
            self.last_ts = now
            await anyio.sleep(interval)
