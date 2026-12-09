"""Leitor falso com DRE sintética (3 filiais × 36 meses) para testes offline."""

from __future__ import annotations

from datetime import date
from decimal import Decimal as D
from typing import Any

from dre_ai.config import Configuracao

FILIAIS = {"01": "São Paulo", "02": "Rio de Janeiro", "03": "Florianópolis"}
DESCRICOES = {
    1: "RECEITA OPERACIONAL BRUTA", 2: "(-) DEDUÇÕES DA RECEITA BRUTA",
    3: "= RECEITA OPERACIONAL LÍQUIDA", 4: "(-) CUSTOS DAS MERCADORIAS E SERVIÇOS",
    5: "= MARGEM DE CONTRIBUIÇÃO", 6: "(-) DESPESAS OPERACIONAIS",
    7: "RESULTADO FINANCEIRO", 8: "= EBITDA", 9: "(-) DEPRECIAÇÃO E AMORTIZAÇÃO",
    10: "OUTRAS RECEITAS E DESPESAS", 11: "= EBIT", 12: "(-) PROVISÃO PARA IR E CSLL",
    13: "= RESULTADO LÍQUIDO DO EXERCÍCIO",
}
ANALITICAS = {1: D("1000"), 2: D("-100"), 4: D("-500"), 6: D("-200"),
              7: D("-10"), 9: D("-5"), 10: D("-5"), 12: D("-20")}
FIM_REALIZADO = date(2023, 5, 1)
MESES = [date(a, m, 1) for a in (2021, 2022, 2023) for m in range(1, 13)]


def _valores(fator: D) -> dict[int, D | None]:
    v: dict[int, D | None] = {o: x * fator for o, x in ANALITICAS.items()}
    v[3] = v[1] + v[2]
    v[5] = v[3] + v[4]
    v[13] = v[5] + v[6] + v[7] + v[9] + v[10] + v[12]
    v[8] = v[11] = None
    return v


def linhas_dre() -> list[dict[str, Any]]:
    linhas = []
    for cod, nome in FILIAIS.items():
        for mes in MESES:
            real = _valores(D("1.1") if cod == "01" else D("0.9"))
            orc, prev = _valores(D("1")), _valores(D("1.05"))
            for ordem, descricao in DESCRICOES.items():
                linhas.append(dict(
                    cod_filial=cod, filial=nome, competencia=mes, ano=mes.year,
                    ordem_dre=ordem, descricao_dre=descricao, subtotal=ordem in (3, 5, 8, 11, 13),
                    realizado=real[ordem] if mes <= FIM_REALIZADO else None,
                    orcado=orc[ordem], previsto=prev[ordem],
                ))
    return linhas


class LeitorFalso:
    def __init__(self) -> None:
        self.configuracao = Configuracao(
            databricks_profile="teste",
            databricks_http_path="/sql/1.0/warehouses/abc123",
            catalogo="workspace",
            DRE_AI_SCHEMA="gold",
        )
        self.consultas: list[tuple[str, dict]] = []
        self._dre = linhas_dre()

    def consultar(self, sql: str, parametros: dict | None = None) -> list[dict[str, Any]]:
        parametros = parametros or {}
        self.consultas.append((sql, parametros))
        if "dim_filial" in sql:
            return [{"cod_filial": c, "filial": n} for c, n in FILIAIS.items()]
        if "vw_dre_comparativo" in sql and "vw_financeiro" not in sql:
            filiais = {v for k, v in parametros.items() if k.startswith("filial_")}
            return [
                l for l in self._dre
                if parametros["inicio"] <= l["competencia"] <= parametros["fim"]
                and (not filiais or l["cod_filial"] in filiais)
            ]
        raise NotImplementedError(sql[:60])
