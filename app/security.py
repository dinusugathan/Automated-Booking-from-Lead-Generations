import os, hmac, hashlib, time
from fastapi import HTTPException

def secret(name):
    value = os.environ.get(name, "")
    if len(value) < 32:
        raise RuntimeError(f"{name} must contain at least 32 characters")
    return value

def sign(key, timestamp, body):
    return hmac.new(key.encode(), str(timestamp).encode() + b"." + body, hashlib.sha256).hexdigest()

def verify(name, timestamp, signature, body):
    try:
        stamp = int(timestamp)
        valid = abs(time.time() - stamp) <= 300
    except (ValueError, TypeError):
        valid = False
    if not valid or not hmac.compare_digest(sign(secret(name), timestamp, body), signature or ""):
        raise HTTPException(401, "Invalid or expired signature")

def digest(body):
    return hashlib.sha256(body).hexdigest()

def operator(key):
    if not hmac.compare_digest(secret("OPERATOR_KEY"), key or ""):
        raise HTTPException(401, "Unauthorized")
