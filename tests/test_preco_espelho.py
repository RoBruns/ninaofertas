"""Frete, cashback e mínimo de compra não viram preço (casos do Pega Oferta)."""

from __future__ import annotations

import pytest

from core.bot_settings import Filters
from core.platforms.base import OfertaCapturada
from worker.filters import extrair_precos_mensagem, ler_precos_mensagem, passa_filtros_espelho

# (mensagem, preço, preço antigo) — mesma tabela de tests/preco.test.mjs do Pega Oferta.
CASOS: list[tuple[str, float | None, float | None]] = [
    # Cashback
    ("Fone R$ 99,90 com R$ 10 de cashback", 99.9, None),
    ("Fone R$ 99,90 + R$ 10,00 em cashback", 99.9, None),
    ("R$ 10 cashback\nFone por R$ 99,90", 99.9, None),
    ("De R$ 199,90 por R$ 99,90 com R$ 10 de cashback", 99.9, 199.9),
    ("Fone R$ 99,90 com cashback de R$ 10", 99.9, None),
    ("Fone R$ 99,90 com cashback", 99.9, None),
    # Parcela
    ("R$ 199,90 ou 10x de R$ 19,99", 199.9, None),
    ("De R$ 299,90 por R$ 199,90", 199.9, 299.9),
    # Frete grátis não leva o preço junto
    ("Frete grátis por R$ 99,90", 99.9, None),
    ("Frete grátis! Apenas R$ 49,90", 49.9, None),
    ("De R$ 199,90 com frete grátis por R$ 99,90", 99.9, 199.9),
    ("Fone R$ 99,90 frete grátis", 99.9, None),
    # Valor colado no frete é frete
    ("Fone R$ 99,90 + frete R$ 12,00", 99.9, None),
    ("Fone R$ 99,90 frete: R$ 12,00", 99.9, None),
    ("Fone R$ 99,90 frete de R$ 12,00", 99.9, None),
    ("Fone R$ 99,90 frete - R$ 12,00", 99.9, None),
    ("Fone R$ 99,90 frete fixo R$ 12,00", 99.9, None),
    ("Fone R$ 99,90 frete sai por R$ 12,00", 99.9, None),
    ("Fone R$ 99,90 + frete a partir de R$ 12,00", 99.9, None),
    ("Fone R$ 99,90 (frete para SP R$ 15,00)", 99.9, None),
    ("Fone R$ 99,90 + frete por R$ 12,00", 99.9, None),
    # Preço na linha de baixo
    ("Fone com frete\nR$ 99,90", 99.9, None),
    ("Fone com frete grátis\nR$ 99,90", 99.9, None),
    # Pontuação ou frete incluso no meio: o valor é o preço
    ("Frete rápido, por apenas R$ 99,90", 99.9, None),
    ("Fone com frete incluso R$ 99,90", 99.9, None),
    ("Frete grátis | Fone R$ 79,90", 79.9, None),
    # Mínimo de compra
    ("Fone R$ 59,90 (frete grátis acima de R$ 79)", 59.9, None),
    # Tipo de frete + "por" é o preço
    ("Fone com frete Full por R$ 99,90", 99.9, None),
    ("Fone com frete Prime por R$ 99,90", 99.9, None),
    ("Fone com frete rápido por R$ 99,90", 99.9, None),
    ("Fone com frete FULL por R$ 99,90", 99.9, None),
    ("Fone com frete Full por apenas R$ 99,90", 99.9, None),
    ("Fone com frete Full por: R$ 99,90", 99.9, None),
    ("Fone com frete Full agora R$ 99,90", 99.9, None),
    ("Fone com frete expresso só R$ 99,90", 99.9, None),
    ("Fone com frete Full hoje por R$ 99,90", 99.9, None),
    ("Fone com frete Full por R$ 99,90 (10x de R$ 9,99)", 99.9, None),
    ("Fone com frete Full de R$ 149,90 por R$ 99,90", 99.9, 149.9),
    ("Fone com frete Full de ~R$ 149,90~ por *R$ 99,90*", 99.9, 149.9),
    ("Fone R$ 99,90 frete de R$ 12,00 para todo o Brasil", 99.9, None),
    ("De R$ 149,90 por R$ 99,90 com frete Prime", 99.9, 149.9),
    ("Fone com frete rápido por R$ 99,90 + frete R$ 12,00", 99.9, None),
    ("Fone com frete Prime por R$ 1.299,90", 1299.9, None),
    # Muitas palavras ou ":" entre "frete" e o valor do frete
    ("Fone R$ 99,90 + frete para o Rio de Janeiro R$ 15,00", 99.9, None),
    ("Fone R$ 99,90, frete para SP: a partir de R$ 15,00", 99.9, None),
    ("Fone R$ 99,90 + frete para o interior de São Paulo: R$ 15,00", 99.9, None),
    ("Fone R$ 99,90 + frete para Rio de Janeiro e Minas Gerais R$ 15,00", 99.9, None),
    ("Fone R$ 99,90 + frete p/ RJ - a partir de R$ 15,00", 99.9, None),
    ("Fone R$ 99,90 + frete para SP – R$ 15,00", 99.9, None),
    ("Fone R$ 99,90\nfrete para o Rio de Janeiro R$ 15,00", 99.9, None),
    ("De R$ 199,90 por R$ 99,90 + frete para o Rio de Janeiro R$ 15,00", 99.9, 199.9),
    ("Fone R$ 99,90 ou 10x de R$ 9,99 + frete para SP: a partir de R$ 15,00", 99.9, None),
    ("Fone R$ 1.299,90 + frete para o Rio de Janeiro R$ 15,00", 1299.9, None),
    ("Fone R$ 99,90 + frete para o interior de São Paulo a partir de R$ 15,00", 99.9, None),
    # Frete com verbo continua sendo frete
    ("Fone R$ 99,90 frete sai por apenas R$ 12,00", 99.9, None),
    ("Fone R$ 99,90 frete fica por R$ 12,00", 99.9, None),
    ("Fone R$ 99,90 frete custa R$ 12,00", 99.9, None),
    ("Fone R$ 99,90 + frete por apenas R$ 12,00", 99.9, None),
    # Só tem o valor que parecia frete: ele é o preço
    ("Fone com frete para todo o Brasil R$ 99,90", 99.9, None),
    ("Fone com frete Full para todo o Brasil por R$ 99,90", 99.9, None),
    # Sem valor nenhum continua sem preço
    ("Fone com frete Full, corre!", None, None),
]


