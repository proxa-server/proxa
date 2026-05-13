from __future__ import annotations
import click, logging, anyio
from typing import Optional, Dict, Any
from .config import load_toml_config, merge_config, parse_config
from .logging_setup import setup_json_logging

LOG_LEVELS = {"error": logging.ERROR, "warning": logging.WARNING, "info": logging.INFO, "debug": logging.DEBUG}

def setup_logging(verbosity: int) -> None:
    setup_json_logging(debug=verbosity > 0)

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
@click.option("--gateway-host", type=str, default="127.0.0.1")
@click.option("--gateway-port", type=int, default=8080)
@click.option("--envoy-template", type=click.Path(exists=True, dir_okay=False))
@click.option("--envoy-config", type=click.Path(dir_okay=False))
@click.option("--envoy-admin-port", type=int, default=9901)
# autoscaling
@click.option("--autoscale/--no-autoscale", default=False, help="Activa autoscaling experimental")
@click.option("--as-policy", type=click.Choice(["cpu"]), default="cpu", help="Política de autoscaling")
@click.option("--as-target", type=float, default=0.65, help="Target CPU (0.0-1.0)")
@click.option("--as-window", type=float, default=30.0, help="Ventana (s)")
@click.option("--as-up-margin", type=float, default=0.10, help="Margen up")
@click.option("--as-down-margin", type=float, default=0.20, help="Margen down")
@click.option("--as-cooldown", type=float, default=20.0, help="Cooldown (s)")
@click.option("-v", "--verbose", count=True)
def run_cmd(
    config_path: Optional[str], app: Optional[str], server: str, workers: int, min_workers: int, max_workers: Optional[int],
    port_range: str, admin_host: str, admin_port: int, gateway_host: str, gateway_port: int,
    envoy_template: Optional[str], envoy_config: Optional[str], envoy_admin_port: int,
    autoscale: bool, as_policy: str, as_target: float, as_window: float, as_up_margin: float, as_down_margin: float, as_cooldown: float,
    verbose: int
) -> None:
    setup_logging(verbose)
    cfg_file = load_toml_config(config_path)
    pmin, pmax = [int(x) for x in port_range.split("-")]
    cli_cfg: Dict[str, Any] = {
        "app": app, "server": server,
        "workers": workers, "min_workers": min_workers, "max_workers": max_workers,
        "port_min": pmin, "port_max": pmax,
        "admin_host": admin_host, "admin_port": admin_port,
        "gateway_host": gateway_host, "gateway_port": gateway_port,
        "envoy_template": envoy_template, "envoy_config": envoy_config, "envoy_admin_port": envoy_admin_port,
        "autoscale": {
            "enabled": autoscale, "policy": as_policy, "target_util": as_target, "window_s": as_window,
            "up_margin": as_up_margin, "down_margin": as_down_margin, "cooldown_s": as_cooldown,
        },
    }
    from .types import ProxaConfig
    merged = merge_config(cfg_file, cli_cfg)
    cfg = parse_config(merged)
    anyio.run(_run, cfg)

async def _run(cfg):
    from .core import run_proxa
    await run_proxa(cfg)

def main() -> None:
    cli()

if __name__ == "__main__":
    main()
