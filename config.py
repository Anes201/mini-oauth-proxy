import os
from pathlib import Path

CONFIG_DIR = Path(os.getenv("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))) / "mini-oauth-proxy"
CONFIG_DIR.mkdir(parents=True, exist_ok=True)
TOKENS_FILE = CONFIG_DIR / "tokens.json"
STATE_FILE = CONFIG_DIR / "state.json"
LOG_FILE = CONFIG_DIR / "proxy.log"

OAUTH_CONFIGS = {
    "github": {
        "device_url": "https://github.com/login/device/code",
        "token_url": "https://github.com/login/oauth/access_token",
        "client_id": "Iv1.b507a08c87ecfe98",
        "scope": "read:user chat:write",
    },
    "qwen": {
        "device_url": "https://chat.qwen.ai/api/v1/oauth2/device/code",
        "token_url": "https://chat.qwen.ai/api/v1/oauth2/token",
        "client_id": "f0304373b74a44d2b584a3fb70ca9e56",
        "scope": "openid profile email model.completion",
    },
}

PROVIDER_CONFIGS = {
    "kiro": {
        "enabled": True,
        "models": ["claude-sonnet-4.5", "glm-5"],
        "headless": True,
    },
    "gemini": {
        "enabled": True,
        "models": [
            "gemini-3.1-pro-preview",
            "gemini-3-pro-preview",
            "gemini-3-flash-preview",
            "gemini-2.5-pro",
            "gemini-2.5-flash",
        ],
        "headless": True,
    },
    "github": {
        "enabled": True,
        "models": [
            "openai/gpt-5",
            "openai/gpt-5-mini",
            "openai/o3",
            "openai/o4-mini",
            "openai/gpt-4.1",
            "claude-sonnet-4.6",
            "claude-opus-4.6",
        ],
        "headless": True,
        "oauth_flow": "device_code",
    },
    "qwen": {
        "enabled": True,
        "models": ["qwen3-plus", "qwen3-coder-next"],
        "headless": True,
        "oauth_flow": "device_code",
    },
    "kilo": {
        "enabled": False,
        "models": ["glm-5"],
        "headless": False,
    },
}

AUTO_MODEL_FALLBACK = [
    ("github", "openai/gpt-5"),
    ("github", "openai/o3"),
    ("github", "openai/o4-mini"),
    ("github", "openai/gpt-4.1"),
    ("github", "claude-sonnet-4.6"),
    ("kiro", "claude-sonnet-4.5"),
    ("kiro", "glm-5"),
    ("gemini", "gemini-3.1-pro-preview"),
    ("gemini", "gemini-3-pro-preview"),
    ("gemini", "gemini-2.5-pro"),
    ("gemini", "gemini-2.5-flash"),
]
