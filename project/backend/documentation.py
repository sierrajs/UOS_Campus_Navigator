"""Serve Swagger UI and the existing OpenAPI contract from this application."""

import copy
from pathlib import Path

import yaml
from flask import Blueprint, current_app, redirect, render_template, send_file, url_for

documentation = Blueprint("documentation", __name__, template_folder="templates",
                          static_folder="static/swagger-ui", static_url_path="/docs/assets")


@documentation.get("/")
def index():
    return redirect(url_for("documentation.swagger_ui"))


@documentation.get("/docs", strict_slashes=False)
def swagger_ui():
    return render_template("swagger.html")


@documentation.get("/openapi.yaml")
def openapi_yaml():
    return send_file(current_app.extensions["openapi_path"], mimetype="application/yaml", conditional=True)


@documentation.get("/openapi.json")
def openapi_json():
    spec = copy.deepcopy(current_app.extensions["openapi_spec"])
    # Same-origin requests work for localhost, other ports and kiosk hosts.
    # Never put the WISE key or application configuration in the document.
    spec["servers"] = [{"url": url_for("v1.health").removesuffix("/health"),
                        "description": "현재 접속한 서버"}]
    response = current_app.json.response(spec)
    response.headers["Cache-Control"] = "no-cache"
    return response


def register_documentation(app):
    path = Path(app.config["DATA_ROOT"]) / "aaa/uos-campus-navigator.openapi.v1.yaml"
    app.extensions["openapi_path"] = path
    app.extensions["openapi_spec"] = yaml.safe_load(path.read_text(encoding="utf-8"))
    app.register_blueprint(documentation)
