from rest_framework.throttling import SimpleRateThrottle, UserRateThrottle


class _IPThrottle(SimpleRateThrottle):
    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class AuthThrottle(_IPThrottle):
    scope = "auth"


class OTPThrottle(_IPThrottle):
    scope = "otp"


class PublicChatThrottle(_IPThrottle):
    scope = "public_chat"


class AIThrottle(UserRateThrottle):
    scope = "ai"
