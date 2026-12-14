"""Development / local-server settings (SQLite by default)."""
from .base import *  # noqa: F401,F403
from .base import env, env_bool, env_list

DEBUG = env_bool("DEBUG", True)
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "*")  # allow LAN access (http://SERVER-IP:8000)
CORS_ALLOW_ALL_ORIGINS = True
