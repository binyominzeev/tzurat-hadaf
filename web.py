"""Pocket ID authentication and per-browser editor instances."""

import asyncio
import hashlib
import importlib.util
import logging
import os
import secrets
import shutil
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

import httpx2
from authlib.integrations.base_client import OAuthError
from authlib.integrations.starlette_client import OAuth
from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse
from joserfc.errors import JoseError
from nicegui import app, ui
from nicegui.storage import Storage
from starlette.middleware.sessions import SessionMiddleware

DATA = ROOT / ".data"
LOG = logging.getLogger(__name__)
workspaces = {}


def account_path(issuer: str, subject: str) -> Path:
    key = hashlib.sha256(f"{issuer}\0{subject}".encode()).hexdigest()
    return DATA / "users" / key


def guest_path(session_id: str) -> Path:
    return DATA / "guests" / hashlib.sha256(session_id.encode()).hexdigest()


def storage_secret() -> str:
    DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    if DATA.stat().st_mode & 0o077:
        raise PermissionError(f"A {DATA} könyvtár csak a szerver felhasználója számára legyen hozzáférhető.")
    supplied = os.environ.get("STORAGE_SECRET")
    if supplied:
        if len(supplied) < 32:
            raise ValueError("A STORAGE_SECRET legalább 32 karakter legyen.")
        return supplied
    path = DATA / "session.secret"
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        secret = path.read_text(encoding="ascii").strip()
        if len(secret) < 32:
            raise ValueError("A munkamenet aláíró kulcsa érvénytelen.")
        return secret
    secret = secrets.token_urlsafe(48)
    with os.fdopen(fd, "w", encoding="ascii") as file:
        file.write(secret)
    return secret


def auth_settings() -> tuple:
    issuer = os.environ.get("OIDC_ISSUER", "https://auth.binjomin.hu").rstrip("/")
    client_id = os.environ.get("OIDC_CLIENT_ID", "")
    client_secret = os.environ.get("OIDC_CLIENT_SECRET", "")
    redirect_uri = os.environ.get("OIDC_REDIRECT_URI", "")
    if any((client_id, client_secret, redirect_uri)) and not all((client_id, client_secret, redirect_uri)):
        raise ValueError("Az OIDC_CLIENT_ID, OIDC_CLIENT_SECRET és OIDC_REDIRECT_URI együtt állítandó be.")
    if client_id:
        parsed_issuer = urlparse(issuer)
        parsed_redirect = urlparse(redirect_uri)
        if (parsed_issuer.scheme != "https" or not parsed_issuer.netloc or parsed_issuer.username
                or parsed_issuer.query or parsed_issuer.fragment):
            raise ValueError("Az OIDC_ISSUER érvényes HTTPS URL legyen.")
        if (parsed_redirect.scheme not in ("http", "https") or not parsed_redirect.netloc
                or parsed_redirect.username
                or parsed_redirect.path != "/" or parsed_redirect.query or parsed_redirect.fragment
                or (parsed_redirect.scheme == "http" and parsed_redirect.hostname not in ("localhost", "127.0.0.1"))):
            raise ValueError("Az OIDC_REDIRECT_URI a kezdőoldal pontos HTTPS URL-je legyen, záró / jellel.")
    return issuer, client_id, client_secret, redirect_uri


def server_port() -> int:
    value = os.environ.get("PORT", "8080")
    try:
        port = int(value)
    except ValueError as error:
        raise ValueError("A PORT 1 és 65535 közötti egész szám legyen.") from error
    if not 1 <= port <= 65535:
        raise ValueError("A PORT 1 és 65535 közötti egész szám legyen.")
    return port


