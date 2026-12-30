# Part of the With FBraun project template.
# Author: František Braun <frantisek.braun95@gmail.com>
# Freely available as a template for building custom applications.

from functools import lru_cache
from pathlib import Path
from uuid import UUID

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/wfb_freelancer_db"

    # Application
    app_base_url: str = "http://localhost:8000"
    frontend_url: str = "http://localhost:3000"
    cors_enabled: bool = True
    cors_origins: list[str] = ["http://localhost:5173"]

    # Feature modules (see app/modules/) are deliberately NOT configured
    # here: which ones are mounted is set in the git-tracked
    # backend/modules.json, so it follows the branch rather than .env.

    # Authorization (auth.withfbraun.com)
    auth_url: str = "https://auth.withfbraun.com"
    auth_api_key: str = ""
    # Application ids whose access tokens this backend accepts (the token's
    # `azp` claim): our own application on the auth service, plus others of
    # the same group only if their tokens are really sent here. Every
    # application's tokens are signed with the same key, so this is what keeps
    # a token the user gave to another application out. A JSON list, like
    # cors_origins. Required: the application does not start while it is empty.
    auth_app_ids: list[UUID] = []

    # Contact form module (app/modules/kontaktni_formular) - recipient for
    # every submission; empty by default so a deployment that enables the
    # module without setting this fails loudly (see the module's router)
    # rather than silently mailing nobody.
    contact_mail: str = ""
    # Public contact details the module's page may show next to the form -
    # each only when set (the address of the form itself is shown only when
    # the module config's show_email is on). Links must be http(s) URLs;
    # anything else is left out of the page.
    contact_address: str = ""
    contact_github_url: str = ""
    contact_linkedin_url: str = ""

    # Event booking module (app/modules/event_booking) - where the notice about
    # each new booking goes; CONTACT_MAIL when empty, and nobody (with a
    # warning in the log) when both are.
    booking_notify_mail: str = ""

    # Tickets module (app/modules/tickets) - the IMAP mailbox it reads new
    # requests and customers' answers from. Reading is off while the host is
    # empty (the module then works from the form and the contact form only).
    # The password is a secret and, like every per-server value, lives in
    # .env. tickets_poll_seconds is the pause between two checks of the
    # mailbox; 0 turns the periodic check off (the "check now" button still
    # works). tickets_mailbox_address is the address customers' answers must
    # reach - it goes into Reply-To of every mail the module sends; when
    # empty, the IMAP username is used if it is an address, else MAIL_FROM.
    tickets_imap_host: str = ""
    tickets_imap_port: int = 993
    tickets_imap_ssl: bool = True
    tickets_imap_username: str = ""
    tickets_imap_password: str = ""
    tickets_imap_folder: str = "INBOX"
    tickets_poll_seconds: int = 120
    tickets_mailbox_address: str = ""

    # Stripe payment gate module (app/modules/stripe_payment_gate) - empty
    # by default; the module's endpoints fail loudly (503) until both keys
    # are set, rather than half-working. stripe_api_url is only overridden
    # by tests (respx) or a local fake - never point it anywhere else.
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_api_url: str = "https://api.stripe.com"

    # Email (SMTP)
    mail_username: str = ""
    mail_password: str = ""
    mail_from: str = "noreply@example.com"
    mail_from_name: str = ""
    mail_server: str = "smtp.example.com"
    mail_port: int = 587
    mail_starttls: bool = True
    mail_ssl_tls: bool = False
    mail_suppress_send: bool = False

    # Uploads - files uploaded through modules (e.g. the articles module's
    # images), each module in its own subfolder. Relative paths resolve
    # against backend/. A production .env must point somewhere that survives
    # a deploy - see scripts/upgrade.sh's backend/ wipe-and-recreate.
    uploads_dir: str = "./uploads"

    # Logging
    logging_level: str = "INFO"
    logging_dir: str = "logs"
    logging_filename: str = "app.log"
    logging_days_history: int = 5
    logging_message_format: str = r"%(asctime)s %(levelname)s\t- %(module)s.%(funcName)s: %(message)s"


@lru_cache
def get_settings() -> Settings:
    """Build and cache the Settings singleton for the process lifetime.

    Because this is cached, a running process never picks up .env changes
    without a restart - `uvicorn --reload` only watches .py files, not .env.
    """
    return Settings()
