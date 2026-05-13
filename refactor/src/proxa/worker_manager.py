from __future__ import annotations
import anyio, random
from typing import Dict, Set, Optional, List
from .servers import ServerAdapter
from .process import WorkerInfo

class WorkerManager:
    def __init__(self, adapter: ServerAdapter, app: str, port_min: int, port_max: int) -> None:
        self.adapter = adapter
        self.app = app
        self.port_min = port_min
        self.port_max = port_max
        self.used_ports: Set[int] = set()
        self.workers: Dict[int, WorkerInfo] = {}

    def _alloc_port(self) -> Optional[int]:
        free = list(set(range(self.port_min, self.port_max + 1)) - self.used_ports)
        if not free:
            return None
        p = random.choice(free)
        self.used_ports.add(p)
        return p

    def _release_port(self, port: int) -> None:
        self.used_ports.discard(port)

    async def spawn(self) -> Optional[WorkerInfo]:
        port = self._alloc_port()
        if port is None:
            return None
        proc = await self.adapter.start_worker(self.app, port)
        w = WorkerInfo(proc, port)
        self.workers[w.pid] = w
        return w

    async def scale_to(self, n: int) -> None:
        # scale up
        while len(self.workers) < n:
            w = await self.spawn()
            if w is None:
                break
        # scale down
        while len(self.workers) > n:
            pid, w = self.workers.popitem()
            await w.terminate()
            self._release_port(w.port)

    def endpoints(self) -> List[str]:
        return [f"http://127.0.0.1:{w.port}" for w in self.workers.values() if w.process.returncode is None]
