"""Live check of the Docker Compose stack (VLRA-84, AC-02..AC-04). Standard library only.

Run from the repository root after `docker compose up -d --build`:

    python team3_fullstack/deploy/check_stack.py                 # live checks through the web port
    python team3_fullstack/deploy/check_stack.py --outage        # also stops/starts the ai service to check errors

Without Python on the host, run it in the ai image on the Compose network (PowerShell):

    docker run --rm --network legal-rag_default -v "${PWD}:/repo" -w /repo legal-rag-ai `
        python team3_fullstack/deploy/check_stack.py --base http://web
    docker compose stop ai
    docker run ... same as above ... --ai-down-only     # expects SERVICE_UNAVAILABLE, not insufficient_context
    docker compose start ai

Every request goes through the web container (Nginx -> Java -> AI/DB), as the browser does.
Evidence is written to .local/vlra84/check_stack-<time>.json (git-ignored). Exit code 1 if a check fails.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IN_SCOPE = "Thời hạn góp vốn khi thành lập công ty trách nhiệm hữu hạn hai thành viên là bao lâu?"
OUT_OF_SCOPE = "Thủ tục ly hôn đơn phương tại tòa án gồm những bước nào?"


def http(method, url, body=None, timeout=20):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            raw = res.read()
            return res.status, dict(res.headers), raw
    except urllib.error.HTTPError as err:
        return err.code, dict(err.headers), err.read()


def stream(base, question, conversation_id=None, timeout=70):
    """POST /api/v1/chat/stream and parse SSE frames as they arrive."""
    body = {"question": question, "clientRequestId": str(uuid.uuid4()), "conversationId": conversation_id}
    req = urllib.request.Request(f"{base}/api/v1/chat/stream", data=json.dumps(body).encode("utf-8"),
                                 method="POST", headers={"Content-Type": "application/json",
                                                         "Accept": "text/event-stream"})
    started = time.monotonic()
    frames, event, data, first_frame_s = [], None, [], None
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            ctype = res.headers.get("Content-Type", "")
            for line in res:
                line = line.decode("utf-8").rstrip("\r\n")
                if line.startswith(":"):
                    frames.append({"event": "heartbeat", "t": round(time.monotonic() - started, 2)})
                    continue
                if line.startswith("event:"):
                    event = line[6:].strip()
                elif line.startswith("data:"):
                    data.append(line[5:].strip())
                elif line == "" and event:
                    if first_frame_s is None:
                        first_frame_s = round(time.monotonic() - started, 2)
                    frames.append({"event": event, "data": json.loads("\n".join(data)),
                                   "t": round(time.monotonic() - started, 2)})
                    if event in ("complete", "error"):
                        break
                    event, data = None, []
            status = res.status
    except urllib.error.HTTPError as err:
        return {"http": err.code, "body": err.read().decode("utf-8", "replace"), "frames": []}
    return {"http": status, "content_type": ctype, "first_frame_s": first_frame_s,
            "total_s": round(time.monotonic() - started, 2), "frames": frames}


def terminal(result):
    real = [f for f in result.get("frames", []) if f["event"] != "heartbeat"]
    return real[-1] if real else None


class Checks:
    def __init__(self):
        self.items = []

    def add(self, ac, name, ok, detail):
        self.items.append({"ac": ac, "check": name, "result": "PASS" if ok else "FAIL", "detail": detail})
        print(f"[{'PASS' if ok else 'FAIL'}] {ac} {name}: {detail}")
        return ok


def compose(*args):
    try:
        return subprocess.run(["docker", "compose", *args], cwd=ROOT, capture_output=True, text=True)
    except OSError:
        sys.exit("--outage needs the docker CLI on this machine; use --ai-down-only instead (see the module docstring).")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://localhost:8088")
    parser.add_argument("--outage", action="store_true", help="stop and restart the ai service to check errors")
    parser.add_argument("--ai-down-only", action="store_true",
                        help="only check the error path; stop the ai service yourself first")
    args = parser.parse_args()
    base, c, evidence = args.base.rstrip("/"), Checks(), {}
    if args.ai_down_only:
        check_ai_down(base, c, evidence)
        return finish(base, c, evidence)

    status, headers, raw = http("GET", f"{base}/")
    c.add("AC-02", "web serves the SPA", status == 200 and b'id="root"' in raw, f"HTTP {status}")
    status, _, raw = http("GET", f"{base}/c/999999")
    c.add("AC-02", "SPA route reload (/c/:id) returns index.html", status == 200 and b'id="root"' in raw,
          f"HTTP {status}")
    status, _, raw = http("GET", f"{base}/api/v1/health")
    c.add("AC-02", "web -> Java /api/v1/health", status == 200, f"HTTP {status} {raw[:60]!r}")

    answered = stream(base, IN_SCOPE)
    evidence["answered"] = answered
    end = terminal(answered)
    events = [f["event"] for f in answered["frames"] if f["event"] != "heartbeat"]
    ok = bool(end) and end["event"] == "complete" and end["data"].get("status") == "answered" \
        and len(end["data"].get("citations", [])) > 0
    c.add("AC-03", "in-scope question answered with citations (FE->Java->AI->DB)", ok,
          f"events={events} status={end and end['data'].get('status')} "
          f"citations={len(end['data'].get('citations', [])) if end and end['event'] == 'complete' else 0} "
          f"total={answered.get('total_s')}s")
    c.add("AC-03", "SSE not buffered (meta arrives before the terminal frame)",
          len(events) >= 2 and events[0] == "meta" and answered["frames"][0]["t"] < (end or {}).get("t", 0),
          f"meta at {answered.get('first_frame_s')}s, terminal at {end and end['t']}s")

    conversation_id = None
    if end and end["event"] == "complete":
        conversation_id = end["data"]["conversationId"]
        status, _, raw = http("GET", f"{base}/api/v1/conversations/{conversation_id}/messages")
        msgs = json.loads(raw) if status == 200 else []
        c.add("AC-04", "conversation persisted in PostgreSQL", status == 200 and len(msgs) == 2,
              f"HTTP {status}, {len(msgs)} messages")
        cite = end["data"]["citations"][0]
        status, _, raw = http("GET", f"{base}/api/v1/documents/{cite['documentId']}?articleId={cite['articleId']}")
        article = json.loads(raw) if status == 200 else {}
        c.add("AC-04", "Viewer opens the cited Article", status == 200 and article.get("articleId") == cite["articleId"],
              f"HTTP {status} {cite['documentId']}/{cite['articleId']} {article.get('article', '')}")
        evidence["article"] = {"status": status, "article": article.get("article"), "chars": len(article.get("content", ""))}
    status, _, raw = http("GET", f"{base}/api/v1/documents/khong-ton-tai?articleId=dieu-1")
    c.add("AC-04", "Viewer: unknown document -> 404", status == 404, f"HTTP {status} {raw[:80]!r}")

    insufficient = stream(base, OUT_OF_SCOPE)
    evidence["out_of_scope"] = insufficient
    end = terminal(insufficient)
    c.add("AC-04", "out-of-scope question -> insufficient_context",
          bool(end) and end["event"] == "complete" and end["data"].get("status") == "insufficient_context",
          f"terminal={end and end['event']} status={end and end['data'].get('status', end['data'].get('error'))}")

    if args.outage:
        print("Stopping ai service to check the error path...")
        compose("stop", "ai")
        check_ai_down(base, c, evidence)
        compose("start", "ai")
        print("ai service restarted; wait until `docker compose ps` shows it healthy before using the UI.")
    return finish(base, c, evidence)


def check_ai_down(base, c, evidence):
    down = stream(base, IN_SCOPE)
    evidence["ai_down"] = down
    end = terminal(down)
    code = end and end["data"].get("error", {}).get("code")
    c.add("AC-04", "AI down -> SSE error SERVICE_UNAVAILABLE (not insufficient_context)",
          bool(end) and end["event"] == "error" and code == "SERVICE_UNAVAILABLE",
          f"terminal={end and end['event']} code={code}")


def finish(base, c, evidence) -> int:
    passed = all(i["result"] == "PASS" for i in c.items)
    out = ROOT / ".local" / "vlra84" / f"check_stack-{datetime.now():%Y%m%d-%H%M%S}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    try:  # git is not installed in the ai image
        git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                             text=True).stdout.strip()
    except OSError:
        git = None
    out.write_text(json.dumps({"base": base, "git": git, "at": datetime.now(timezone.utc).isoformat(),
                               "passed": passed, "checks": c.items, "evidence": evidence},
                              ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{'ALL PASSED' if passed else 'SOME CHECKS FAILED'} — evidence: {out.relative_to(ROOT)}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
