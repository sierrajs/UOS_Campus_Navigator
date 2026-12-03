"""Flask application factory. Run from the repository root with Flask CLI."""

import math
import os
import re
import time
import uuid
from collections import deque
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit

from .data import CampusData
from .errors import ApiError
from .routing import Router
from .wise import WiseService
from .wise_cache import WiseCache

ROOT = Path(__file__).resolve().parents[2]


def _cors_origins(value):
    origins = set()
    for entry in value.split(","):
        origin = entry.strip()
        if not origin:
            continue
        origin = origin.removesuffix("/")
        try:
            url = urlsplit(origin)
            port = url.port
        except ValueError as exc:
            raise ValueError("CORS_ALLOWED_ORIGINS must contain HTTP(S) origins") from exc
        if (url.scheme not in ("http", "https") or not url.hostname or url.username is not None
                or (port is not None and port == 0) or origin != f"{url.scheme}://{url.netloc}"
                or any(ch.isspace() for ch in origin) or "*" in origin):
            raise ValueError("CORS_ALLOWED_ORIGINS must contain HTTP(S) origins without paths or wildcards")
        origins.add(origin)
    return origins


def create_app(config=None):
    from dotenv import dotenv_values
    from flask import Flask, g, request
    from werkzeug.exceptions import HTTPException

    app = Flask(__name__, static_folder=None)
    app.json.ensure_ascii = False
    env = dotenv_values(ROOT / "project/.env", encoding="utf-8-sig", interpolate=False)

    def setting(name, default):
        return os.environ.get(name, env.get(name) or default)

    app.config.from_mapping(
        DATA_ROOT=ROOT, ACTIVE_YEAR=setting("ACTIVE_YEAR", "2026"),
        ACTIVE_TERM=setting("ACTIVE_TERM", "20"), WISE_API_KEY=setting("apiKey", ""),
        WISE_TIMEOUT_SECONDS=float(setting("WISE_TIMEOUT_SECONDS", "30")),
        WISE_CACHE_TTL_SECONDS=float(setting("WISE_CACHE_TTL_SECONDS", "86400")),
        WISE_CACHE_REFRESH_INTERVAL_SECONDS=float(setting("WISE_CACHE_REFRESH_INTERVAL_SECONDS", "21600")),
        WISE_CACHE_DIR=setting("WISE_CACHE_DIR", "tmp/wise-cache"),
        WISE_SEARCH_SOURCE=setting("WISE_SEARCH_SOURCE", "auto"),
        RATE_LIMIT_PER_MINUTE=int(setting("RATE_LIMIT_PER_MINUTE", "120")),
        CORS_ALLOWED_ORIGINS=setting("CORS_ALLOWED_ORIGINS", ""),
        MAX_CONTENT_LENGTH=65536,
    )
    if config:
        app.config.update(config)
    if not re.fullmatch(r"[0-9]{4}", app.config["ACTIVE_YEAR"]) or app.config["ACTIVE_TERM"] not in ("10", "20"):
        raise ValueError("ACTIVE_YEAR must be four digits; ACTIVE_TERM must be 10 or 20")
    for name in ("WISE_TIMEOUT_SECONDS", "WISE_CACHE_TTL_SECONDS", "WISE_CACHE_REFRESH_INTERVAL_SECONDS"):
        if not math.isfinite(app.config[name]) or app.config[name] <= 0:
            raise ValueError(f"{name} must be a positive finite number")
    if app.config["RATE_LIMIT_PER_MINUTE"] < 0:
        raise ValueError("RATE_LIMIT_PER_MINUTE must be nonnegative")
    if app.config["WISE_SEARCH_SOURCE"] not in ("auto", "cache", "live"):
        raise ValueError("WISE_SEARCH_SOURCE must be auto, cache or live")
    allowed_origins = _cors_origins(app.config["CORS_ALLOWED_ORIGINS"])
    api_methods = {"GET", "HEAD", "POST"}
    campus = CampusData(app.config["DATA_ROOT"], app.config["ACTIVE_YEAR"], app.config["ACTIVE_TERM"])
    app.extensions["campus"] = campus
    app.extensions["router"] = Router(campus)
    app.extensions["wise"] = WiseService(app.config["WISE_API_KEY"], app.config["WISE_TIMEOUT_SECONDS"],
                                          app.config["WISE_CACHE_TTL_SECONDS"], app.config.get("WISE_CLIENT"))
    app.extensions["wise_cache"] = WiseCache(
        Path(app.config["DATA_ROOT"]) / app.config["WISE_CACHE_DIR"], app.config["ACTIVE_YEAR"], app.config["ACTIVE_TERM"],
    )
    limits, limits_lock = {}, Lock()

    @app.before_request
    def prepare_request():
        g.request_id = uuid.uuid4().hex
        g.cors_origin = None
        g.cors_methods = ()
        if not request.path.startswith("/v1/"):
            return
        origin = request.headers.get("Origin")
        if origin in allowed_origins:
            g.cors_origin = origin
            if request.method == "OPTIONS" and request.url_rule is not None:
                methods = api_methods & request.url_rule.methods
                if request.headers.get("Access-Control-Request-Method") in methods:
                    g.cors_methods = sorted(methods)
                    return
        limit = app.config["RATE_LIMIT_PER_MINUTE"]
        if not limit or request.path == "/v1/health":
            return
        now = time.monotonic()
        with limits_lock:
            for address in list(limits):
                q = limits[address]
                while q and q[0] <= now - 60:
                    q.popleft()
                if not q:
                    del limits[address]
            q = limits.setdefault(request.remote_addr or "local", deque())
            if len(q) >= limit:
                raise ApiError(429, "RATE_LIMITED", "잠시 후 다시 시도해 주세요.")
            q.append(now)

    @app.after_request
    def response_headers(response):
        response.headers["X-Request-Id"] = g.request_id
        if allowed_origins and request.path.startswith("/v1/"):
            response.vary.add("Origin")
        if g.cors_origin is not None:
            response.headers["Access-Control-Allow-Origin"] = g.cors_origin
            response.headers["Access-Control-Expose-Headers"] = "ETag, X-Request-Id, Retry-After"
            if g.cors_methods:
                response.headers["Access-Control-Allow-Methods"] = ", ".join(g.cors_methods)
                response.headers["Access-Control-Allow-Headers"] = "Content-Type, If-None-Match"
        return response

    @app.errorhandler(ApiError)
    def api_error(exc):
        titles = {400: "잘못된 요청", 404: "찾을 수 없음", 409: "지도 버전 불일치",
                  422: "경로 안내 불가", 429: "요청이 너무 많음", 502: "학교 API 오류",
                  503: "검색 캐시 준비 중", 504: "학교 API 응답 지연"}
        body = {"type": f"urn:uos-nav:problem:{exc.code.lower().replace('_', '-')}",
                "title": titles.get(exc.status, "요청 처리 오류"), "status": exc.status,
                "detail": exc.detail, "code": exc.code, "requestId": g.request_id,
                "instance": request.path}
        if exc.errors is not None:
            body["errors"] = exc.errors
        if exc.extra is not None:
            body["extra"] = exc.extra
        response = app.json.response(body)
        response.status_code = exc.status
        response.content_type = "application/problem+json"
        response.headers["Cache-Control"] = "no-store"
        if exc.status == 429:
            response.headers["Retry-After"] = "60"
        return response

    @app.errorhandler(HTTPException)
    def http_error(exc):
        code = "NOT_FOUND" if exc.code == 404 else "INVALID_PARAMETER"
        response = api_error(ApiError(exc.code, code, "요청 경로, 메서드와 입력 형식을 확인해 주세요."))
        if exc.code == 405:
            response.headers["Allow"] = ", ".join(exc.valid_methods or [])
        return response

    @app.errorhandler(Exception)
    def unexpected_error(exc):
        # Avoid tracebacks containing upstream request bodies or API keys.
        app.logger.error("Unhandled %s requestId=%s", type(exc).__name__, g.request_id)
        return api_error(ApiError(500, "INTERNAL_ERROR", "요청 처리 중 오류가 발생했습니다."))

    from .api import api
    app.register_blueprint(api, url_prefix="/v1")
    from .documentation import register_documentation
    register_documentation(app)
    from .kiosk_cli import set_kiosk
    from .notice_cli import set_notice
    from .wise_cache_cli import refresh_wise_cache
    app.cli.add_command(set_kiosk)
    app.cli.add_command(set_notice)
    app.cli.add_command(refresh_wise_cache)
    return app
