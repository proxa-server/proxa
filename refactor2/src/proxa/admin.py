from __future__ import annotations
import time
from typing import Dict, Optional
from pathlib import Path
from starlette.applications import Starlette
from starlette.responses import JSONResponse, HTMLResponse, Response, RedirectResponse
from starlette.routing import Route
from starlette.templating import Jinja2Templates
from starlette.requests import Request
from prometheus_client import CollectorRegistry, generate_latest, CONTENT_TYPE_LATEST, Gauge

from .process import WorkerInfo
from .envoy_client import EnvoyClient
from .worker_manager import WorkerManager
from .types import ProxaConfig

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

def build_app(
    workers: Dict[int, WorkerInfo],
    gateway_url: Optional[str] = None,
    envoy_admin_port: int = 9901,
    envoy_client: Optional[EnvoyClient] = None,
    scaler: Optional[WorkerManager] = None,
    config_obj: Optional[ProxaConfig] = None,
) -> Starlette:
    registry = CollectorRegistry()
    g_workers = Gauge("proxa_workers", "Workers activos", registry=registry)
    g_cpu = Gauge("proxa_worker_cpu_percent", "CPU% por PID", ["pid"], registry=registry)
    g_mem = Gauge("proxa_worker_rss_mb", "RSS MB por PID", ["pid"], registry=registry)

    async def index(request: Request) -> HTMLResponse:
        ws = [w for w in workers.values() if w.process.returncode is None]
        return templates.TemplateResponse(
            "dashboard.html",
            {
                "request": request,
                "workers": ws,
                "ts": time.time(),
                "gateway_url": gateway_url,
                "envoy_admin_url": f"http://127.0.0.1:{envoy_admin_port}",
            },
        )

    async def health(request: Request) -> JSONResponse:
        ws = [w for w in workers.values() if w.process.returncode is None]
        return JSONResponse({"status": "ok", "total_workers": len(workers), "active_workers": len(ws)})

    async def metrics(request: Request) -> Response:
        ws = [w for w in workers.values() if w.process.returncode is None]
        g_workers.set(len(ws))
        for w in ws:
            g_cpu.labels(pid=str(w.pid)).set(w.cpu_percent)
            g_mem.labels(pid=str(w.pid)).set(w.memory_mb)
        output = generate_latest(registry)
        return Response(content=output, media_type=CONTENT_TYPE_LATEST)

    async def cluster(request: Request) -> JSONResponse:
        eps = [f"http://127.0.0.1:{w.port}" for w in workers.values() if w.process.returncode is None]
        return JSONResponse({"gateway": gateway_url, "endpoints": eps})

    # Envoy JSON endpoints
    async def envoy_server_info(request: Request) -> JSONResponse:
        data = await envoy_client.server_info() if envoy_client else {"error": "no client"}
        return JSONResponse(data)

    async def envoy_stats(request: Request) -> JSONResponse:
        data = await envoy_client.stats() if envoy_client else {"error": "no client"}
        return JSONResponse(data)

    async def envoy_clusters(request: Request) -> JSONResponse:
        data = await envoy_client.clusters() if envoy_client else {"error": "no client"}
        return JSONResponse(data)

    async def envoy_listeners(request: Request) -> JSONResponse:
        data = await envoy_client.listeners() if envoy_client else {"error": "no client"}
        return JSONResponse(data)

    async def envoy_config_dump(request: Request) -> JSONResponse:
        data = await envoy_client.config_dump() if envoy_client else {"error": "no client"}
        return JSONResponse(data)

    # Scale & drain
    async def scale(request: Request) -> Response:
        if not scaler:
            return JSONResponse({"error": "no scaler"}, status_code=400)
        form = await request.form()
        try:
            target = int(form.get("target", ""))
        except Exception:
            return JSONResponse({"error": "invalid target"}, status_code=400)
        await scaler.scale_to(target)
        return RedirectResponse(url="/", status_code=303)

    async def drain(request: Request) -> Response:
        if not scaler:
            return JSONResponse({"error": "no scaler"}, status_code=400)
        form = await request.form()
        pid = int(form.get("pid", "0"))
        w = workers.get(pid)
        if not w:
            return JSONResponse({"error": "unknown pid"}, status_code=404)
        await w.terminate()
        workers.pop(pid, None)
        return RedirectResponse(url="/", status_code=303)

    # Autoscaling controls
    async def autoscale_info(request: Request) -> JSONResponse:
        if not config_obj:
            return JSONResponse({"error": "no config"}, status_code=500)
        return JSONResponse({"autoscale": config_obj.autoscale.model_dump()})

    async def autoscale_set(request: Request):
        if not config_obj:
            return JSONResponse({"error": "no config"}, status_code=500)
        form = await request.form()
        enabled = form.get("enabled")
        if enabled is not None:
            config_obj.autoscale.enabled = enabled.lower() in ("1","true","on","yes")
        for fld in ("target_util","window_s","up_margin","down_margin","cooldown_s"):
            if fld in form:
                try:
                    setattr(config_obj.autoscale, fld, float(form[fld]))
                except Exception:
                    pass
        return RedirectResponse("/", status_code=303)

    return Starlette(
        routes=[
            Route("/", index),
            Route("/health", health),
            Route("/metrics", metrics),
            Route("/cluster", cluster),
            Route("/envoy/server_info", envoy_server_info),
            Route("/envoy/stats", envoy_stats),
            Route("/envoy/clusters", envoy_clusters),
            Route("/envoy/listeners", envoy_listeners),
            Route("/envoy/config_dump", envoy_config_dump),
            Route("/scale", scale, methods=["POST"]),
            Route("/drain", drain, methods=["POST"]),
            Route("/autoscale/info", autoscale_info),
            Route("/autoscale/set", autoscale_set, methods=["POST"]),
        ]
    )
