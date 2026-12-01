"""Build docs/team3_fullstack/openapi.json for the public API of profile rag (VLRA-84).

Schemas for the chat request and SSE payloads are copied from contracts/v0.1 (the source of truth),
so the OpenAPI file cannot drift from the contract. Run from the repository root:

    python team3_fullstack/deploy/build_openapi.py          # write the file
    python team3_fullstack/deploy/build_openapi.py --check  # exit 1 if the file is stale
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = ROOT / "contracts" / "v0.1"
OUT = ROOT / "docs" / "team3_fullstack" / "openapi.json"


def _rewrite_refs(node):
    if isinstance(node, dict):
        # Local (#/$defs/X) and cross-file (query_request.schema.json#/$defs/X) refs both become components.
        return {k: ("#/components/schemas/" + v.split("/")[-1] if k == "$ref" and isinstance(v, str)
                    and "#/$defs/" in v else _rewrite_refs(v)) for k, v in node.items()}
    if isinstance(node, list):
        return [_rewrite_refs(v) for v in node]
    return node


def _schemas() -> dict:
    stream = json.loads((CONTRACTS / "chat_stream.schema.json").read_text(encoding="utf-8"))
    request = json.loads((CONTRACTS / "query_request.schema.json").read_text(encoding="utf-8"))
    schemas = {name: _rewrite_refs(copy.deepcopy(s)) for name, s in request.get("$defs", {}).items()}
    for name, s in stream["$defs"].items():
        # chat_stream re-exports some request defs by reference; keep the request definition itself.
        if set(s) == {"$ref"} and s["$ref"].endswith(f"#/$defs/{name}") and name in schemas:
            continue
        schemas[name] = _rewrite_refs(copy.deepcopy(s))
    chat = {k: v for k, v in request.items() if k not in ("$schema", "$defs", "$id")}
    schemas["ChatRequest"] = _rewrite_refs(chat)
    ref = lambda n: {"$ref": f"#/components/schemas/{n}"}  # noqa: E731
    schemas["Conversation"] = {
        "type": "object", "additionalProperties": False,
        "required": ["id", "title", "createdAt", "updatedAt"],
        "properties": {"id": ref("SafeId"), "title": {"type": "string"},
                       "createdAt": ref("UtcTimestamp"), "updatedAt": ref("UtcTimestamp")}}
    schemas["Message"] = {
        "type": "object", "additionalProperties": False,
        "required": ["id", "conversationId", "clientRequestId", "sequenceNo", "role", "state", "content",
                     "answerStatus", "citations", "errorCode", "createdAt"],
        "properties": {
            "id": ref("SafeId"), "conversationId": ref("SafeId"), "clientRequestId": ref("ClientRequestId"),
            "sequenceNo": {"type": "integer", "minimum": 1},
            "role": {"enum": ["user", "assistant"]},
            "state": {"enum": ["pending", "completed", "failed"]},
            "content": {"type": ["string", "null"]},
            "answerStatus": {"enum": ["answered", "insufficient_context", None]},
            "citations": {"type": "array", "items": ref("PublicCitation")},
            "errorCode": {"type": ["string", "null"]},
            "createdAt": ref("UtcTimestamp")}}
    schemas["PublicArticle"] = {
        "type": "object", "additionalProperties": False,
        "required": ["documentId", "documentTitle", "articleId", "article", "content", "sourceUrl"],
        "properties": {"documentId": ref("LegalId"), "documentTitle": {"type": "string"},
                       "articleId": ref("LegalId"), "article": {"type": "string"},
                       "content": {"type": "string"}, "sourceUrl": {"type": "string", "format": "uri"}}}
    schemas["CreateConversation"] = {
        "type": "object", "additionalProperties": False,
        "properties": {"title": {"type": "string", "minLength": 1, "maxLength": 100}}}
    return schemas


def _error(description: str) -> dict:
    return {"description": description,
            "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorResponse"}}}}


def build() -> dict:
    ref = lambda n: {"$ref": f"#/components/schemas/{n}"}  # noqa: E731
    conv_id = {"name": "id", "in": "path", "required": True, "schema": ref("SafeId")}
    common_errors = {"400": _error("INVALID_REQUEST"), "500": _error("INTERNAL_ERROR")}
    sse = ("Server-Sent Events. Frames: `event: meta` (Meta, first), heartbeat comments `: heartbeat` about every "
           "10 s, `event: delta` (Delta, only when answered, currently one delta with the whole answer), then exactly "
           "one terminal frame: `event: complete` (Complete) or `event: error` (ErrorResponse). After the 200 response "
           "starts, errors are sent as `event: error`, never as an HTTP 5xx. Error codes: ARCHITECTURE §7 and "
           "docs/team3_fullstack/public-api-specification.md §5.")
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "Vietnamese Legal RAG — Public API (profile rag)",
            "version": "0.1.0",
            "description": ("Public API of the Java Backend used by the React Frontend. Generated by "
                            "team3_fullstack/deploy/build_openapi.py from contracts/v0.1; do not edit by hand. "
                            "Internal Python endpoints (/internal/v1/*) are not public and are not listed."),
        },
        "servers": [{"url": "http://localhost:8088", "description": "Docker Compose (web container, Nginx → Java)"},
                    {"url": "http://localhost:8080", "description": "Java run directly (development)"}],
        "paths": {
            "/api/v1/chat/stream": {"post": {
                "summary": "Ask a question and receive the answer as SSE",
                "description": "Header X-Request-ID is created per HTTP attempt; X-Conversation-ID is returned. " + sse,
                "requestBody": {"required": True, "content": {"application/json": {"schema": ref("ChatRequest")}}},
                "responses": {
                    "200": {"description": sse, "headers": {
                        "X-Conversation-ID": {"schema": {"type": "string"}},
                        "X-Request-ID": {"schema": {"type": "string"}}},
                        "content": {"text/event-stream": {"schema": {"type": "string"}}}},
                    **common_errors,
                    "404": _error("CONVERSATION_NOT_FOUND / REQUEST_NOT_FOUND"),
                    "409": _error("REQUEST_IN_PROGRESS / CONVERSATION_BUSY / REQUEST_ID_CONFLICT"),
                    "413": _error("PAYLOAD_TOO_LARGE (body > 16 KiB)"),
                    "415": _error("UNSUPPORTED_MEDIA_TYPE"),
                    "503": _error("PERSISTENCE_UNAVAILABLE")}}},
            "/api/v1/conversations": {
                "get": {"summary": "List conversations (updatedAt DESC, id ASC)",
                        "responses": {"200": {"description": "Conversations", "content": {"application/json": {
                            "schema": {"type": "array", "items": ref("Conversation")}}}}, **common_errors}},
                "post": {"summary": "Create an empty conversation (auxiliary)",
                         "requestBody": {"required": True, "content": {"application/json": {
                             "schema": ref("CreateConversation")}}},
                         "responses": {"201": {"description": "Created; Location header points to it",
                                               "content": {"application/json": {"schema": ref("Conversation")}}},
                                       **common_errors}}},
            "/api/v1/conversations/{id}": {
                "parameters": [conv_id],
                "get": {"summary": "Get one conversation (auxiliary)",
                        "responses": {"200": {"description": "Conversation", "content": {"application/json": {
                            "schema": ref("Conversation")}}}, **common_errors,
                            "404": _error("CONVERSATION_NOT_FOUND")}},
                "delete": {"summary": "Delete a conversation",
                           "responses": {"204": {"description": "Deleted"}, **common_errors,
                                         "404": _error("CONVERSATION_NOT_FOUND"),
                                         "409": _error("CONVERSATION_BUSY (a turn is pending)")}}},
            "/api/v1/conversations/{id}/messages": {
                "parameters": [conv_id],
                "get": {"summary": "Messages of a conversation (sequenceNo ASC)",
                        "responses": {"200": {"description": "Messages", "content": {"application/json": {
                            "schema": {"type": "array", "items": ref("Message")}}}}, **common_errors,
                            "404": _error("CONVERSATION_NOT_FOUND")}}},
            "/api/v1/documents/{documentId}": {"get": {
                "summary": "Original text of one cited Article (Document Viewer)",
                "description": "Java waits at most 10 s for the AI service (NFR-09); the Frontend waits 15 s.",
                "parameters": [{"name": "documentId", "in": "path", "required": True, "schema": ref("LegalId")},
                               {"name": "articleId", "in": "query", "required": True, "schema": ref("LegalId")}],
                "responses": {"200": {"description": "Article", "content": {"application/json": {
                    "schema": ref("PublicArticle")}}}, **common_errors,
                    "404": _error("DOCUMENT_NOT_FOUND / ARTICLE_NOT_FOUND"),
                    "502": _error("UPSTREAM_INVALID_RESPONSE / UPSTREAM_CONTRACT_ERROR / UPSTREAM_ERROR"),
                    "503": _error("SERVICE_UNAVAILABLE (e.g. Article Store unreadable)"),
                    "504": _error("UPSTREAM_TIMEOUT")}}},
            "/api/v1/health": {"get": {
                "summary": "Liveness of the Java Backend only (does not prove the AI service is ready)",
                "responses": {"200": {"description": "Up", "content": {"application/json": {"schema": {
                    "type": "object", "required": ["status"], "properties": {"status": {"const": "up"}}}}}}}}},
        },
        "components": {"schemas": _schemas()},
    }


def render() -> str:
    return json.dumps(build(), ensure_ascii=False, indent=2) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail if the committed file is stale")
    args = parser.parse_args()
    text = render()
    if args.check:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current.replace("\r\n", "\n") != text:
            print(f"{OUT.relative_to(ROOT)} is stale; run: python team3_fullstack/deploy/build_openapi.py")
            return 1
        print("openapi.json is up to date")
        return 0
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
