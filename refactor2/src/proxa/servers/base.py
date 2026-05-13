from __future__ import annotations
from abc import ABC, abstractmethod
import anyio

class ServerAdapter(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    async def start_worker(self, app: str, port: int) -> anyio.abc.Process: ...
