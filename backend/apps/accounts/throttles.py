import hashlib

from rest_framework.throttling import SimpleRateThrottle


class UsernameRateThrottle(SimpleRateThrottle):
    """Rate-limit login attempts per normalized username, in addition to IP limits."""

    scope = "login_username"

    def get_cache_key(self, request, view):
        username = request.data.get("username")
        if not isinstance(username, str) or not username.strip():
            return None

        normalized = username.strip().casefold()
        ident = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
        return self.cache_format % {
            "scope": self.scope,
            "ident": ident,
        }
