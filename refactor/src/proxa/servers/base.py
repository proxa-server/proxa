from __future__ import annotations
from abc import ABC, abstractmethod
import anyio
from typing import Sequence

class ServerAdapter(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    async def start_worker(self, app: str, port: int) -> anyio.abc.Process: ...

    def base_command(self, args: Sequence[str]) -> list[str]:
        return list(args)
