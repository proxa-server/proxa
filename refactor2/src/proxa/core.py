from __future__ import annotations
import anyio, logging
from .types import ProxaConfig
from .servers import get_server_adapter
from .worker_manager import WorkerManager
from .metrics import Metrics
from .envoy import EnvoyManager
from .envoy_client import EnvoyClient
from .admin import build_app
from .scaling.policies import CpuAutoPolicy
from .logging_setup import setup_json_logging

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
            logger.info("Envoy config OK: %s", out.splitlines()[-1] if out else "ok")
            envoy_proc = await envoy_mgr.run_envoy()

    gateway_url = f"http://{config.gateway_host}:{config.gateway_port}"
    envoy_client = EnvoyClient(host="127.0.0.1", port=config.envoy_admin_port)

    policy = None
    if config.autoscale.enabled and config.autoscale.policy == "cpu":
        policy = CpuAutoPolicy(
            target=config.autoscale.target_util,
            up_margin=config.autoscale.up_margin,
            down_margin=config.autoscale.down_margin,
            cooldown_s=config.autoscale.cooldown_s,
            window_s=config.autoscale.window_s,
            sample_every_s=config.metrics_interval_s,
        )

    admin_asgi = build_app(
        workers=wm.workers,
        gateway_url=gateway_url,
        envoy_admin_port=config.envoy_admin_port,
        envoy_client=envoy_client,
        scaler=wm,
        config_obj=config,
    )

    async def refresh_loop():
        nonlocal envoy_proc, policy
        while True:
            # Envoy update
            if envoy_mgr:
                content = envoy_mgr.render(wm.endpoints())
                if envoy_mgr.write_if_changed(content):
                    ok, out = await envoy_mgr.validate_config()
                    if not ok:
                        logger.error("Envoy config inválida (reload):\n%s", out.strip())
                    else:
                        if envoy_proc:
                            envoy_proc.terminate()
                            with anyio.move_on_after(3):
                                await envoy_proc.aclose()
                        envoy_proc = await envoy_mgr.run_envoy()

            # Watchdog: relanzar si murió
            if envoy_mgr and envoy_proc and envoy_proc.returncode is not None:
                logger.error("Envoy salió con código %s — reintentando...", envoy_proc.returncode)
                ok, out = await envoy_mgr.validate_config()
                if ok:
                    envoy_proc = await envoy_mgr.run_envoy()

            # Clean dead workers
            dead = [pid for pid, w in wm.workers.items() if w.process.returncode is not None]
            for pid in dead:
                wm.workers.pop(pid, None)

            # Autoscaling
            if policy and config.autoscale.enabled:
                cpu_samples = [max(0.0, min(1.0, (w.cpu_percent or 0.0) / 100.0)) for w in wm.workers.values()]
                policy.push_samples(cpu_samples)
                dec = policy.maybe_scale(len(wm.workers), config.min_workers, config.max_workers)
                if dec:
                    logger.info("autoscale: %s -> target=%d", dec.reason, dec.target)
                    await wm.scale_to(dec.target)

            await anyio.sleep(1)

    async def serve_admin():
        try:
            import uvicorn
            server = uvicorn.Server(uvicorn.Config(admin_asgi, host=config.admin_host, port=config.admin_port, loop="asyncio", log_level="info"))
            await server.serve()
        except Exception as e:
            logger.error("Fallo al iniciar admin en %s:%s -> %s", config.admin_host, config.admin_port, e)
            await anyio.sleep_forever()

    async with anyio.create_task_group() as tg:
        tg.start_soon(metrics.loop_collect, wm.workers, config.metrics_interval_s)
        tg.start_soon(refresh_loop)
        tg.start_soon(serve_admin)
