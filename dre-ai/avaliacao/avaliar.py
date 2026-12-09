"""Avaliação do agente com Ollama + Databricks reais.

Uso:  python avaliacao/avaliar.py [saida_dir] [regras|modelo]
Confere, para cada pergunta de `casos.py`: ferramenta, período, filiais, linha,
base, sentido e limite; origem do texto (modelo, determinístico, recusa) e
números rejeitados pela guarda. Grava resultados.json e resumo.md.
"""

from __future__ import annotations

import json
import sys
import time
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from casos import CASOS  # noqa: E402

from dre_ai.agente import MODELO_PADRAO, AgenteDRE  # noqa: E402
from dre_ai.db import LeitorDatabricks  # noqa: E402
from dre_ai.ferramentas import CatalogoDRE  # noqa: E402


def _conferir(caso: dict, r) -> list[str]:
    erros = []
    if "origem" in caso:
        aceitas = caso["origem"] if isinstance(caso["origem"], tuple) else (caso["origem"],)
        if r.origem_texto not in aceitas:
            erros.append(f"origem {r.origem_texto} (esperado {aceitas}; ferramenta {r.ferramenta})")
        return erros
    aceitas = caso["ferramenta"] if isinstance(caso["ferramenta"], tuple) else (caso["ferramenta"],)
    if r.ferramenta not in aceitas:
        return [f"ferramenta {r.ferramenta} (esperado {aceitas}; origem {r.origem_texto}: {r.texto[:80]})"]
    if r.chamada is None:
        return ["sem chamada"]
    args = r.chamada.argumentos
    f = args.get("filtros")
    for campo in ("inicio", "fim", "filiais"):
        if campo in caso and f is not None and getattr(f, campo) != caso[campo]:
            erros.append(f"{campo} {getattr(f, campo)} (esperado {caso[campo]})")
    if "ordem" in caso and args.get("ordem_dre") != caso["ordem"]:
        erros.append(f"ordem_dre {args.get('ordem_dre')} (esperado {caso['ordem']})")
    if "foco" in caso and r.chamada.foco_ordem != caso["foco"]:
        erros.append(f"foco {r.chamada.foco_ordem} (esperado {caso['foco']})")
    for campo in ("base", "sentido", "limite"):
        if campo in caso and campo in args and str(getattr(args[campo], "value", args[campo])) != str(caso[campo]):
            erros.append(f"{campo} {args[campo]} (esperado {caso[campo]})")
    return erros


def main() -> None:
    saida = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("avaliacao/saida")
    saida.mkdir(parents=True, exist_ok=True)
    registros = []
    with LeitorDatabricks() as leitor:
        redacao = sys.argv[2] if len(sys.argv) > 2 else "regras"
        agente = AgenteDRE(CatalogoDRE(leitor), redacao=redacao)
        agente.responder("Como ficou o lucro de 2022?")  # aquecimento (carrega o modelo)
        for i, caso in enumerate(CASOS, 1):
            t = time.perf_counter()
            try:
                r = agente.responder(caso["pergunta"])
                erros = _conferir(caso, r)
                registro = dict(
                    n=i, pergunta=caso["pergunta"], ok=not erros, erros=erros,
                    ferramenta=r.ferramenta, origem_texto=r.origem_texto,
                    numeros_rejeitados=list(r.numeros_rejeitados),
                    avaliacoes_rejeitadas=list(r.avaliacoes_rejeitadas),
                    intencao=r.intencao.model_dump(exclude_none=True) if r.intencao else None,
                    tempos={k: round(v, 1) for k, v in r.tempos.items()},
                    texto=r.texto,
                )
            except Exception as erro:  # registra e segue
                registro = dict(n=i, pergunta=caso["pergunta"], ok=False,
                                erros=[f"exceção {type(erro).__name__}: {erro}"])
            registro["segundos"] = round(time.perf_counter() - t, 1)
            registros.append(registro)
            print(f"{i:>2} {'OK ' if registro['ok'] else 'ERR'} {registro['segundos']:>6}s {caso['pergunta']}"
                  + ("" if registro["ok"] else f"  -> {registro['erros']}"), flush=True)

    total = len(registros)
    acertos = sum(r["ok"] for r in registros)
    narradas = [r for r in registros if r.get("origem_texto") in ("modelo", "regras")]
    pelo_modelo = sum(r["origem_texto"] == "modelo" for r in narradas)
    rejeitadas = sum(bool(r.get("numeros_rejeitados") or r.get("avaliacoes_rejeitadas")) for r in narradas)
    tempos = sorted(r["segundos"] for r in registros)
    resumo = dict(
        data=datetime.now().isoformat(timespec="seconds"), modelo=MODELO_PADRAO, redacao=redacao,
        total=total, acertos=acertos,
        narradas=len(narradas), texto_do_modelo_aceito=pelo_modelo,
        texto_do_modelo_rejeitado_pela_guarda=rejeitadas,
        mediana_segundos=tempos[total // 2], max_segundos=tempos[-1],
    )
    (saida / "resultados.json").write_text(
        json.dumps({"resumo": resumo, "casos": registros}, ensure_ascii=False, indent=1, default=str),
        encoding="utf-8",
    )
    linhas = [
        f"# Avaliação do agente — {resumo['data']}", "",
        f"Modelo `{MODELO_PADRAO}` (Ollama, CPU), redação `{redacao}`. Roteamento correto: **{acertos}/{total}**. "
        f"Respostas com dados: {len(narradas)}; texto do modelo aceito pelas guardas: "
        f"{pelo_modelo}; rejeitado e trocado pelo texto por regras: {rejeitadas}. "
        f"Tempo por pergunta: mediana {resumo['mediana_segundos']} s, máximo {resumo['max_segundos']} s.", "",
        "| # | Pergunta | OK | Ferramenta | Texto | s | Divergência |", "| ---: | --- | :---: | --- | --- | ---: | --- |",
    ]
    for r in registros:
        linhas.append(
            f"| {r['n']} | {r['pergunta']} | {'✅' if r['ok'] else '❌'} | {r.get('ferramenta') or '—'} | "
            f"{r.get('origem_texto', '—')} | {r['segundos']} | {'; '.join(r['erros']) or ''} |"
        )
    (saida / "resumo.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print(json.dumps(resumo, ensure_ascii=False))


if __name__ == "__main__":
    main()
