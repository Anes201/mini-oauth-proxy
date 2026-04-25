#!/usr/bin/env python3
import json
import os
import sys
import time
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import config
import oauth
import providers

def _log(level, msg):
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {level}: {msg}"
    print(line)
    try:
        with open(config.LOG_FILE, "a") as f:
            f.write(line + "\n")
    except:
        pass

def _load_tokens():
    if config.TOKENS_FILE.exists():
        try:
            return json.loads(config.TOKENS_FILE.read_text())
        except:
            return {}
    return {}

def _save_tokens(tokens):
    config.TOKENS_FILE.write_text(json.dumps(tokens, indent=2))

AUTH_TOKENS = _load_tokens()

def get_github_token():
    tok = AUTH_TOKENS.get("github")
    if not tok:
        return None
    if time.time() >= tok.get("expires_at", 0) - 60:
        return None
    return tok.get("access_token")

def _get_providers():
    state = _load_state()
    providers = {}
    for key, cfg in config.PROVIDER_CONFIGS.items():
        saved = state.get(key, {})
        providers[key] = {"enabled": saved.get("enabled", cfg["enabled"])}
    return providers

def _load_state():
    if config.STATE_FILE.exists():
        try:
            return json.loads(config.STATE_FILE.read_text())
        except:
            return {}
    return {}

def _save_state(state):
    config.STATE_FILE.write_text(json.dumps(state, indent=2))

PROVIDERS = _get_providers()

def _messages_to_prompt(messages):
    parts = []
    for msg in messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if isinstance(content, str):
            parts.append(f"{role}: {content}")
        elif isinstance(content, list):
            for item in content:
                if isinstance(item, str):
                    parts.append(f"{role}: {item}")
                elif isinstance(item, dict) and item.get("type") == "text":
                    txt = item.get("text", "")
                    if isinstance(txt, str):
                        parts.append(f"{role}: {txt}")
    return "\n".join(parts)

def _json_response(handler, status, body):
    payload = json.dumps(body).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(payload)))
    handler.end_headers()
    handler.wfile.write(payload)

DASHBOARD_HTML = """<!DOCTYPE html>
<html>
<head>
    <title>OAuth Proxy</title>
    <style>
        body { font-family: system-ui; max-width: 900px; margin: 40px auto; padding: 0 20px; background: #0f0f0f; color: #e0e0e0; }
        .card { background: #1a1a2e; padding: 24px; border-radius: 12px; margin-bottom: 20px; border: 1px solid #2a2a4a; }
        h1 { color: #fff; }
        h2 { color: #a0a0ff; margin-top: 0; }
        .provider { display: flex; justify-content: space-between; align-items: center; padding: 12px 0; border-bottom: 1px solid #2a2a4a; }
        .provider:last-child { border-bottom: none; }
        .provider-name { font-weight: bold; color: #fff; }
        .provider-models { font-size: 0.8em; color: #888; margin-top: 4px; }
        .status { font-weight: bold; padding: 4px 10px; border-radius: 4px; font-size: 0.85em; }
        .enabled { color: #4ade80; background: rgba(74,222,128,0.1); }
        .disabled { color: #f87171; background: rgba(248,113,113,0.1); }
        .auth-ok { color: #4ade80; background: rgba(74,222,128,0.1); }
        .auth-missing { color: #fbbf24; background: rgba(251,191,36,0.1); }
        button { cursor: pointer; padding: 8px 16px; border: none; border-radius: 6px; background: #3b3b5c; color: #e0e0e0; }
        button:hover { background: #4a4a70; }
    </style>
</head>
<body>
    <h1>Mini OAuth Proxy</h1>
    <div class="card">
        <h2>Providers</h2>
        <div id="providers">Loading...</div>
    </div>
    <div class="card">
        <h2>CLI Commands</h2>
        <pre style="background:#000;padding:12px;border-radius:8px;">
python3 server.py status   # Check auth status
python3 server.py login github  # OAuth login
python3 server.py models  # List models
        </pre>
    </div>
    <script>
        fetch('/api/providers').then(r=>r.json()).then(data=>{
            const container=document.getElementById('providers');
            for(const[id,info]of Object.entries(data)){
                container.innerHTML+=`<div class="provider">
                    <div><div class="provider-name">${id.toUpperCase()}</div></div>
                    <span class="status ${info.enabled?'enabled':'disabled'}">${info.enabled?'ON':'OFF'}</span>
                </div>`;
            }
        });
    </script>
</body>
</html>"""

