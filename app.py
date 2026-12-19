import io
import os
import urllib.parse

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


def deployment_config_errors(environ=None):
    environ = os.environ if environ is None else environ
    errors = []
    placeholders = ("YOUR_", "PROJECT_REF", "DB_PASSWORD", "POOLER_HOST")
    required = ("DATABASE_URL", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")
    for name in required:
        value = environ.get(name, "").strip()
        if not value:
            errors.append(name)
        elif any(placeholder in value.upper() for placeholder in placeholders):
            errors.append(name)

    database_url = environ.get("DATABASE_URL", "").strip()
    if database_url and "DATABASE_URL" not in errors:
        try:
            database = urllib.parse.urlsplit(database_url)
            sslmodes = dict(urllib.parse.parse_qsl(database.query)).get("sslmode")
            if (
                database.scheme not in ("postgres", "postgresql")
                or not database.hostname
                or not database.hostname.endswith(".pooler.supabase.com")
                or database.port != 6543
                or not database.username
                or not database.password
            ):
                errors.append("DATABASE_URL")
            elif sslmodes not in ("require", "verify-ca", "verify-full"):
                errors.append("DATABASE_URL")
        except ValueError:
            errors.append("DATABASE_URL")

    supabase_url = environ.get("SUPABASE_URL", "").strip()
    if supabase_url and "SUPABASE_URL" not in errors:
        try:
            supabase = urllib.parse.urlsplit(supabase_url)
            if supabase.scheme != "https" or not supabase.hostname:
                errors.append("SUPABASE_URL")
        except ValueError:
            errors.append("SUPABASE_URL")

    return list(dict.fromkeys(errors))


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
