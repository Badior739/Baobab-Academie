import io
import os
import urllib.parse

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response

import server


class VercelRequestHandler(server.Handler):
    def __init__(self, command, path, headers, body, client_ip="unknown"):
        self.command = command
        self.path = path
        self.headers = headers
        self.client_address = (client_ip or "unknown", 0)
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


def deployment_config_errors(environ=None):
    environ = os.environ if environ is None else environ
    errors = []
    placeholders = ("YOUR_", "PROJECT_REF", "DB_PASSWORD", "POOLER_HOST")

    database_url = environ.get("DATABASE_URL", "").strip()
    if not database_url:
        errors.append("DATABASE_URL")
    elif any(placeholder in database_url.upper() for placeholder in placeholders):
        errors.append("DATABASE_URL")
    else:
        try:
            database = urllib.parse.urlsplit(database_url)
            if (
                database.scheme not in ("postgres", "postgresql")
                or not database.hostname
                or not database.username
            ):
                errors.append("DATABASE_URL")
        except ValueError:
            errors.append("DATABASE_URL")

    return list(dict.fromkeys(errors))


def missing_configuration(path):
    if not path.startswith(("/api/", "/media/")):
        return []
    missing = deployment_config_errors()
    if path == "/api/upload" or path.startswith("/media/"):
        missing.extend(name for name in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")
                       if not os.environ.get(name))
    return list(dict.fromkeys(missing))


@app.api_route("/", methods=["GET", "HEAD", "POST", "PUT", "DELETE"])
@app.api_route("/{path:path}", methods=["GET", "HEAD", "POST", "PUT", "DELETE"])
async def dispatch(request: Request):
    config_errors = deployment_config_errors()
    if config_errors:
        return Response(
            content=("Deployment configuration is invalid: " + ", ".join(config_errors)).encode(),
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
    forwarded_for = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    client_ip = forwarded_for or (request.client.host if request.client else "unknown")
    handler = VercelRequestHandler(
        request.method,
        str(request.url),
        request.headers,
        body,
        client_ip=client_ip,
    )

    def process():
        try:
            handler.handle_any()
        finally:
            server.close_db()

    await run_in_threadpool(process)
    response = Response(
        content=handler.wfile.getvalue(),
        status_code=handler.status,
    )
    for k, v in handler.response_headers:
        response.headers.append(k, v)
    return response
