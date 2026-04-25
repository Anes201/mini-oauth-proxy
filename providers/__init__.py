import json
import os
import re
import subprocess
import urllib.error
import urllib.request
import urllib.parse

def run_kiro(model, prompt, timeout=120):
    r = subprocess.run(
        ["kiro-cli", "chat", "--no-interactive", prompt, "--model", model],
        capture_output=True, text=True, timeout=timeout, check=False
    )
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or r.stdout.strip() or "kiro failed")
    output = r.stdout.strip()
    output = re.sub(r"\x1b\[[0-9;]*[a-zA-Z]", "", output)
    output = re.sub(r"^\s*>\s*", "", output, flags=re.MULTILINE)
    lines = [l for l in output.splitlines() if l.strip()]
    if not lines:
        raise RuntimeError("kiro empty response")
    return "\n".join(lines)

def run_kilo(model, prompt, timeout=120):
    r = subprocess.run(
        ["kilo", "run", prompt, "--model", model, "--pure"],
        capture_output=True, text=True, timeout=timeout, check=False
    )
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or r.stdout.strip() or "kilo failed")
    return r.stdout.strip()

def run_gemini(model, prompt, timeout=120):
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY not set")

    model_map = {
        "gemini-3.1-pro-preview": "gemini-2.5-pro",
        "gemini-3-pro-preview": "gemini-2.5-pro",
        "gemini-3-flash-preview": "gemini-2.5-flash",
    }
    model_id = model_map.get(model, model)

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent?key={api_key}"
    headers = {"Content-Type": "application/json"}
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.7,
            "maxOutputTokens": 8192,
        }
    }
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            result = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        raise RuntimeError(f"gemini api error: {e}")

    candidates = result.get("candidates", [])
    if not candidates:
        raise RuntimeError("gemini: no response")
    content = candidates[0].get("content", {}).get("parts", [])
    if not content:
        raise RuntimeError("gemini: empty content")
    return content[0].get("text", "") or ""

def run_github(model, prompt, timeout=120):
    import server
    if not model.startswith(("openai/", "claude-", "gpt-")):
        model = f"openai/{model}"
    token = server.get_github_token()
    if not token:
        raise RuntimeError("GitHub not authenticated. Run: python3 server.py login github")

    url = "https://models.github.ai/inference/chat/completions"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False
    }
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            result = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.fp.read().decode()
        raise RuntimeError(f"GitHub API error {e.code}: {body}")
    except Exception as e:
        raise RuntimeError(f"github api error: {e}")

    choices = result.get("choices", [])
    if not choices:
        raise RuntimeError("github: no response")
    return choices[0].get("message", {}).get("content", "") or ""

def run_qwen(model, prompt, timeout=120):
    token = os.getenv("QWEN_TOKEN")
    if not token:
        raise RuntimeError("QWEN_TOKEN not set - set via environment variable")

    model_map = {"qwen3-plus": "qwen-plus", "qwen3-coder-next": "qwen-coder-next"}
    model_id = model_map.get(model, model)

    url = "https://chat.qwen.ai/api/v1/chat/completions"
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    body = {"model": model_id, "messages": [{"role": "user", "content": prompt}]}
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            result = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        raise RuntimeError(f"qwen api error: {e}")
    choices = result.get("choices", [])
    if not choices:
        raise RuntimeError("qwen: no response")
    return choices[0].get("message", {}).get("content", "") or ""

RUNNERS = {
    "kiro": run_kiro,
    "gemini": run_gemini,
    "github": run_github,
    "kilo": run_kilo,
    "qwen": run_qwen,
}
