"""Normalização e match de termos de nicho."""

from __future__ import annotations

from core.bot_settings import Filters
from core.filter_terms import dedupe_termos
from worker.filters import _contem_alguma


def test_dedupe_remove_acento_e_curtos() -> None:
    assert dedupe_termos(["Sofá", "sofa", "ar", "TV", "panela", "  panela  "]) == [
        "Sofá",
        "panela",
    ]


def test_filters_normaliza_no_save() -> None:
    f = Filters(palavras_chave=["Jóias", "joias", "top", "ar", "air fryer"])
    assert f.palavras_chave == ["Jóias", "top", "air fryer"]


def test_termo_curto_exige_borda_direita() -> None:
    assert _contem_alguma("Top fitness feminino", ["top"]) == "top"
    assert _contem_alguma("Topazio natural", ["top"]) is None
    assert _contem_alguma("Aroma de lavanda", ["ar"]) is None


def test_prefixo_longo_mantido() -> None:
    assert _contem_alguma("Panelas antiaderente", ["panela"]) == "panela"
    assert _contem_alguma("Natalina decorada", ["natal"]) == "natal"
