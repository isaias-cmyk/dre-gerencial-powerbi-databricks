"""Acesso somente leitura ao Databricks SQL Warehouse.

A autenticação usa o perfil do Databricks CLI (OAuth); nenhum token é gravado
no projeto. Só são aceitas instruções SELECT/WITH sem ';'.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from .config import Configuracao, obter_configuracao

_INICIO_PERMITIDO = re.compile(r"^\s*(select|with)\b", re.IGNORECASE)
_PALAVRAS_PROIBIDAS = re.compile(
    r"\b(insert|update|delete|merge|drop|create|alter|truncate|grant|revoke|"
    r"copy|put|call|optimize|vacuum|refresh|msck|use|set|reset)\b",
    re.IGNORECASE,
)


class ConsultaNaoPermitida(ValueError):
    """SQL rejeitado pela guarda de somente leitura."""


def validar_somente_leitura(sql: str) -> None:
    if ";" in sql:
        raise ConsultaNaoPermitida("';' não é permitido (uma instrução por vez)")
    if not _INICIO_PERMITIDO.match(sql):
        raise ConsultaNaoPermitida("somente SELECT ou WITH")
    proibida = _PALAVRAS_PROIBIDAS.search(sql)
    if proibida:
        raise ConsultaNaoPermitida(f"palavra não permitida: {proibida.group(0)}")


class LeitorDatabricks:
    """Executa consultas parametrizadas; reutiliza uma conexão por instância."""

    def __init__(self, configuracao: Configuracao | None = None) -> None:
        self.configuracao = configuracao or obter_configuracao()
        self._conexao: Any = None

    def _conectar(self) -> Any:
        from databricks import sql
        from databricks.sdk.core import Config

        sdk = Config(profile=self.configuracao.databricks_profile)
        host = urlparse(sdk.host).hostname or sdk.host
        return sql.connect(
            server_hostname=host,
            http_path=self.configuracao.databricks_http_path,
            credentials_provider=lambda: sdk.authenticate,
        )

    def consultar(
        self, sql: str, parametros: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        """Retorna linhas como dicionários, preservando None e Decimal."""
        validar_somente_leitura(sql)
        if self._conexao is None:
            self._conexao = self._conectar()
        with self._conexao.cursor() as cursor:
            cursor.execute(sql, parametros or {})
            colunas = [d[0] for d in cursor.description]
            return [dict(zip(colunas, linha)) for linha in cursor.fetchall()]

    def fechar(self) -> None:
        if self._conexao is not None:
            self._conexao.close()
            self._conexao = None

    def __enter__(self) -> "LeitorDatabricks":
        return self

    def __exit__(self, *_: object) -> None:
        self.fechar()
