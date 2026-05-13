from __future__ import annotations
from typing import Any, Dict
import httpx

class EnvoyClient:
    def __init__(self, host: str = "127.0.0.1", port: int = 9901, timeout_s: float = 3.0) -> None:
        self.base = f"http://{host}:{port}"
        self.timeout = timeout_s

    async def _get_json(self, path: str) -> Dict[str, Any]:
        url = f"{self.base}{path}"
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            r = await client.get(url)
            r.raise_for_status()
            try:
                return r.json()
            except Exception:
                return {"raw": r.text}

    async def server_info(self) -> Dict[str, Any]:
        return await self._get_json("/server_info")

    async def stats(self) -> Dict[str, Any]:
        return await self._get_json("/stats?format=json")

    async def clusters(self) -> Dict[str, Any]:
        return await self._get_json("/clusters")

    async def listeners(self) -> Dict[str, Any]:
        return await self._get_json("/listeners?format=json")

    async def config_dump(self) -> Dict[str, Any]:
        return await self._get_json("/config_dump")