class ProxyHandler(BaseHTTPRequestHandler):
    server_version = "mini-oauth-proxy/0.3"

    def _parse_body(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b""
        return json.loads(raw.decode("utf-8")) if raw else {}

    def do_GET(self):
        if self.path == "/":
            _json_response(self, 200, {"status": "ok", "providers": PROVIDERS})
            return

        if self.path == "/api/providers":
            _json_response(self, 200, PROVIDERS)
            return

        if self.path == "/api/auth/github/status":
            _json_response(self, 200, {"authenticated": bool(get_github_token())})
            return

        if self.path == "/health":
            _json_response(self, 200, {"ok": True})
            return

        if self.path == "/v1/models":
            now = int(time.time())
            models = []
            for pid, info in PROVIDERS.items():
                if info.get("enabled"):
                    for m in config.PROVIDER_CONFIGS[pid]["models"]:
                        models.append({"id": f"{pid}/{m}", "object": "model", "created": now, "owned_by": pid})
            models.append({"id": "auto", "object": "model", "created": now, "owned_by": "proxy"})
            _json_response(self, 200, {"object": "list", "data": models})
            return

        self.send_error(404)

    def do_POST(self):
        if self.path.startswith("/api/auth/"):
            parts = self.path.split("/")
            if len(parts) >= 5 and parts[3] in config.OAUTH_CONFIGS:
                provider = parts[3]
                action = parts[4]
                if action == "start":
                    flow = oauth.start_device_flow(provider)
                    print(f"\n=== {provider.upper()} OAuth ===")
                    print(f"Code: {flow.get('user_code')}")
                    print(f"URL:  {flow.get('verification_uri')}\n")
                    if flow.get("verification_uri"):
                        webbrowser.open(flow["verification_uri"])
                    _json_response(self, 200, flow)
                    return
                elif action == "poll":
                    body = self._parse_body()
                    dc = body.get("device_code")
                    cv = body.get("code_verifier")
                    if not dc or not cv:
                        _json_response(self, 400, {"error": "device_code and code_verifier required"})
                        return
                    result = oauth.poll_device_flow(provider, dc, cv)
                    if result.get("status") == "success":
                        global AUTH_TOKENS
                        AUTH_TOKENS[provider] = result["token"]
                        _save_tokens(AUTH_TOKENS)
                        _log("INFO", f"Auth: {provider} authenticated successfully")
                    _json_response(self, 200, result)
                    return
            _json_response(self, 400, {"error": "invalid"})
            return

        if self.path.startswith("/api/providers/"):
            parts = self.path.split("/")
            if len(parts) >= 5:
                pid, action = parts[3], parts[4]
                if pid in PROVIDERS and action in ("enable", "disable"):
                    PROVIDERS[pid]["enabled"] = (action == "enable")
                    state = _load_state()
                    state[pid] = {"enabled": PROVIDERS[pid]["enabled"]}
                    _save_state(state)
                    _json_response(self, 200, {"message": f"{pid} {action}d"})
                    return
            _json_response(self, 400, {"error": "invalid"})
            return

        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return

        try:
            body = self._parse_body()
        except Exception as e:
            _json_response(self, 400, {"error": {"message": str(e), "type": "invalid_request_error"}})
            return

        model = body.get("model", "").strip()

        if not model or model in ("default", "auto"):
            chain = [(p, m) for p, m in config.AUTO_MODEL_FALLBACK if PROVIDERS.get(p, {}).get("enabled") and config.PROVIDER_CONFIGS[p].get("headless", True)]
            if not chain:
                _json_response(self, 400, {"error": {"message": "no headless providers", "type": "invalid_request_error"}})
                return
        elif "/" in model:
            pid, m = model.split("/", 1)
            if pid not in PROVIDERS or not PROVIDERS[pid].get("enabled"):
                _json_response(self, 400, {"error": {"message": f"provider {pid} disabled", "type": "invalid_request_error"}})
                return
            chain = [(pid, m)]
        else:
            _json_response(self, 400, {"error": {"message": "model must be provider/model or auto", "type": "invalid_request_error"}})
            return

        prompt = _messages_to_prompt(body.get("messages", []))
        if not prompt:
            _json_response(self, 400, {"error": {"message": "empty prompt", "type": "invalid_request_error"}})
            return

        is_streaming = body.get("stream", False)
        last_error = None

        for pid, m in chain:
            runner = providers.RUNNERS.get(pid)
            if not runner:
                continue
            try:
                _log("INFO", f"Request: {model} -> {pid}/{m}")
                result = runner(m, prompt)

                if is_streaming:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Cache-Control", "no-cache")
                    self.send_header("Connection", "keep-alive")
                    self.end_headers()
                    chunk_id = f"chatcmpl-{uuid.uuid4().hex[:8]}"
                    for char in result:
                        data = json.dumps({
                            "id": chunk_id, "object": "chat.completion.chunk",
                            "created": int(time.time()), "model": model,
                            "choices": [{"index": 0, "delta": {"content": char}, "finish_reason": None}]
                        })
                        self.wfile.write(f"data: {data}\n\n".encode())
                        self.wfile.flush()
                    final = json.dumps({
                        "id": chunk_id, "object": "chat.completion.chunk",
                        "created": int(time.time()), "model": model,
                        "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]
                    })
                    self.wfile.write(f"data: {final}\n\ndata: [DONE]\n\n".encode())
                    return
                else:
                    resp = {
                        "id": f"chatcmpl-{uuid.uuid4().hex[:8]}",
                        "object": "chat.completion", "created": int(time.time()),
                        "model": model, "provider": f"{pid}/{m}",
                        "choices": [{"index": 0, "message": {"role": "assistant", "content": result}, "finish_reason": "stop"}],
                        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                    }
                    _log("INFO", f"Response: {pid}/{m} succeeded ({len(result)} chars)")
                    _json_response(self, 200, resp)
                    return
            except Exception as e:
                _log("ERROR", f"{pid}/{m} failed: {e}")
                last_error = e
                continue

        _log("ERROR", f"All providers failed for {model}")
        _json_response(self, 502, {"error": {"message": f"All failed. Last: {last_error}", "type": "server_error"}})

    def log_message(self, format, *args):
        return

def cli_oauth_login(provider):
    print(f"\n{'='*30}")
    print(f"  {provider.upper()} OAuth Login")
    print(f"{'='*30}")
    flow = oauth.start_device_flow(provider)
    print(f"\n1. Visit: {flow.get('verification_uri')}")
    print(f"2. Enter code: {flow.get('user_code')}")
    print(f"3. Approve in browser")
    print(f"\nPolling for authorization...")
    device_code = flow.get("device_code")
    code_verifier = flow.get("code_verifier")
    interval = flow.get("interval", 5)

    for i in range(120):
        time.sleep(interval)
        result = oauth.poll_device_flow(provider, device_code, code_verifier)
        if result.get("status") == "success":
            global AUTH_TOKENS
            AUTH_TOKENS[provider] = result["token"]
            _save_tokens(AUTH_TOKENS)
            print(f"\n✓ Authenticated successfully!")
            print(f"Token saved to: {config.TOKENS_FILE}")
            return
        elif result.get("status") == "expired":
            print(f"\n✗ Code expired. Run 'python3 server.py login {provider}' again.")
            return
        elif result.get("status") == "error":
            print(f"\n✗ Error: {result.get('message')}")
            return
        print(".", end="", flush=True)
    print(f"\n✗ Timeout. Please try again.")

def main():
    if len(sys.argv) > 1:
        cmd = sys.argv[1]
        if cmd == "login":
            provider = sys.argv[2] if len(sys.argv) > 2 else None
            if not provider:
                print("Usage: python3 server.py login <github|qwen>")
                sys.exit(1)
            cli_oauth_login(provider)
            return
        if cmd == "status":
            tokens = _load_tokens()
            print("\n=== Provider Status ===")
            for p in config.OAUTH_CONFIGS.keys():
                tok = tokens.get(p)
                status = "✓ Authenticated" if tok and time.time() < tok.get("expires_at", 0) - 60 else "✗ Not authenticated"
                print(f"  {p}: {status}")
            return
        if cmd == "models":
            for pid, info in config.PROVIDER_CONFIGS.items():
                if PROVIDERS.get(pid, {}).get("enabled"):
                    for m in info["models"]:
                        print(f"  {pid}/{m}")
            return
        print(f"Commands: login, status, models")
        return

    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8080"))
    _log("INFO", f"Starting mini-oauth-proxy on http://{host}:{port}")
    server = ThreadingHTTPServer((host, port), ProxyHandler)
    print(f"mini-oauth-proxy on http://{host}:{port}")
    server.serve_forever()

if __name__ == "__main__":
    main()
