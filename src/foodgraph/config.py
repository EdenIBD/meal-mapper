"""Small, secret-safe runtime configuration boundary."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit


DEMO_DATABASE = "foodgraph"
DEFAULT_EMBEDDING_MODEL = "nomic-embed-text"


class ConfigError(ValueError):
    """Raised when required runtime configuration is missing or unsafe."""


def require_demo_database(database: str) -> str:
    """Reject accidental access to any database outside the local demo target."""

    if database != DEMO_DATABASE:
        raise ConfigError(
            f"NEO4J_DATABASE must be {DEMO_DATABASE!r} for FoodGraph commands"
        )
    return database


def _find_dotenv(start: Path | None) -> Path | None:
    current = (start or Path.cwd()).resolve()
    if current.is_file():
        current = current.parent
    for directory in (current, *current.parents):
        candidate = directory / ".env"
        if candidate.is_file():
            return candidate
    return None


@dataclass(frozen=True, slots=True)
class Settings:
    """Configuration shared by graph, retrieval, and notebook code.

    Secret fields are intentionally omitted from ``repr``. Tests and callers may
    inject an environment mapping; doing so never searches for or reads ``.env``.
    """

    neo4j_uri: str
    neo4j_user: str
    neo4j_password: str = field(repr=False)
    database: str = DEMO_DATABASE
    llm_endpoint: str | None = None
    llm_api_key: str | None = field(default=None, repr=False)
    llm_model: str | None = None
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
    allow_docker_service_host: bool = False

    def __post_init__(self) -> None:
        missing = [
            name
            for name, value in (
                ("NEO4J_URI", self.neo4j_uri),
                ("NEO4J_USER", self.neo4j_user),
                ("NEO4J_PASSWORD", self.neo4j_password),
                ("NEO4J_DATABASE", self.database),
            )
            if not value
        ]
        if missing:
            raise ConfigError("missing required configuration: " + ", ".join(missing))
        parsed_uri = urlsplit(self.neo4j_uri)
        if parsed_uri.username is not None or parsed_uri.password is not None:
            raise ConfigError(
                "NEO4J_URI must not contain embedded credentials; use NEO4J_USER and "
                "NEO4J_PASSWORD"
            )
        allowed_hosts = {
            "localhost",
            "127.0.0.1",
            "::1",
        }
        if self.allow_docker_service_host:
            allowed_hosts.add("neo4j")
        if (
            parsed_uri.scheme not in {"neo4j", "bolt"}
            or parsed_uri.hostname not in allowed_hosts
        ):
            raise ConfigError(
                "NEO4J_URI must target a local Neo4j instance for FoodGraph commands"
            )
        require_demo_database(self.database)

    @classmethod
    def from_env(
        cls,
        start: Path | None = None,
        *,
        environ: Mapping[str, str] | None = None,
    ) -> "Settings":
        """Load settings, optionally searching upward for a local ``.env`` file."""

        if environ is None:
            dotenv_path = _find_dotenv(start)
            if dotenv_path is not None:
                from dotenv import load_dotenv

                load_dotenv(dotenv_path=dotenv_path, override=False)
            values: Mapping[str, str] = os.environ
        else:
            values = environ

        def optional(*names: str) -> str | None:
            return next((values[name] for name in names if values.get(name)), None)

        required_names = (
            "NEO4J_URI",
            "NEO4J_USER",
            "NEO4J_PASSWORD",
        )
        missing = [name for name in required_names if not values.get(name)]
        if missing:
            raise ConfigError("missing required configuration: " + ", ".join(missing))

        return cls(
            neo4j_uri=values["NEO4J_URI"],
            neo4j_user=values["NEO4J_USER"],
            neo4j_password=values["NEO4J_PASSWORD"],
            database=values.get("NEO4J_DATABASE") or DEMO_DATABASE,
            llm_endpoint=optional("LLM_ENDPOINT", "OPENAI_BASE_URL"),
            llm_api_key=optional("LLM_API_KEY", "OPENAI_API_KEY"),
            llm_model=optional("LLM_MODEL", "OPENAI_MODEL"),
            embedding_model=optional("EMBEDDING_MODEL") or DEFAULT_EMBEDDING_MODEL,
            allow_docker_service_host=values.get("FOODGRAPH_DOCKER") == "1",
        )
