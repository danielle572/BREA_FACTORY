"""Settings come from environment variables only (Railway variables in production). Names are listed in
ENV_VARIABLES.md. Nothing here is ever logged; values are read once at start."""
import os
from dataclasses import dataclass, field


DOOR_LANES = ("BREA3", "BOSS_REBUILD", "BREA_EXECUTIVE")
SUPPORT_APPS = ("boss", "brea3", "brea_executive", "site")


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


@dataclass
class Config:
    database_url: str = ""
    session_secret: str = ""
    owner_password_hash: str = ""          # made by tools/make_owner_hash.py (Dee runs it)
    agent_key_sha256: str = ""             # made by aurora_agent/agent.py --make-key (Dee runs it)
    intake_secrets: dict = field(default_factory=dict)       # source -> [current, previous]
    brea3_alert_url: str = ""
    factory_to_brea3_secret: list = field(default_factory=list)
    brea3_to_factory_secret: list = field(default_factory=list)
    anthropic_api_key: str = ""
    door_secrets: dict = field(default_factory=dict)          # lane -> [current, previous]  (DOOR_SECRET_<LANE>)
    door_answer_urls: dict = field(default_factory=dict)      # lane -> address for signed answers back
    support_secrets: dict = field(default_factory=dict)       # app -> [current, previous]  (SUPPORT_SECRET_<APP>)
    support_email_secret: list = field(default_factory=list)  # SUPPORT_EMAIL_SECRET (+ _PREVIOUS)
    environment: str = "local"             # local | production
    public_url: str = ""
    background: bool = True                # the alert sender + offline watcher; tests turn this off

    @property
    def secure_cookies(self) -> bool:
        return self.environment == "production"


def from_env() -> Config:
    def pair(name):
        return [v for v in (_env(name), _env(name + "_PREVIOUS")) if v]

    return Config(
        database_url=_env("DATABASE_URL"),
        session_secret=_env("SESSION_SECRET"),
        owner_password_hash=_env("OWNER_PASSWORD_HASH"),
        agent_key_sha256=_env("AGENT_KEY_SHA256").lower(),
        intake_secrets={"boss_hq": pair("INTAKE_SECRET_BOSS_HQ"), "brea_hq": pair("INTAKE_SECRET_BREA_HQ")},
        brea3_alert_url=_env("BREA3_ALERT_URL"),
        factory_to_brea3_secret=pair("FACTORY_TO_BREA3_SECRET"),
        brea3_to_factory_secret=pair("BREA3_TO_FACTORY_SECRET"),
        anthropic_api_key=_env("ANTHROPIC_API_KEY"),
        door_secrets={l: pair("DOOR_SECRET_" + l) for l in DOOR_LANES},
        door_answer_urls={l: _env("DOOR_ANSWER_URL_" + l) for l in DOOR_LANES},
        support_secrets={a: pair("SUPPORT_SECRET_" + a.upper()) for a in SUPPORT_APPS},
        support_email_secret=pair("SUPPORT_EMAIL_SECRET"),
        environment=_env("ENVIRONMENT", "local") or "local",
        public_url=_env("PUBLIC_URL"),
    )
