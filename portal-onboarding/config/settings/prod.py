"""Settings de produção (contêineres Docker/Kubernetes).

Toda configuração sensível vem obrigatoriamente do ambiente
(ConfigMap/Secret no Kubernetes).
"""

from .base import *  # noqa: F403
from .base import env

DEBUG = False

# Atrás do Ingress/proxy reverso, que termina o TLS.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = env.bool("SESSION_COOKIE_SECURE", default=True)
CSRF_COOKIE_SECURE = env.bool("CSRF_COOKIE_SECURE", default=True)
SECURE_CONTENT_TYPE_NOSNIFF = True
