try:
    from fastapi import FastAPI
except Exception:
    raise SystemExit("Instala fastapi para ejecutar este ejemplo: pip install fastapi uvicorn")
app = FastAPI()

@app.get("/")
def root():
    return {"ok": True}
