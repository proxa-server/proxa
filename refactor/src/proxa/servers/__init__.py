from .base import ServerAdapter
from .uvicorn import UvicornAdapter
from .hypercorn import HypercornAdapter
from .granian import GranianAdapter

def get_server_adapter(name: str) -> ServerAdapter:
    n = name.lower()
    if n == "uvicorn":
        return UvicornAdapter()
    if n == "hypercorn":
        return HypercornAdapter()
    if n == "granian":
        return GranianAdapter()
    raise ValueError(f"Servidor no soportado: {name}")
