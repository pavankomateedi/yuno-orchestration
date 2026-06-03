"""Environment-driven configuration. Single setup command stays true: with no env
set, the app runs locally on a SQLite file with a demo runtime (no API keys)."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from urllib.parse import quote

logger = logging.getLogger(__name__)


def _resolve_db_url() -> str:
    """Pick the database connection from the environment.

    Precedence: an explicit ``YUNO_DATABASE_URL`` wins; otherwise, if Postgres
    component vars are present (how the CDK injects RDS Secrets-Manager fields), a
    Postgres URL is assembled; otherwise empty → the SQLite ``db_path`` is used.
    User/password are URL-encoded because RDS-generated passwords contain symbols.
    """
    explicit = os.environ.get("YUNO_DATABASE_URL", "")
    if explicit:
        return explicit
    host = os.environ.get("YUNO_PG_HOST")
    if host:
        user = quote(os.environ.get("YUNO_PG_USER", "yuno"), safe="")
        password = quote(os.environ.get("YUNO_PG_PASSWORD", ""), safe="")
        port = os.environ.get("YUNO_PG_PORT", "5432")
        name = os.environ.get("YUNO_PG_DB", "yuno")
        return f"postgresql+psycopg://{user}:{password}@{host}:{port}/{name}"
    return ""


# Cross-origin callers allowed in dev (Vite). Prod is same-origin so needs none;
# override with YUNO_CORS_ORIGINS (comma-separated) for a custom dev/proxy setup.
_DEFAULT_CORS_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173")


@dataclass(frozen=True)
class Settings:
    db_path: str = "yuno.db"
    database_url: str = ""            # full SQLAlchemy URL; wins over db_path
    runtime: str = "demo"            # "demo" | "anthropic" | "openclaw"
    engine: str = "custom"           # "custom" | "langgraph" (durable/resumable)
    openclaw_workspace: str = ".openclaw-workspaces"
    seed: bool = True               # seed the DB with sample agents/workflows if empty
    slack_bot_token: str = ""       # xoxb-… ; enables real Slack send when set
    slack_app_token: str = ""       # xapp-… ; enables Socket Mode inbound when set
    # WhatsApp Cloud API. All four needed to fully enable send + verified inbound.
    wa_phone_number_id: str = ""    # business number id (in the Meta send URL)
    wa_access_token: str = ""       # Bearer token for the Graph API
    wa_verify_token: str = ""       # our secret echoed in the GET handshake
    wa_app_secret: str = ""         # signs inbound POSTs (X-Hub-Signature-256)
    cors_origins: tuple[str, ...] = _DEFAULT_CORS_ORIGINS

    @property
    def slack_enabled(self) -> bool:
        return bool(self.slack_bot_token and self.slack_app_token)

    @property
    def whatsapp_enabled(self) -> bool:
        """Outbound send is possible once we have a number id + access token."""
        return bool(self.wa_phone_number_id and self.wa_access_token)

    @property
    def db_connection(self) -> str:
        """The engine target — full URL (Postgres) or SQLite path."""
        return self.database_url or self.db_path

    @classmethod
    def from_env(cls) -> Settings:
        db_path = os.environ.get("YUNO_DB", "yuno.db")
        database_url = _resolve_db_url()
        # A common foot-gun: setting YUNO_DB while a Postgres source is also present.
        # The URL wins; warn loudly so data doesn't silently land in the wrong store.
        if database_url and "YUNO_DB" in os.environ:
            logger.warning(
                "Both YUNO_DB (%s) and a Postgres source are set; using the database "
                "URL and ignoring YUNO_DB.", db_path,
            )
        cors_env = os.environ.get("YUNO_CORS_ORIGINS", "")
        cors_origins = (
            tuple(o.strip() for o in cors_env.split(",") if o.strip())
            if cors_env
            else _DEFAULT_CORS_ORIGINS
        )
        return cls(
            db_path=db_path,
            database_url=database_url,
            runtime=os.environ.get("YUNO_RUNTIME", "demo").lower(),
            engine=os.environ.get("YUNO_ENGINE", "custom").lower(),
            openclaw_workspace=os.environ.get("YUNO_OPENCLAW_WORKSPACE", ".openclaw-workspaces"),
            seed=os.environ.get("YUNO_SEED", "1") not in ("0", "false", "False"),
            slack_bot_token=os.environ.get("YUNO_SLACK_BOT_TOKEN", ""),
            slack_app_token=os.environ.get("YUNO_SLACK_APP_TOKEN", ""),
            wa_phone_number_id=os.environ.get("YUNO_WA_PHONE_NUMBER_ID", ""),
            wa_access_token=os.environ.get("YUNO_WA_ACCESS_TOKEN", ""),
            wa_verify_token=os.environ.get("YUNO_WA_VERIFY_TOKEN", ""),
            wa_app_secret=os.environ.get("YUNO_WA_APP_SECRET", ""),
            cors_origins=cors_origins,
        )
