import hashlib


def generate_key(action: str, reference: str, prefix="FUELROUTE"):
    """Build a cache key, hashing the reference so that any text is safe to use."""
    return f"{prefix}:{action}:{hashlib.sha256(reference.encode()).hexdigest()}"