def main() -> None:
    port = server_port()
    issuer, client_id, client_secret, redirect_uri = auth_settings()
    secret = storage_secret()
    if "NICEGUI_STORAGE_PATH" not in os.environ:
        Storage.path = DATA / "sessions"
    app.add_middleware(SessionMiddleware, secret_key=secret, max_age=30 * 24 * 3600,
                       same_site="lax", https_only=redirect_uri.startswith("https://"))
    oauth = OAuth()
    if client_id:
        oauth.register(
            name="pocket",
            client_id=client_id,
            client_secret=client_secret,
            server_metadata_url=f"{issuer}/.well-known/openid-configuration",
            client_kwargs={"scope": "openid profile email", "code_challenge_method": "S256"},
        )

    @app.get("/auth/login")
    async def login(request: Request):
        if not client_id:
            raise HTTPException(503, "A Pocket ID nincs beállítva.")
        try:
            metadata = await oauth.pocket.load_server_metadata()
            if metadata.get("issuer") != issuer:
                raise ValueError("A Pocket ID issuer nem egyezik a beállítással.")
            return await oauth.pocket.authorize_redirect(request, redirect_uri)
        except (httpx2.HTTPError, OAuthError, ValueError) as error:
            LOG.exception("Pocket ID login failed")
            return PlainTextResponse(f"A Pocket ID bejelentkezés nem indítható: {error}", status_code=502)

    @app.get("/preview.pdf")
    def preview(request: Request, workspace: str):
        entry = workspaces.get(workspace)
        current_subject = (app.storage.user.get("subject")
                           if app.storage.user.get("issuer") == issuer else None)
        if (not entry or entry["session"] != request.session["id"]
                or entry["subject"] != current_subject):
            raise HTTPException(404)
        path = entry["pdf"]
        if not path.is_file():
            raise HTTPException(404)
        return FileResponse(path, media_type="application/pdf", headers={"Cache-Control": "private, no-store"})

    @ui.page("/")
    async def index(request: Request, client):
        if "code" in request.query_params or "error" in request.query_params:
            if not client_id:
                return PlainTextResponse("A Pocket ID nincs beállítva.", status_code=503)
            try:
                token = await oauth.pocket.authorize_access_token(
                    request, claims_options={"iss": {"essential": True, "value": issuer}}
                )
                user = token.get("userinfo")
                if not user or not isinstance(user.get("sub"), str) or not user["sub"]:
                    raise ValueError("Az azonosító token nem tartalmaz felhasználóazonosítót.")
                app.storage.user["subject"] = user["sub"]
                app.storage.user["issuer"] = issuer
                app.storage.user["name"] = user.get("name") or user.get("preferred_username") or user.get("email") or "Felhasználó"
                return RedirectResponse("/", status_code=303)
            except (httpx2.HTTPError, OAuthError, JoseError, ValueError) as error:
                LOG.exception("Pocket ID callback failed")
                return PlainTextResponse(f"A Pocket ID bejelentkezés sikertelen: {error}", status_code=400)

        storage = app.storage.user
        subject = storage.get("subject") if storage.get("issuer") == issuer else None
        session_id = request.session["id"]
        directory = account_path(issuer, subject) if subject else guest_path(session_id)
        workspace = secrets.token_urlsafe(24)
        output = DATA / "workspaces" / workspace / "out"
        output.mkdir(mode=0o700, parents=True)
        pdf = directory / "page.pdf"
        workspaces[workspace] = {"session": session_id, "subject": subject, "pdf": pdf}

        def guard() -> None:
            current = storage.get("subject") if storage.get("issuer") == issuer else None
            if workspace not in workspaces or current != subject:
                raise PermissionError("A munkamenet megváltozott; töltsd újra az oldalt.")

        def logout() -> None:
            storage.pop("subject", None)
            storage.pop("issuer", None)
            storage.pop("name", None)
            ui.navigate.to("/")

        spec = importlib.util.spec_from_file_location(f"editor_{workspace}", ROOT / "app.py")
        module = importlib.util.module_from_spec(spec)
        module.EDITOR_CONFIG_PATH = directory / "config.yaml"
        module.EDITOR_OUTPUT = output
        module.EDITOR_PDF_PATH = pdf
        module.EDITOR_PDF_URL = f"/preview.pdf?workspace={workspace}"
        module.EDITOR_ACCESS_GUARD = guard
        module.EDITOR_AUTH_ENABLED = bool(client_id)
        module.EDITOR_USER_NAME = storage.get("name") if subject else None
        module.EDITOR_LOGOUT = logout
        spec.loader.exec_module(module)
        started = False

        def start_editor() -> None:
            nonlocal started
            if started:
                return
            started = True
            asyncio.create_task(module._init_titles())
            if not module.preview_pages:
                module.schedule_preview_reflow(save=False)

        async def cleanup() -> None:
            if workspaces.pop(workspace, None) is None:
                return
            if module.preview_debounce_task:
                module.preview_debounce_task.cancel()
            async with module.pipeline_lock:
                shutil.rmtree(output.parent)

        async def cleanup_unconnected() -> None:
            await asyncio.sleep(30)
            if not started:
                await cleanup()

        client.on_connect(start_editor)
        client.on_disconnect(cleanup)
        workspaces[workspace]["cleanup"] = cleanup
        asyncio.create_task(cleanup_unconnected())

    async def cleanup_workspaces() -> None:
        await asyncio.gather(*(entry["cleanup"]() for entry in list(workspaces.values())
                               if "cleanup" in entry))

    app.on_shutdown(cleanup_workspaces)

    ui.run(title="Tzurat HaDaf", host="127.0.0.1", port=port, reload=False, show=False,
           storage_secret=secret)
