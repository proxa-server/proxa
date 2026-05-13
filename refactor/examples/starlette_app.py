from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

async def homepage(request):
    return JSONResponse({"ok": True})

app = Starlette(routes=[Route("/", homepage)])
