from __future__ import annotations
import click, logging, anyio
from typing import Optional, Dict, Any
from .config import load_toml_config, merge_config, parse_config

LOG_LEVELS = {
    "error": logging.ERROR,
    "warning": logging.WARNING,
    "info": logging.INFO,
    "debug": logging.DEBUG,
}

def setup_logging(verbosity: int) -> None:
    level = logging.INFO if verbosity == 0 else logging.DEBUG
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

@click.group()
def cli() -> None:
    "Proxa CLI"

@cli.command("run")
@click.option("--config", "config_path", type=click.Path(exists=True, dir_okay=False), help="Archivo TOML opcional.")
@click.option("--app", type=str, help="ASGI app en formato 'module:app'")
@click.option("--server", type=click.Choice(["uvicorn","hypercorn","granian"]), default="uvicorn")
@click.option("--workers", type=int, default=2)
@click.option("--min-workers", type=int, default=1)
@click.option("--max-workers", type=int)
@click.option("--port-range", type=str, default="8100-8190", help="Rango de puertos para workers, ej: 8100-8190")
@click.option("--admin-host", type=str, default="127.0.0.1")
@click.option("--admin-port", type=int, default=9000)
@click.option("--envoy-template", type=click.Path(exists=True, dir_okay=False))
@click.option("--envoy-config", type=click.Path(dir_okay=False))
@click.option("--envoy-admin-port", type=int, default=9901)
@click.option("-v", "--verbose", count=True)
@click.option("--gateway-host", type=str, default="127.0.0.1")
@click.option("--gateway-port", type=int, default=8080)
def run_cmd(config_path: Optional[str], app: Optional[str], server: str, workers: int, min_workers: int, max_workers: Optional[int],
            port_range: str, admin_host: str, admin_port: int, envoy_template: Optional[str], envoy_config: Optional[str], 
            envoy_admin_port: int, verbose: int, gateway_host: str, gateway_port: int,) -> None:
    setup_logging(verbose)
    cfg_file = load_toml_config(config_path)
    pmin, pmax = [int(x) for x in port_range.split("-")]
    cli_cfg: Dict[str, Any] = {
        "app": app,
        "server": server,
        "workers": workers,
        "min_workers": min_workers,
        "max_workers": max_workers,
        "port_min": pmin,
        "port_max": pmax,
        "admin_host": admin_host,
        "admin_port": admin_port,
        "gateway_host": gateway_host,
        "gateway_port": gateway_port,
        "envoy_template": envoy_template,
        "envoy_config": envoy_config,
        "envoy_admin_port": envoy_admin_port,
    }
    merged = merge_config(cfg_file, cli_cfg)
    from .types import ProxaConfig
    cfg = parse_config(merged)
    anyio.run(_run, cfg)

async def _run(cfg):
    from .core import run_proxa
    await run_proxa(cfg)

def main() -> None:
    cli()

if __name__ == "__main__":
    main()
