"""Regenerate .agents/contracts/openapi.yaml from app.openapi(). Run from the repo root."""
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, "src")
from backend.server.app import create_app  # noqa: E402

app = create_app(frontend_dist_dir=Path(tempfile.gettempdir()) / "nodist", auth_token="x")
spec = app.openapi()
spec["info"]["description"] = (
    "REST and WebSocket bridge for Prompter.\n\n"
    "Authentication: the server generates a per-launch token (secrets.token_urlsafe(32)). Every /api/* "
    "request must send it in the X-Prompter-Token header, otherwise the server answers 401 {\"detail\": ...}. "
    "CORS preflight (OPTIONS) is not authenticated. The WebSocket /ws requires the query parameter ?token=<token>; "
    "a wrong token or an Origin that is not http://127.0.0.1:<port> / http://localhost:<port> is accepted and then immediately closed with code 4401 "
    "(no events are sent first), so browsers see the close code. Static frontend files are unauthenticated. Requests whose Host is not 127.0.0.1, localhost or "
    "testserver are rejected with 400.\n\n"
    "Key masking: in every config returned to clients (/api/state config, PUT /api/config response) gemini_api_key, "
    "openai_api_key, anthropic_api_key and remote_whisper_api_key are \"\" when unset or \"••••\" + last 4 "
    "characters when set. In PUT /api/config a key equal to the current masked form is ignored (unchanged); \"\" clears it."
)
comp = spec.setdefault("components", {})
comp.setdefault("securitySchemes", {})["PrompterToken"] = {
    "type": "apiKey", "in": "header", "name": "X-Prompter-Token"}
comp.setdefault("schemas", {})["UnauthorizedResponse"] = {
    "type": "object", "properties": {"detail": {"type": "string"}},
    "required": ["detail"], "title": "UnauthorizedResponse"}
spec["security"] = [{"PrompterToken": []}]
for item in spec["paths"].values():
    for op in item.values():
        if isinstance(op, dict) and "responses" in op:
            op["responses"]["401"] = {
                "description": "Missing or invalid X-Prompter-Token",
                "content": {"application/json": {"schema": {"$ref": "#/components/schemas/UnauthorizedResponse"}}},
            }
out = Path(".agents/contracts/openapi.yaml")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(yaml.safe_dump(spec, sort_keys=False, allow_unicode=True), encoding="utf-8")
