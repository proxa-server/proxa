from __future__ import annotations
import anyio, logging
from .types import ProxaConfig
from .servers import get_server_adapter
from .worker_manager import WorkerManager
from .metrics import Metrics
from .envoy import EnvoyManager
from .admin import build_app

logger = logging.getLogger(__name__)

async def run_proxa(config: ProxaConfig) -> None:
    adapter = get_server_adapter(config.server)
    wm = WorkerManager(adapter, config.app, config.port_min, config.port_max)
    metrics = Metrics()

    await wm.scale_to(max(config.min_workers, config.workers))

    envoy_mgr = None
    envoy_proc = None
    if config.envoy_template and config.envoy_config:
        envoy_mgr = EnvoyManager(config.envoy_template, config.envoy_config, admin_port=config.envoy_admin_port)
        content = envoy_mgr.render(wm.endpoints())
        envoy_mgr.write_if_changed(content)

        ok, out = await envoy_mgr.validate_config()
        if not ok:
            logger.error("Envoy config inválida:\n%s", out.strip())
        else:
            logger.info("Envoy config OK:\n%s", out.strip())
            envoy_proc = await envoy_mgr.run_envoy()

    gateway_url = f"http://{config.gateway_host}:{config.gateway_port}"
    admin_asgi = build_app(
        workers=wm.workers,
        gateway_url=gateway_url,
        envoy_admin_port=config.envoy_admin_port,
    )

    async def refresh_loop():
        nonlocal envoy_proc
        while True:
            # 1) refrescar config de Envoy si cambian endpoints
            if envoy_mgr:
                content = envoy_mgr.render(wm.endpoints())
                if envoy_mgr.write_if_changed(content):
                    ok, out = await envoy_mgr.validate_config()
                    if not ok:
                        logger.error("Envoy config inválida:\n%s", out.strip())
                    else:
                        logger.info("Envoy config OK (reload)")
                        # reinicia (naive) con nueva config
                        if envoy_proc:
                            envoy_proc.terminate()
                            with anyio.move_on_after(3):
                                await envoy_proc.aclose()
                        envoy_proc = await envoy_mgr.run_envoy()

            # 2) watchdog: si Envoy murió, intenta relanzar
            if envoy_mgr and envoy_proc and envoy_proc.returncode is not None:
                logger.error("Envoy salió con código %s — reintentando...", envoy_proc.returncode)
                ok, out = await envoy_mgr.validate_config()
                if ok:
                    envoy_proc = await envoy_mgr.run_envoy()
                else:
                    logger.error("Sigue inválido el YAML de Envoy:\n%s", out.strip())

            # 3) limpiar workers muertos
            dead = [pid for pid, w in wm.workers.items() if w.process.returncode is not None]
            for pid in dead:
                wm.workers.pop(pid, None)

            await anyio.sleep(1)

    async with anyio.create_task_group() as tg:
        tg.start_soon(metrics.loop_collect, wm.workers, config.metrics_interval_s)
        tg.start_soon(refresh_loop)
        tg.start_soon(serve_admin)
