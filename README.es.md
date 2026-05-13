Autoscaler y orquestador para ASGI/WSGI con integración de Envoy y admin web.

## Características
- Arranque y gestión de *workers* (Uvicorn / Hypercorn / Granian)
- Métricas (CPU, RSS) con psutil
- Admin web (Starlette + Jinja) con panel de estado y escalado manual (en siguiente iteración)
- Export de métricas Prometheus
- Integración con Envoy: render dinámico de endpoints y reinicio simple

## Uso rápido (local)
```bash
pip install -e .[uvicorn]
proxa run --app examples.starlette_app:app --server uvicorn --port-range 8100-8190 \
  --admin-port 9000 --envoy-template ./envoy_template.yaml --envoy-config /tmp/envoy.yaml