"""Testes de fumaca das funcoes puras e da selecao de etapas (nao exigem LLM)."""
from boletins.pipeline import NAMES, select
from boletins.stages.fill_dates import normalizar_numero_bs
from boletins.stages.filter_people import normalizar_nome
from boletins.stages.normalize_bs import normalizar_bs


def test_normalizar_bs():
    assert normalizar_bs("Boletim de Serviço 110, de 16/06/2026") == "BS nº 110, de 16/06/2026"
    assert normalizar_bs("BS n° 78 de 27-04-22") == "BS nº 078, de 27/04/2022"


def test_normalizar_nome():
    assert normalizar_nome(" Não Identificado ") == "nao identificado"


def test_numero_bs():
    assert normalizar_numero_bs("bs2") == "002"


def test_select_range():
    assert [s.name for s in select(None, "normalize_bs", "fill_dates")] == [
        "normalize_bs",
        "fill_dates",
    ]
    assert [s.name for s in select(None, None, None)] == NAMES
