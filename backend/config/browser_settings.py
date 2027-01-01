"""File-backed test DB gives concurrent browser requests independent connections."""
from uuid import uuid4

from .settings import *  # noqa: F403

DATABASES = {
    "default": {
        **DATABASES["default"],
        "TEST": {"NAME": BASE_DIR / f"browser-{uuid4().hex}.sqlite3"},
    }
}

TKL_PROVIDER = "mock"
