import base64
import hashlib
import json
import secrets
import time
import urllib.request
import urllib.parse
from pathlib import Path
import config

def _log(level, msg):
    from server import _log as server_log
    server_log(level, msg)

def _generate_code_verifier():
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode()

def _generate_code_challenge(verifier):
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()

def start_device_flow(provider, code_verifier=None):
    cfg = config.OAUTH_CONFIGS.get(provider)
    if not cfg:
        raise ValueError(f"Unknown provider: {provider}")

    if code_verifier is None:
        code_verifier = _generate_code_verifier()
    code_challenge = _generate_code_challenge(code_verifier)

    params = {
        "client_id": cfg["client_id"],
        "scope": cfg["scope"],
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    data = urllib.parse.urlencode(params).encode()
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    req = urllib.request.Request(cfg["device_url"], data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read().decode())
    except Exception as e:
        raise RuntimeError(f"device code error: {e}")

    return {
        "device_code": result.get("device_code"),
        "user_code": result.get("user_code"),
        "verification_uri": result.get("verification_uri"),
        "verification_uri_complete": result.get("verification_uri_complete"),
        "interval": result.get("interval", 5),
        "expires_in": result.get("expires_in", 300),
        "code_verifier": code_verifier,
    }

def poll_device_flow(provider, device_code, code_verifier):
    cfg = config.OAUTH_CONFIGS.get(provider)
    if not cfg:
        raise ValueError(f"Unknown provider: {provider}")

    data = urllib.parse.urlencode({
        "client_id": cfg["client_id"],
        "device_code": device_code,
        "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
        "code_verifier": code_verifier,
    }).encode()

    headers = {
        "Accept": "application/json",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    req = urllib.request.Request(cfg["token_url"], data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read().decode())
    except Exception as e:
        raise RuntimeError(f"token poll error: {e}")

    if "error" in result:
        error = result.get("error")
        if error == "authorization_pending":
            return {"status": "pending"}
        if error == "expired_token":
            return {"status": "expired"}
        if error == "slow_down":
            return {"status": "slow_down"}
        return {"status": "error", "message": error}

    expires_in = result.get("expires_in", 3600)
    return {
        "status": "success",
        "token": {
            "access_token": result.get("access_token"),
            "refresh_token": result.get("refresh_token"),
            "expires_at": time.time() + expires_in,
        }
    }
