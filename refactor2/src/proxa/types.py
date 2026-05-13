from __future__ import annotations
from typing import List, Optional, Literal
from pydantic import BaseModel, Field

class AutoScaleConfig(BaseModel):
    enabled: bool = False
    policy: Literal["cpu"] = "cpu"
    target_util: float = 0.65
    window_s: float = 30.0
    up_margin: float = 0.10
    down_margin: float = 0.20
    cooldown_s: float = 20.0

class ProxaConfig(BaseModel):
    app: str
    server: Literal["uvicorn","hypercorn","granian"] = "uvicorn"

    workers: int = 2
    min_workers: int = 1
    max_workers: Optional[int] = None

    port_min: int = 8100
    port_max: int = 8190

    admin_host: str = "127.0.0.1"
    admin_port: int = 9000

    gateway_host: str = "127.0.0.1"
    gateway_port: int = 8080

    envoy_template: Optional[str] = None
    envoy_config: Optional[str] = None
    envoy_admin_port: int = 9901

    metrics_interval_s: float = 2.0
    max_cpu: float = 80.0
    max_mem: float = 80.0

    autoscale: AutoScaleConfig = Field(default_factory=AutoScaleConfig)

class WorkerInfoModel(BaseModel):
    pid: int
    port: int
    cpu_percent: float = 0.0
    memory_mb: float = 0.0
    started_ts: float

class HealthResponse(BaseModel):
    status: str = "ok"
    total_workers: int
    active_workers: int

class ScaleRequest(BaseModel):
    target_workers: int = Field(ge=0)

class ErrorResponse(BaseModel):
    error: str
