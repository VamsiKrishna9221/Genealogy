"""PostgreSQL data access for Vendor Intelligence."""
from __future__ import annotations

import logging
import os
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent

load_dotenv(BACKEND_DIR / ".env")
load_dotenv(PROJECT_DIR / ".env")


class PostgresConfigError(RuntimeError):
    """Raised when PostgreSQL environment configuration is incomplete."""


class PostgresDatabaseService:
    """Small env-driven service for reading public.raw_articles."""

    CLIENT_LIST_SQL = """
        SELECT client_name AS name, COUNT(*)::int AS article_count
        FROM public.raw_articles AS r
        CROSS JOIN LATERAL jsonb_array_elements_text(
            CASE
                WHEN jsonb_typeof(r.clients) = 'array' THEN r.clients
                ELSE '[]'::jsonb
            END
        ) AS clients(client_name)
        WHERE btrim(client_name) <> ''
        GROUP BY client_name
        ORDER BY lower(client_name)
    """

    CLIENT_DETAILS_SQL = """
        SELECT *
        FROM public.raw_articles AS r
        WHERE EXISTS (
            SELECT 1
            FROM jsonb_array_elements_text(
                CASE
                    WHEN jsonb_typeof(r.clients) = 'array' THEN r.clients
                    ELSE '[]'::jsonb
                END
            ) AS clients(client_name)
            WHERE clients.client_name = %s
        )
        ORDER BY published_at DESC NULLS LAST, id DESC
    """

    def __init__(self) -> None:
        self.required_env = (
            "POSTGRES_HOST",
            "POSTGRES_PORT",
            "POSTGRES_DB",
            "POSTGRES_USER",
            "POSTGRES_PASSWORD",
        )

    def get_clients(self) -> List[Dict[str, Any]]:
        """Return unique client/vendor names flattened from raw_articles.clients."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(self.CLIENT_LIST_SQL)
                return [self._serialize_row(row) for row in cur.fetchall()]

    def get_articles_for_client(self, client_name: str) -> List[Dict[str, Any]]:
        """Return all raw_articles rows associated with the selected client/vendor."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(self.CLIENT_DETAILS_SQL, (client_name,))
                return [self._serialize_row(row) for row in cur.fetchall()]

    def _connect(self) -> psycopg.Connection:
        config = self._config()
        try:
            return psycopg.connect(
                host=config["host"],
                port=config["port"],
                dbname=config["dbname"],
                user=config["user"],
                password=config["password"],
                connect_timeout=config["connect_timeout"],
                row_factory=dict_row,
            )
        except Exception:
            logger.exception(
                "Failed to connect to PostgreSQL host=%s port=%s db=%s user=%s",
                config["host"],
                config["port"],
                config["dbname"],
                config["user"],
            )
            raise

    def _config(self) -> Dict[str, Any]:
        missing = [key for key in self.required_env if not os.getenv(key)]
        if missing:
            raise PostgresConfigError(
                "Missing PostgreSQL environment variables: " + ", ".join(missing)
            )

        try:
            port = int(os.environ["POSTGRES_PORT"])
            connect_timeout = int(os.getenv("POSTGRES_CONNECT_TIMEOUT", "10"))
        except ValueError as exc:
            raise PostgresConfigError(
                "POSTGRES_PORT and POSTGRES_CONNECT_TIMEOUT must be integers"
            ) from exc

        return {
            "host": os.environ["POSTGRES_HOST"],
            "port": port,
            "dbname": os.environ["POSTGRES_DB"],
            "user": os.environ["POSTGRES_USER"],
            "password": os.environ["POSTGRES_PASSWORD"],
            "connect_timeout": connect_timeout,
        }

    def _serialize_row(self, row: Dict[str, Any]) -> Dict[str, Any]:
        return {key: self._serialize_value(value) for key, value in row.items()}

    def _serialize_value(self, value: Any) -> Any:
        if isinstance(value, (datetime, date)):
            return value.isoformat()
        if isinstance(value, Decimal):
            return float(value)
        if isinstance(value, (list, tuple)):
            return [self._serialize_value(item) for item in value]
        if isinstance(value, dict):
            return {key: self._serialize_value(item) for key, item in value.items()}
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        return str(value)
