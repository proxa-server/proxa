from __future__ import annotations
import os, shutil, anyio, yaml, hashlib, logging
from typing import List, Optional, Tuple
import anyio
log = logging.getLogger(__name__)

class EnvoyManager:
    def __init__(self, template_path: str, config_path: str, admin_port: int = 9901) -> None:
        self.template_path = template_path
        self.config_path = config_path
        self.admin_port = admin_port
        self._last_hash = ""
        self._envoy_bin = shutil.which("envoy") or "/opt/homebrew/bin/envoy"

    def render(self, endpoints: List[str]) -> str:
        with open(self.template_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        clusters = data.get("static_resources", {}).get("clusters", [])
        if clusters:
            la = clusters[0].setdefault("load_assignment", {"cluster_name": clusters[0].get("name","proxa_cluster")})
            la["endpoints"] = [{
                "lb_endpoints": [
                    {"endpoint": {"address": {"socket_address": {
                        "address": ep.split('://',1)[1].rsplit(':',1)[0],
                        "port_value": int(ep.rsplit(':',1)[1]),
                    }}}} for ep in endpoints
                ]
            }]
        return yaml.safe_dump(data, sort_keys=False)

    def write_if_changed(self, content: str) -> bool:
        h = hashlib.sha256(content.encode("utf-8")).hexdigest()
        if h == self._last_hash and os.path.exists(self.config_path):
            return False
        with open(self.config_path, "w", encoding="utf-8") as f:
            f.write(content)
        self._last_hash = h
        return True

    async def validate_config(self) -> tuple[bool, str]:
        result = await anyio.run_process(
            [self.envoy_path, '--mode', 'validate', '-c', self.config_path],
            check=False,
            capture_output=True,
        )
        out_bytes = (result.stdout or b'') + (result.stderr or b'')
        return (result.returncode == 0), (out_bytes.decode(errors='replace') or '(no output)')

    async def run_envoy(self, config_path: Optional[str] = None) -> anyio.abc.Process:
        cfg = config_path or self.config_path
        if not self._envoy_bin or not os.path.exists(self._envoy_bin):
            raise FileNotFoundError("Binario 'envoy' no encontrado.")
        log.info("Lanzando Envoy con config %s", cfg)
        return await anyio.open_process([self._envoy_bin, "-c", cfg, "--log-level", "info"])
