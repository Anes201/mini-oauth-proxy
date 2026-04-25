# mini-oauth-proxy

## Mission

Agent-first OAuth proxy tool that unifies multiple AI providers behind a single OpenAI-compatible API.
Build by AI, for AI agents. Zero config, auto-auth, always works.

## For Agents (How to Use)

### Quick Start

```bash
# 1. Start server (if not running)
python3 server.py &

# 2. Make request (any OpenAI-compatible client works)
curl -s -X POST http://127.0.0.1:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"auto","messages":[{"role":"user","content":"hello"}]}'
```

### CLI Commands

```bash
# Check status
python3 server.py status

# Login (OAuth)
python3 server.py login github
python3 server.py login qwen

# List models
python3 server.py models
```

### Integration with Claude Code / OpenCode

```bash
# In opencode.json:
{
  "model": "myproxy/auto",
  "provider": {
    "myproxy": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "Mini OAuth Proxy",
      "options": {
        "baseURL": "http://127.0.0.1:8080/v1"
      }
    }
  }
}
```

Or via environment:
```bash
ANTHROPIC_BASE_URL=http://127.0.0.1:8080/v1 opencode run "your prompt"
```

## Architecture

### Files

| File | Purpose |
|-----|---------|
| `server.py` | Main proxy (single file, stdlib only) |
| `~/.config/mini-oauth-proxy/tokens.json` | Persisted OAuth tokens |
| `~/.config/mini-oauth-proxy/state.json` | Provider enable/disable state |
| `~/.config/mini-oauth-proxy/proxy.log` | Request logs |

### Code Layout (server.py)

```
Lines 1-50     Imports, configs
Lines 50-100   OAuth device code flow
Lines 100-180  Token management
Lines 180-250  Provider runners
Lines 250-350  HTTP handler
Lines 350-450  Main() & CLI commands
Lines 450+      State management
```

### Adding a New Provider

1. Add config to `OAUTH_CONFIGS` (line ~20)
2. Add runner function: `def run_<provider>(model, prompt)` (line ~200)
3. Add to `RUNNERS` dict (line ~250)
4. Add to `PROVIDER_CONFIGS` (line ~180)

### OAuth Flow

```
Provider API
    |
    v
OAuth device code (PKCE) --> browser --> user approves
    |
    v
Polling (/token) <-- access_token
    |
    v
Token persisted to ~/.config/mini-oauth-proxy/tokens.json
```

## Models (Priority Order)

### auto fallback chain:
1. kiro/claude-sonnet-4.5 (best overall)
2. github/claude-sonnet-4.6
3. github/gpt-4.1
4. kiro/glm-5
5. gemini/gemini-3.1-pro-preview
6. gemini/gemini-3-pro-preview
7. gemini/gemini-2.5-pro
8. gemini/gemini-2.5-flash (fallback)

Only headless-available providers in auto chain.

## Provider-Specific Notes

### kiro (AWS CodeWhisperer)
- Requires `kiro-cli` installed
- Auth via: `kiro-cli login` (browser)
- Headless: Yes (CLI-based)

### gemini (Google AI API)
- Requires `GEMINI_API_KEY` env var
- Auth: None (API key)
- Headless: Yes (direct HTTP)

### github (GitHub Copilot)
- OAuth device code flow supported
- Or set `COPILOT_TOKEN` env var
- Headless: Yes (oauth token or env var)

### qwen (Qwen)
- OAuth broken (requires Aliyun CAPTCHA)
- Requires `QWEN_TOKEN` env var
- Headless: No

## Troubleshooting

### Logs
```bash
tail -f ~/.config/mini-oauth-proxy/proxy.log
```

### Common Errors

| Error | Cause | Fix |
|-------|-------|-----|
| `401` | Token expired/empty | Run `python3 server.py login github` |
| `502` | All providers failed | Check logs for specific error |
| Connection refused | Server not running | Start: `python3 server.py &` |

### Health Check
```bash
curl http://127.0.0.1:8080/health
```

## For Contributors

### To Add a Provider

1. Check `OAUTH_CONFIGS` structure (line ~20)
2. Implement `run_<provider>` function (follow pattern around line 200)
3. Add to `RUNNERS` dict
4. Add models to `PROVIDER_CONFIGS`
5. Test: `python3 server.py status`

### Testing
```bash
# Quick test
curl -s -X POST http://127.0.0.1:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"auto","messages":[{"role":"user","content":"hi"}]}'

# Streaming test
curl -s -X POST http://127.0.0.1:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"auto","messages":[{"role":"user","content":"hi"}],"stream":true}'
```

### Code Style
- No external dependencies (stdlib only)
- Simple, readable, debuggable
- Log everything (use `_log()` function)
- Single file for main logic