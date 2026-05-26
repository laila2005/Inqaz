import hmac
import hashlib
import time
from fastapi import Request, HTTPException, Security
from fastapi.security.api_key import APIKeyHeader
from typing import Dict

# ── Header Configuration ──────────────────────────────────────────────────────
API_KEY_HEADER = APIKeyHeader(name="X-Inqaz-API-Key", auto_error=True)
SIGNATURE_HEADER = APIKeyHeader(name="X-Inqaz-Signature", auto_error=True)

# ── Local Registered Devices Memory Cache ─────────────────────────────────────
# In production, keys are loaded from the database 'device_keys' table.
# This local registry serves as a secure fallback and local testing deck.
DEVICE_REGISTRY: Dict[str, Dict[str, str]] = {
    "DEV-KEY-9948a2": {
        "device_id": "Pixel_9_Emulator_UUID",
        "secret_key": "inqaz_super_secret_shared_device_hash_key",
        "owner": "Paramedic Unit 42"
    },
    "DEV-KEY-112233": {
        "device_id": "Driver_Dashcam_UUID",
        "secret_key": "inqaz_driver_dashcam_secure_token_secret",
        "owner": "Highway Patrol Dashcam 3"
    }
}

# ── Sliding Window Rate Limiter Cache ─────────────────────────────────────────
# Maps API key to a list of request timestamps to enforce rate boundaries.
_rate_limit_cache: Dict[str, list[float]] = {}
RATE_LIMIT_FPS = 5.0  # Maximum frames per second per device
RATE_LIMIT_WINDOW = 2.0  # Duration window in seconds (max 10 frames in 2s)


async def validate_mobile_signature(request: Request) -> str:
    """
    FastAPI Security Dependency that validates mobile request authentication.
    
    1. Extracts API Key and HMAC Signature from request headers.
    2. Performs rate limit checks on the sending device.
    3. Performs constant-time HMAC-SHA256 signature verification of the raw body.
    """
    # 1. Retrieve required headers
    api_key = request.headers.get("X-Inqaz-API-Key")
    signature = request.headers.get("X-Inqaz-Signature")
    
    if not api_key or not signature:
        raise HTTPException(
            status_code=401,
            detail="Missing security headers: X-Inqaz-API-Key and X-Inqaz-Signature must be set."
        )
        
    # 2. Check Device Registry
    device = DEVICE_REGISTRY.get(api_key)
    if not device:
        # Check database registry table fallback if active (not fully seeded yet)
        raise HTTPException(
            status_code=401,
            detail="Unauthorized: Inqaz API Key is invalid or unregistered."
        )
        
    secret_key = device["secret_key"]
    
    # 3. Enforce Rate Limiting (Sliding Window)
    now = time.time()
    device_requests = _rate_limit_cache.setdefault(api_key, [])
    # Filter timestamps older than the sliding window
    device_requests[:] = [t for t in device_requests if now - t < RATE_LIMIT_WINDOW]
    
    if len(device_requests) >= (RATE_LIMIT_FPS * RATE_LIMIT_WINDOW):
        raise HTTPException(
            status_code=429,
            detail=f"Too Many Requests: Rate limit exceeded. Max {RATE_LIMIT_FPS} FPS."
        )
    # Log current timestamp
    device_requests.append(now)
    
    # 4. Verify Payload Signature
    # Extract raw request body bytes
    body_bytes = await request.body()
    
    # Compute expected SHA256 HMAC signature
    computed_sig = hmac.new(
        secret_key.encode("utf-8"),
        body_bytes,
        hashlib.sha256
    ).hexdigest()
    
    # Constant-time comparison to prevent timing attacks
    if not hmac.compare_digest(computed_sig, signature):
        raise HTTPException(
            status_code=401,
            detail="Unauthorized: HMAC payload signature verification failed. Request has been tampered with."
        )
        
    # Return device owner name for tracing
    return device["owner"]
