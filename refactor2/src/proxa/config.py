from __future__ import annotations
import logging, os
from typing import Dict, Any, Optional
from pydantic import ValidationError
from .types import ProxaConfig

logger = logging.getLogger(__name__)

try:
    import tomllib  # py311+
except Exception:
    import tomli as tomllib  # type: ignore

def load_toml_config(path: Optional[str]) -> Dict[str, Any]:
    if not path:
        return {}
    if not os.path.exists(path):
        raise FileNotFoundError(f"No se encontró el archivo de configuración: {path}")
    with open(path, "rb") as f:
        return tomllib.load(f)

def merge_config(file_cfg: Dict[str, Any], cli_cfg: Dict[str, Any]) -> Dict[str, Any]:
    merged = file_cfg.copy()
    for k, v in cli_cfg.items():
        if v is not None:
            merged[k] = v
    return merged

def parse_config(data: Dict[str, Any]) -> ProxaConfig:
    try:
        return ProxaConfig(**data)
    except ValidationError as e:
        logger.error("Error de validación en configuración: %s", e)
        raise
