"""Pipeline de execucao: PDFs de Boletins de Servico -> tabela consolidada de atos.

Uso:
    python -m boletins list
    python -m boletins run                       # todas as etapas
    python -m boletins run --from llm_extract    # a partir de uma etapa
    python -m boletins run --only export_table   # etapas especificas
    python -m boletins run --dry-run             # so mostra o plano
"""
from __future__ import annotations

import argparse
import shutil
import sys
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Stage:
    name: str
    description: str
    run: Callable[[dict], None]


def _p(cfg: dict, key: str) -> str:
    return str((ROOT / cfg["paths"][key]).resolve())


# Imports dentro das funcoes: etapas leves nao exigem as dependencias das pesadas (ex.: langchain).
def _extract_third_part(cfg):
    from .stages.extract_third_part import processar_diretorios

    processar_diretorios(_p(cfg, "pdfs"), _p(cfg, "terceira_parte"), _p(cfg, "consolidado"))


def _extract_dates(cfg):
    from .stages.extract_dates import processar_pdfs, salvar_csv

    out = Path(_p(cfg, "datas_csv"))
    out.parent.mkdir(parents=True, exist_ok=True)
    salvar_csv(processar_pdfs(_p(cfg, "pdfs")), str(out))


def _llm_extract(cfg):
    from .stages.llm_extract import processar_lote_jsons

    processar_lote_jsons(
        _p(cfg, "terceira_parte"), _p(cfg, "estruturado"), cfg.get("llm", {}).get("modelo")
    )


def _normalize_bs(cfg):
    from .stages.normalize_bs import processar_pasta

    shutil.copytree(_p(cfg, "estruturado"), _p(cfg, "normalizado"), dirs_exist_ok=True)
    processar_pasta(Path(_p(cfg, "normalizado")))


def _fill_dates(cfg):
    from .stages.fill_dates import processar_pasta_jsons

    shutil.copytree(_p(cfg, "normalizado"), _p(cfg, "enriquecido"), dirs_exist_ok=True)
    processar_pasta_jsons(_p(cfg, "enriquecido"), _p(cfg, "datas_csv"))


def _filter_people(cfg):
    from .stages.filter_people import filtrar_pessoas_identificadas

    filtrar_pessoas_identificadas(_p(cfg, "enriquecido"), _p(cfg, "pessoas"))


def _export_table(cfg):
    from .stages.export_table import converter_jsons_para_tabela

    converter_jsons_para_tabela(_p(cfg, "pessoas"), _p(cfg, "tabela_csv"), _p(cfg, "tabela_xlsx"))


# Ordem de execucao. extract_dates depende so dos PDFs, mas precisa rodar antes de fill_dates.
STAGES: list[Stage] = [
    Stage("extract_third_part", "PDF -> JSON com o texto da 3a parte de cada BS", _extract_third_part),
    Stage("extract_dates", "PDF -> CSV com a data de cada BS", _extract_dates),
    Stage("llm_extract", "Texto da 3a parte -> atos estruturados (LLM via Ollama)", _llm_extract),
    Stage("normalize_bs", "Normaliza e valida o campo 'bs' de cada ato", _normalize_bs),
    Stage("fill_dates", "Preenche 'data_bs' usando o CSV de datas", _fill_dates),
    Stage("filter_people", "Remove atos sem pessoa identificada", _filter_people),
    Stage("export_table", "JSONs -> tabela consolidada (CSV + XLSX)", _export_table),
]
NAMES = [s.name for s in STAGES]


def select(only: list[str] | None, start: str | None, stop: str | None) -> list[Stage]:
    if only:
        bad = [n for n in only if n not in NAMES]
        if bad:
            raise SystemExit(f"Etapa desconhecida: {', '.join(bad)}. Opcoes: {', '.join(NAMES)}")
        return [s for s in STAGES if s.name in only]
    i = NAMES.index(start) if start else 0
    j = NAMES.index(stop) if stop else len(STAGES) - 1
    return STAGES[i : j + 1]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="boletins")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="lista as etapas")
    r = sub.add_parser("run", help="executa a pipeline")
    r.add_argument("--config", default=str(ROOT / "config.toml"))
    r.add_argument("--from", dest="start", choices=NAMES)
    r.add_argument("--to", dest="stop", choices=NAMES)
    r.add_argument("--only", nargs="+", metavar="ETAPA")
    r.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)

    if a.cmd == "list":
        for i, s in enumerate(STAGES, 1):
            print(f"{i}. {s.name:<20} {s.description}")
        return 0

    with open(a.config, "rb") as f:
        cfg = tomllib.load(f)
    plan = select(a.only, a.start, a.stop)
    print("Plano:", " -> ".join(s.name for s in plan))
    if a.dry_run:
        return 0

    for s in plan:
        print(f"\n=== [{s.name}] {s.description} ===", flush=True)
        t0 = time.time()
        try:
            s.run(cfg)
        except Exception as e:  # noqa: BLE001
            print(f"\n[FALHA] {s.name}: {e}", file=sys.stderr)
            return 1
        print(f"=== [{s.name}] ok em {time.time() - t0:.1f}s ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
