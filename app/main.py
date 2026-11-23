"""Applied AI Hub container: the hub page and the Ask proxy on one origin.

Routes:
  GET  /                 the hub (site/index.html)
  GET  /config.js        settings the page reads at start-up (window.PETRA_CONFIG)
  POST /api/ask          {"prompt": "..."} -> {"text": "..."}
  GET  /api/me           who the server thinks you are; for checking sign-in after a deploy
  GET  /healthz          liveness / readiness probe
  GET  /api/docs         OpenAPI docs (behind sign-in like everything else)

Azure Container Apps built-in authentication (Entra ID) sits in front of every route.
"""
import json
import logging

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.auth import User, current_user
from app.routers import ask
from app.settings import get_settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

PAGE_CONFIG = {"askEndpoint": "/api/ask"}

app = FastAPI(title="Applied AI Hub", docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")
app.include_router(ask.router)


# Errors keep the {"error": "..."} shape the Function version returned.
@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    return JSONResponse({"error": exc.detail}, status_code=exc.status_code, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse({"error": 'Send JSON: {"prompt": "..."}'}, status_code=400)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    path = request.url.path
    if path.startswith("/api/") or path in ("/", "/index.html", "/config.js"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/healthz", include_in_schema=False)
async def healthz() -> PlainTextResponse:
    return PlainTextResponse("ok")


@app.get("/config.js", include_in_schema=False)
async def config_js() -> Response:
    body = f"window.PETRA_CONFIG = {json.dumps(PAGE_CONFIG)};\n"
    return Response(body, media_type="application/javascript")


@app.get("/api/me")
async def me(user: User = Depends(current_user)) -> dict:
    return {"name": user.name, "id": user.id, "tenant": user.tenant,
            "roles": sorted(user.roles), "claims_received": user.has_claims}


# Last, so the routes above win. html=True serves index.html at "/".
app.mount("/", StaticFiles(directory=get_settings().site_dir, html=True), name="site")
