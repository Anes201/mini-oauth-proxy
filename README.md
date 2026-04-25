# mini-oauth-proxy

Lightweight OpenAI-compatible proxy that routes requests to CLI-based OAuth providers (Gemini CLI, Claude Code, Kimi, etc.).

## Quick Start

```bash
cd ~/dev/mini-oauth-proxy

# Run server
python3 server.py

# In another terminal, test
curl http://127.0.0.1:8080/health
curl http://127.0.0.1:8080/v1/models

# Chat request
curl -X POST http://127.0.0.1:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"gemini/gemini-2.5-flash","messages":[{"role":"user","content":"Hello"}]}'
```

## Env vars

| Variable | Default | Description |
|----------|---------|-------------|
| `PROXY_API_KEY` | (none) | If set, requires `Authorization: Bearer <key>` |
| `PROXY_PORT` | `8080` | Port to listen on |
| `PROXY_HOST` | `0.0.0.0` | Host to bind to |
| `PROXY_DATA_DIR` | `~/.mini-oauth-proxy` | Where tokens are stored |

## Adding New Providers

Each provider lives in `adapters.py` as a class extending `ProviderAdapter`.

### Step 1: Create the class

```python
class NewProviderAdapter(ProviderAdapter):
    def __init__(self, data_dir):
        super().__init__("newprovider", "newprovider", data_dir)

    def invoke(self, model, messages, stream):
        if stream:
            return {"error": {"message": "streaming not supported", "type": "invalid_request_error"}}
        prompt = self._build_prompt(messages)
        result = subprocess.run(
            ["newprovider-cli", "-p", prompt],
            capture_output=True, text=True, timeout=120
        )
        return self._format_response(result.stdout)
```

### Step 2: Register it

In `adapters.py`, add to the `ADAPTERS` dict:

```python
ADAPTERS = {
    "gemini": GeminiAdapter,
    "kimi": KimiAdapter,
    "claude": ClaudeAdapter,
    "newprovider": NewProviderAdapter,  # add here
}
```

### Step 3: Add model to server.py

In the `do_GET` handler under `/v1/models`, add your models to the list:

```python
elif provider == "newprovider":
    models.extend([
        {"id": "newprovider/model-name", "object": "model", "created": 1234567890, "owned_by": "newprovider"},
    ])
```

### Step 4: Store OAuth token

Save the OAuth token to `~/.mini-oauth-proxy/newprovider.token`. The adapter reads it automatically.

### Step 5: Test

```bash
curl -X POST http://127.0.0.1:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"newprovider/model-name","messages":[{"role":"user","content":"test"}]}'
```

## Architecture

```
Request (OpenAI format) → server.py → ProviderAdapter → CLI binary → Provider API
```

Each adapter:
- Loads token from `~/.mini-oauth-proxy/<provider>.token`
- Builds prompt from `messages[]` array
- Spawns CLI subprocess
- Returns OpenAI-compatible JSON response