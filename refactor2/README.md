# Proxa 0.3.0 (Bundle)

- Control-plane ASGI/WSGI con:
  - Envoy integration (render YAML + validate + watchdog)
  - Admin web (dashboard + Envoy inspector + autoscaling controls)
  - Autoscaling CPU (ventana + cooldown), configurable por CLI/Admin
  - Logging JSON
  - Métricas Prometheus

## Quickstart
```bash
pip install -e .
proxa run   --app examples.starlette_app:app   --server uvicorn   --port-range 8100-8190   --workers 2   --admin-port 9000   --envoy-template ./envoy_template.yaml   --envoy-config /tmp/envoy.yaml   --autoscale --as-target 0.70 --as-window 45 --as-cooldown 30 -v
```

Admin: http://127.0.0.1:9000  
Gateway (Envoy): http://127.0.0.1:8080  
Envoy Admin: http://127.0.0.1:9901
