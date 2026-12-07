"""Static checks for the VLRA-84 deployment files: Compose, Nginx and the generated OpenAPI.

These do not start containers; the live checks are in team3_fullstack/deploy/check_stack.py.
"""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

yaml = pytest.importorskip("yaml")

ROOT = Path(__file__).resolve().parents[2]
COMPOSE = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
MOCK = yaml.safe_load((ROOT / "docker-compose.mock.yml").read_text(encoding="utf-8"))
NGINX = (ROOT / "team3_fullstack/deploy/nginx.conf").read_text(encoding="utf-8")
OPENAPI_FILE = ROOT / "docs/team3_fullstack/openapi.json"
JAVA = ROOT / "team3_fullstack/backend/src/main/java/com/legalai/backend"


def _load_builder():
    spec = importlib.util.spec_from_file_location("build_openapi", ROOT / "team3_fullstack/deploy/build_openapi.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _service(name):
    return COMPOSE["services"][name]


def test_compose_has_the_four_services_with_readiness_order():
    assert set(COMPOSE["services"]) == {"db", "ai", "backend", "web"}
    assert "healthcheck" in _service("db") and "healthcheck" in _service("ai")
    assert _service("backend")["depends_on"] == {"db": {"condition": "service_healthy"},
                                                  "ai": {"condition": "service_healthy"}}
    assert _service("web")["depends_on"] == {"backend": {"condition": "service_healthy"}}
    # backend and web declare their healthchecks in their Dockerfiles
    assert "HEALTHCHECK" in (ROOT / "team3_fullstack/backend/Dockerfile").read_text(encoding="utf-8")
    assert "HEALTHCHECK" in (ROOT / "team3_fullstack/frontend/Dockerfile").read_text(encoding="utf-8")


def test_only_web_is_published_and_only_on_localhost():
    published = {name: svc.get("ports") for name, svc in COMPOSE["services"].items() if svc.get("ports")}
    assert list(published) == ["web"]
    assert all(str(p).startswith("127.0.0.1:") for p in published["web"])


def test_llm_secrets_only_reach_the_ai_service():
    assert [n for n, s in COMPOSE["services"].items() if "env_file" in s] == ["ai"]
    for name in ("backend", "web", "db"):
        text = json.dumps(_service(name))
        assert "API_KEY" not in text and "LLM_" not in text


def test_backend_targets_rag_profile_ai_and_db_inside_the_network():
    env = _service("backend")["environment"]
    assert env["SPRING_PROFILES_ACTIVE"] == "rag"
    assert env["RAG_BASE_URL"] == "http://ai:8001"
    assert env["SPRING_DATASOURCE_URL"] == "jdbc:postgresql://db:5432/legal_rag"


def test_ai_runs_bm25_only_one_process():
    assert _service("ai")["environment"]["RAG_BM25_ONLY"] == "true"
    assert "deploy" not in _service("ai") or _service("ai")["deploy"].get("replicas", 1) == 1
    dockerfile = (ROOT / "team2_rag/Dockerfile").read_text(encoding="utf-8")
    assert '"--workers", "1"' in dockerfile
    assert "--workers" in " ".join(MOCK["services"]["ai"]["command"])
    assert MOCK["services"]["ai"]["command"][MOCK["services"]["ai"]["command"].index("--workers") + 1] == "1"


def test_web_image_is_live_by_default_and_mock_overlay_turns_the_badge_on():
    assert _service("web")["build"]["args"]["VITE_MOCK_MODE"] == "false"
    assert MOCK["services"]["web"]["build"]["args"]["VITE_MOCK_MODE"] == "true"


def test_nginx_proxies_api_without_buffering_and_with_room_for_the_timeout_chain():
    assert "location /api/" in NGINX and "proxy_pass http://backend:8080;" in NGINX
    assert "proxy_buffering off;" in NGINX
    read_timeout = int(re.search(r"proxy_read_timeout (\d+)s;", NGINX).group(1))
    assert read_timeout > 60  # Frontend gives up at 60 s; Nginx must not cut the stream first
    assert "try_files $uri $uri/ /index.html;" in NGINX  # reload of /c/:id


def test_openapi_file_is_generated_from_the_contract():
    assert OPENAPI_FILE.read_text(encoding="utf-8").replace("\r\n", "\n") == _load_builder().render()


def test_contract_examples_validate_against_openapi_components():
    doc = json.loads(OPENAPI_FILE.read_text(encoding="utf-8"))
    registry = Registry().with_resource("urn:openapi", Resource.from_contents(doc, default_specification=DRAFT202012))
    examples = json.loads((ROOT / "contracts/v0.1/public_examples.json").read_text(encoding="utf-8"))
    names = {"ChatRequest": "ChatRequest", "Meta": "Meta", "Delta": "Delta", "Complete": "Complete",
             "InsufficientComplete": "Complete", "ErrorResponse": "ErrorResponse"}
    for example, schema in names.items():
        validator = Draft202012Validator({"$ref": f"urn:openapi#/components/schemas/{schema}"}, registry=registry)
        assert not list(validator.iter_errors(examples[example])), example


def test_openapi_paths_match_the_rag_profile_controllers():
    doc = json.loads(OPENAPI_FILE.read_text(encoding="utf-8"))
    sources = "\n".join(p.read_text(encoding="utf-8") for p in [
        JAVA / "chat/stream/StreamController.java",
        JAVA / "conversation/StreamConversationController.java",
        JAVA / "document/PublicDocumentController.java",
        JAVA / "common/web/HealthController.java"])
    found = set(re.findall(r'"(/api/v1/[^"]*)"', sources))
    base = "/api/v1/conversations"
    found |= {base + sub for sub in re.findall(r'Mapping\("(/\{id\}[^"]*)"\)', sources)}
    auth = (JAVA / "auth/AuthController.java").read_text(encoding="utf-8")
    assert '@RequestMapping("/api/v1/auth")' in auth
    found |= {"/api/v1/auth" + sub for sub in re.findall(r'Mapping\((?:value = )?"(/[a-z]+)"', auth)}
    assert set(doc["paths"]) <= found, set(doc["paths"]) - found


def test_openapi_marks_every_api_except_auth_and_health_as_needing_a_session():
    doc = json.loads(OPENAPI_FILE.read_text(encoding="utf-8"))
    assert doc["security"] == [{"sessionCookie": []}]
    for path, item in doc["paths"].items():
        for method, operation in item.items():
            if method == "parameters":
                continue
            public = path.startswith("/api/v1/auth/") or path == "/api/v1/health"
            assert (operation.get("security") == []) == public, (method, path)
            if not public:
                assert "401" in operation["responses"], (method, path)