@pytest.mark.parametrize(("mensagem", "preco", "antigo"), CASOS)
def test_frete_cashback_e_minimo_nao_viram_preco(
    mensagem: str, preco: float | None, antigo: float | None
) -> None:
    assert extrair_precos_mensagem(mensagem) == (preco, antigo)


def _gate(mensagem: str, filtros: dict, *, cupom: bool = False) -> tuple[bool, str]:
    oferta = OfertaCapturada(nome=mensagem, preco=0.0, loja="shopee", url="https://shopee.com.br/a")
    precos = None if cupom else ler_precos_mensagem(mensagem)
    return passa_filtros_espelho(oferta, filtros, texto_nicho=mensagem, precos=precos)


_FILTRO_PRECO = {
    "palavras_chave": ["panela"],
    "espelho_filtra_preco": True,
    "desconto_minimo": 20,
    "preco_minimo": 30,
    "preco_maximo": 500,
}


def test_desligado_o_espelho_ignora_preco_e_desconto() -> None:
    """Padrão de todo bot: o envio de hoje não muda."""
    assert Filters().espelho_filtra_preco is False
    filtros = {**_FILTRO_PRECO, "espelho_filtra_preco": False}
    assert _gate("Panela de pressão R$ 9.999,00", filtros) == (True, "nicho:panela")
    assert _gate("Panela de pressão sem preço", filtros)[0]


def test_ligado_aplica_desconto_minimo() -> None:
    assert _gate("Panela De R$ 200,00 por R$ 100,00", _FILTRO_PRECO) == (True, "nicho:panela")
    ok, motivo = _gate("Panela De R$ 110,00 por R$ 100,00", _FILTRO_PRECO)
    assert not ok
    assert motivo == "desconto 9% (mínimo 20%)"
    ok, motivo = _gate("Panela R$ 100,00", _FILTRO_PRECO)
    assert (ok, motivo) == (False, "desconto 0% (mínimo 20%)")


def test_ligado_aplica_faixa_de_preco_sem_contar_o_frete() -> None:
    filtros = {**_FILTRO_PRECO, "desconto_minimo": 0}
    assert _gate("Panela R$ 99,90 + frete R$ 12,00", filtros)[0]
    assert _gate("Panela R$ 19,90", filtros) == (False, "preço R$19.90 abaixo do mínimo R$30.00")
    assert _gate("Panela R$ 899,00", filtros) == (False, "preço R$899.00 acima do máximo R$500.00")


def test_ligado_sem_preco_sai_mas_cupom_passa() -> None:
    assert _gate("Panela de pressão imperdível", _FILTRO_PRECO) == (False, "sem preço na mensagem")
    assert _gate("Cupom PANELA10 para panela", _FILTRO_PRECO, cupom=True)[0]


def test_nicho_vem_antes_do_preco() -> None:
    ok, motivo = _gate("Mouse gamer R$ 10,00", _FILTRO_PRECO)
    assert not ok
    assert "nicho" in motivo
