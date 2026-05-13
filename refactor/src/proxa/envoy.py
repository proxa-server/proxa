from __future__ import annotations
import os, shutil, anyio, yaml, hashlib, logging
from typing import List, Optional, Tuple

log = logging.getLogger(__name__)

class EnvoyManager:
    def __init__(self, template_path: str, config_path: str, admin_port: int = 9901) -> None:
        self.template_path = template_path
        self.config_path = config_path
        self.admin_port = admin_port
        self._last_hash = ""
        self._envoy_bin = shutil.which("envoy") or "/opt/homebrew/bin/envoy"  # macOS brew fallback

    def render(self, endpoints: List[str]) -> str:
        with open(self.template_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        # Rellena endpoints del primer cluster
        clusters = data.get("static_resources", {}).get("clusters", [])
        if clusters:
            la = clusters[0].setdefault("load_assignment", {"cluster_name": clusters[0].get("name", "proxa_cluster")})
            la["endpoints"] = [{
                "lb_endpoints": [
                    {"endpoint": {"address": {"socket_address": {
                        "address": ep.split('://', 1)[1].rsplit(':', 1)[0],
                        "port_value": int(ep.rsplit(':', 1)[1]),
                    }}}}
                    for ep in endpoints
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

    async def validate_config(self, cfg: Optional[str] = None) -> Tuple[bool, str]:
        """Ejecuta 'envoy --mode validate -c <cfg>' y devuelve (ok, logs)."""
        if not self._envoy_bin or not os.path.exists(self._envoy_bin):
            return False, "No se encontró binario de Envoy (ajusta PATH o instala con brew apt etc.)"
        cfg = cfg or self.config_path
        proc = await anyio.open_process([self._envoy_bin, "--mode", "validate", "-c", cfg],
                                        stdout=anyio.subprocess.PIPE, stderr=anyio.subprocess.STDOUT)
        out = (await proc.communicate())[0].decode("utf-8", "replace")
        ok = proc.returncode == 0
        return ok, out

    async def run_envoy(self, config_path: Optional[str] = None) -> anyio.abc.Process:
        """Lanza Envoy y devuelve el proceso; logs por stderr/stdout se heredan."""
        cfg = config_path or self.config_path
        if not self._envoy_bin or not os.path.exists(self._envoy_bin):
            raise FileNotFoundError("Binario 'envoy' no encontrado. Ajusta PATH o instala Envoy.")
        log.info("Lanzando Envoy con config %s", cfg)
        return await anyio.open_process([self._envoy_bin, "-c", cfg, "--log-level", "info"])
