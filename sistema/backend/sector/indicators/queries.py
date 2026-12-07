"""Implementação PostgreSQL de consultas estritamente parametrizadas sobre Views oficiais."""

from __future__ import annotations

from typing import Any

from django.db import connection


class PostgresIndicatorQueryPort:
    """Executa consultas SQL parametrizadas exclusivamente sobre Views autorizadas."""

    def fetch_scalar_metrics(self, sql: str, params: list[Any]) -> dict[str, Any]:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            row = cursor.fetchone()
            if row is None:
                return {}
            columns = [col[0] for col in cursor.description]
            return dict(zip(columns, row))

    def fetch_grouped_metrics(self, sql: str, params: list[Any]) -> list[dict[str, Any]]:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            columns = [col[0] for col in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
