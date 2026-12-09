"""Snapshot do modo demonstração: integridade (offline) e equivalência (integração)."""

import shutil
from datetime import date
from decimal import Decimal

import pytest

from dre_ai.ferramentas import CatalogoDRE
from dre_ai.schemas import Cenario, Filtros
from dre_ai.snapshot import PASTA_PADRAO, LeitorSnapshot, SnapshotInvalido


@pytest.fixture(scope="module")
def catalogo_snapshot():
    return CatalogoDRE(LeitorSnapshot())


def test_snapshot_bate_controles_linha_13(catalogo_snapshot):
    rl = next(l for l in catalogo_snapshot.dre_periodo(Filtros()).linhas if l.ordem_dre == 13)
    assert (rl.realizado, rl.orcado, rl.previsto) == (
        Decimal("5038227.39"), Decimal("6622493.82"), Decimal("6157931.19"))


def test_snapshot_comparavel_c01(catalogo_snapshot):
    res = catalogo_snapshot.comparar_cenarios(Filtros(inicio=date(2023, 1, 1), fim=date(2023, 12, 1)))
    rl = next(l for l in res.linhas if l.ordem_dre == 13)
    assert (rl.realizado, rl.base) == (Decimal("819957.24"), Decimal("813676.11"))


def test_snapshot_adulterado_e_recusado(tmp_path):
    pasta = tmp_path / "snap"
    shutil.copytree(PASTA_PADRAO, pasta)
    (pasta / "filiais.parquet").write_bytes(b"adulterado")
    with pytest.raises(SnapshotInvalido, match="não confere"):
        LeitorSnapshot(pasta)


def test_snapshot_ausente(tmp_path):
    with pytest.raises(SnapshotInvalido, match="não encontrado"):
        LeitorSnapshot(tmp_path)


CHAMADAS = [
    ("cobertura_dados", {}),
    ("dre_periodo", {"filtros": Filtros(inicio=date(2022, 1, 1), fim=date(2022, 12, 1))}),
    ("comparar_cenarios", {"filtros": Filtros(filiais=("02",)), "base": Cenario.PREVISTO}),
    ("comparar_cenarios", {"filtros": Filtros(inicio=date(2023, 1, 1), fim=date(2023, 12, 1))}),
    ("evolucao_mensal", {"filtros": Filtros(filiais=("01", "03")), "ordem_dre": 5}),
    ("ranking_filiais", {"filtros": Filtros(inicio=date(2021, 1, 1), fim=date(2021, 12, 1)), "ordem_dre": 3}),
    ("maiores_desvios_conta", {"filtros": Filtros(inicio=date(2022, 1, 1), fim=date(2022, 12, 1)),
                               "sentido": "todas", "limite": 50}),
    ("maiores_desvios_conta", {"filtros": Filtros(filiais=("01",)), "ordem_dre": 6, "limite": 10}),
]


@pytest.mark.integracao
@pytest.mark.parametrize("ferramenta, args", CHAMADAS, ids=[c[0] for c in CHAMADAS])
def test_snapshot_igual_ao_databricks(catalogo_snapshot, ferramenta, args):
    from dre_ai.db import LeitorDatabricks

    with LeitorDatabricks() as leitor:
        ao_vivo = getattr(CatalogoDRE(leitor), ferramenta)(**args)
    demo = getattr(catalogo_snapshot, ferramenta)(**args)
    assert demo.model_dump(exclude={"rastreabilidade"}) == ao_vivo.model_dump(exclude={"rastreabilidade"})
    assert demo.rastreabilidade.sql == ao_vivo.rastreabilidade.sql
