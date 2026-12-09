"""Configuração lida de variáveis de ambiente ou do arquivo .env (prefixo DRE_AI_)."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ = Path(__file__).resolve().parents[2]
_IDENTIFICADOR = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class Configuracao(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="DRE_AI_",
        env_file=RAIZ / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    databricks_profile: str = Field(description="Perfil do ~/.databrickscfg")
    databricks_http_path: str = Field(pattern=r"^/sql/1\.0/warehouses/[0-9a-f]+$")
    catalogo: str = "workspace"
    schema_: str = Field(default="gold", alias="DRE_AI_SCHEMA")

    @field_validator("catalogo", "schema_")
    @classmethod
    def _identificador_seguro(cls, valor: str) -> str:
        if not _IDENTIFICADOR.match(valor):
            raise ValueError(f"identificador inválido: {valor!r}")
        return valor

    def objeto(self, nome: str) -> str:
        """Nome totalmente qualificado de um objeto do schema."""
        if not _IDENTIFICADOR.match(nome):
            raise ValueError(f"identificador inválido: {nome!r}")
        return f"{self.catalogo}.{self.schema_}.{nome}"


@lru_cache(maxsize=1)
def obter_configuracao() -> Configuracao:
    return Configuracao()  # type: ignore[call-arg]
