import io
import os

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response

import server


class VercelRequestHandler(server.Handler):
    def __init__(self, command, path, headers, body):
        self.command = command
        self.path = path
        self.headers = headers
        self.rfile = io.BytesIO(body)
        self.wfile = io.BytesIO()
        self.status = 200
        self.response_headers = []

    def send_response(self, code, message=None):
        self.status = code

    def send_header(self, keyword, value):
        self.response_headers.append((keyword, value))

    def end_headers(self):
        pass


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


def missing_configuration(path):
    missing = []
    if path.startswith("/api/") and not os.environ.get("DATABASE_URL"):
        missing.append("DATABASE_URL")
    if path == "/api/upload" or path.startswith("/media/"):
        missing.extend(name for name in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")
                       if not os.environ.get(name))
    return missing


@app.api_route("/", methods=["GET", "HEAD", "POST", "PUT", "DELETE"])
@app.api_route("/{path:path}", methods=["GET", "HEAD", "POST", "PUT", "DELETE"])
async def dispatch(request: Request):
    missing = missing_configuration(request.url.path)
    if missing:
        return Response(
            content=b"Deployment configuration is incomplete.",
            status_code=503,
            media_type="text/plain",
        )
    try:
        content_length = int(request.headers.get("content-length", "0"))
    except ValueError:
        content_length = 0
    if content_length > 2_000_000 and request.url.path != "/api/upload":
        return Response(content=b"Request body is too large.", status_code=413)
    if request.url.path == "/api/upload" and content_length:
        return Response(content=b"Upload files directly to Supabase Storage.", status_code=413)
    body = await request.body()
    handler = VercelRequestHandler(
        request.method,
        str(request.url),
        request.headers,
        body,
    )

    def process():
        try:
            handler.handle_any()
        finally:
            server.close_db()

    await run_in_threadpool(process)
    return Response(
        content=handler.wfile.getvalue(),
        status_code=handler.status,
        headers=dict(handler.response_headers),
    )
