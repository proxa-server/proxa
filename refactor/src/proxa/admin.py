from __future__ import annotations
import time
from typing import Dict, Optional
from pathlib import Path
from starlette.applications import Starlette
from starlette.responses import JSONResponse, HTMLResponse, Response
from starlette.routing import Route
from starlette.templating import Jinja2Templates
from starlette.requests import Request
from prometheus_client import CollectorRegistry, generate_latest, CONTENT_TYPE_LATEST
from prometheus_client import Gauge

from .process import WorkerInfo

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

def build_app(
    workers: Dict[int, WorkerInfo],
    gateway_url: Optional[str] = None,
    envoy_admin_port: int = 9901,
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

    return Starlette(
        routes=[
            Route("/", index),
            Route("/health", health),
            Route("/metrics", metrics),
            Route("/cluster", cluster),   # 👈 nuevo
        ]
    )
