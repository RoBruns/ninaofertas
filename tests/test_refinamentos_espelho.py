"""Fase 3 da comparação com o Pega Oferta (ADR-052): nicho por grupo de origem e nota."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from core.bot_settings import BotSettings, Filters, Mirror
from core.mirror_match import nicho_da_fonte
from core.platforms.base import OfertaCapturada
from worker.filters import (
    DadosNota,
    PrecosMensagem,
    ler_precos_mensagem,
    nota_oferta_espelho,
    passa_filtros_espelho,
)


def _oferta(nome: str, loja: str = "shopee") -> OfertaCapturada:
    return OfertaCapturada(nome=nome, preco=0.0, loja=loja, url="https://shopee.com.br/a")


# --- nicho por grupo de origem ---------------------------------------------


def test_nicho_da_fonte_ignora_acento_emoji_e_prefere_nome_igual() -> None:
    mapa = {"Promo Casinha": "casa", "Promo Casinha Pet": "pet"}
    assert nicho_da_fonte("🏠 PROMO CASINHA", mapa) == "casa"
    assert nicho_da_fonte("Promo Casinha Pet 🐶", mapa) == "pet"
    assert nicho_da_fonte("Promo Casinha 2", mapa) == "casa"
    assert nicho_da_fonte("Tech do Dia", mapa) is None
    assert nicho_da_fonte(None, mapa) is None
    assert nicho_da_fonte("Promo Casinha", {}) is None


def test_settings_recusam_nicho_desconhecido_e_tiram_repetido() -> None:
    with pytest.raises(ValidationError, match="nicho desconhecido"):
        Mirror(nicho_por_fonte={"Promo Casinha": "jardinagem"})
    mirror = Mirror(nicho_por_fonte={"Promo  Casinha": "casa", "promo casinha": "pet", "": "casa"})
    assert mirror.nicho_por_fonte == {"Promo Casinha": "casa"}
    assert BotSettings().mirror.nicho_por_fonte == {}


_FILTRO_CASA = {"nichos": ["casa"], "palavras_chave": []}


def test_fonte_com_nicho_marcado_libera_oferta_sem_palavra() -> None:
    texto = "Kit 3 peças incrível R$ 49,90"
    assert passa_filtros_espelho(_oferta(texto), _FILTRO_CASA, texto_nicho=texto)[0] is False
    ok, motivo = passa_filtros_espelho(
        _oferta(texto), _FILTRO_CASA, texto_nicho=texto, nicho_fonte="casa"
    )
    assert (ok, motivo) == (True, "fonte:casa")


def test_palavra_do_nome_vence_a_fonte_no_motivo() -> None:
    texto = "Panela de pressão R$ 99,90"
    ok, motivo = passa_filtros_espelho(
        _oferta(texto), _FILTRO_CASA, texto_nicho=texto, nicho_fonte="casa"
    )
    assert ok
    assert motivo.startswith("nicho:")


def test_fonte_de_nicho_nao_marcado_no_bot_nao_libera() -> None:
    texto = "Kit 3 peças incrível R$ 49,90"
    ok, motivo = passa_filtros_espelho(
        _oferta(texto), _FILTRO_CASA, texto_nicho=texto, nicho_fonte="pet"
    )
    assert not ok
    assert "fora do nicho" in motivo


def test_bloqueio_vence_a_fonte() -> None:
    filtros = {**_FILTRO_CASA, "bloquear_produtos": ["geladeira"]}
    texto = "Geladeira frost free R$ 2.999,00"
    ok, motivo = passa_filtros_espelho(
        _oferta(texto), filtros, texto_nicho=texto, nicho_fonte="casa"
    )
    assert not ok
    assert "bloqueado: geladeira" in motivo


# --- nota mínima -----------------------------------------------------------


def test_nota_segue_a_conta_do_pega() -> None:
    precos = PrecosMensagem(70.0, 100.0)  # 30% → 25 pontos
    dados = DadosNota(titulo="Panela de pressão elétrica 5L", tem_foto=True, cupom="CASA10")
    nota, partes = nota_oferta_espelho(precos, dados, "mercado livre")
    assert nota == 25 + 10 + 10 + 10 + 10 + 10
    assert [nome for nome, _, _ in partes] == [
        "Desconto",
        "Preço antigo confirmado",
        "Cupom",
        "Foto",
        "Loja",
        "Título claro",
    ]
    nota_shopee, _ = nota_oferta_espelho(PrecosMensagem(90.0, None), DadosNota("Panela", False), "shopee")
    assert nota_shopee == 5
    nota_cheia, _ = nota_oferta_espelho(
        PrecosMensagem(10.0, 100.0), DadosNota("Panela de pressão elétrica 5L", True, "X1Y2"), "amazon"
    )
    assert nota_cheia == 100


_FILTRO_NOTA = {"palavras_chave": ["panela"], "nota_minima": 60}


def _gate_nota(mensagem: str, filtros: dict, *, tem_foto: bool, cupom: bool = False):
    dados = None if cupom else DadosNota(titulo=mensagem, tem_foto=tem_foto)
    precos = None if cupom else ler_precos_mensagem(mensagem)
    return passa_filtros_espelho(
        _oferta(mensagem, "mercado livre"),
        filtros,
        texto_nicho=mensagem,
        precos=precos,
        dados_nota=dados,
    )


def test_nota_minima_barra_oferta_fraca_e_passa_a_boa() -> None:
    fraca = "Panela de pressão elétrica R$ 99,90"  # sem desconto: 10 loja + 10 foto + 10 título
    assert _gate_nota(fraca, _FILTRO_NOTA, tem_foto=True) == (False, "nota 30 (mínimo 60)")
    boa = "Panela de pressão elétrica De R$ 200,00 por R$ 100,00"  # 42 + 10 + 10 + 10 + 10
    assert _gate_nota(boa, _FILTRO_NOTA, tem_foto=True)[0]


def test_nota_minima_zero_nao_filtra_e_cupom_nao_e_avaliado() -> None:
    assert Filters().nota_minima == 0
    fraca = "Panela R$ 99,90"
    assert _gate_nota(fraca, {**_FILTRO_NOTA, "nota_minima": 0}, tem_foto=False)[0]
    assert _gate_nota("Cupom PANELA10 para panela", _FILTRO_NOTA, tem_foto=False, cupom=True)[0]


def test_nota_minima_fora_da_faixa_e_recusada() -> None:
    with pytest.raises(ValidationError):
        Filters(nota_minima=101)
