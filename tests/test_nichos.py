"""Catálogo de nichos (ADR-050): escolha por id, "!" para palavra inteira."""

from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session, sessionmaker

from core.bot_settings import Filters
from core.filter_terms import TERM_MIN_LEN, sem_acento
from core.models import Bot, MirrorInbox, Phone
from core.nichos import NICHOS, NICHOS_POR_ID, nicho_da_palavra, termos_dos_nichos
from core.platforms.base import OfertaCapturada
from tests.test_api import add_user, auth_header, login
from worker.filters import _contem_alguma, passa_filtros_espelho


def _oferta(nome: str) -> OfertaCapturada:
    return OfertaCapturada(nome=nome, preco=0.0, loja="shopee", url="https://shopee.com.br/a")


@pytest.mark.parametrize(
    ("texto", "termo", "esperado"),
    [
        ("Cama pet grande lavável", "pet!", "pet"),
        ("Peteca oficial de praia", "pet!", None),
        ("Smart TV 50 polegadas", "tv!", "tv"),
        ("Tvbox android", "tv!", None),
        ("Mesa de jantar 6 lugares", "mesa!", "mesa"),
        ("Mesada para crianças", "mesa!", None),
        ("Café em grãos 1kg", "café!", "café"),
        ("Cafeteira italiana", "café!", None),
    ],
)
def test_exclamacao_exige_palavra_inteira(texto: str, termo: str, esperado: str | None) -> None:
    assert _contem_alguma(texto, [termo]) == esperado


def test_catalogo_sem_id_repetido_e_sem_palavra_invalida() -> None:
    assert len(NICHOS_POR_ID) == len(NICHOS)
    for nicho in NICHOS:
        assert nicho.palavras, nicho.id
        for palavra in nicho.palavras:
            base = sem_acento(palavra.rstrip("!"))
            minimo = 2 if palavra.endswith("!") else TERM_MIN_LEN
            assert len(base) >= minimo, (nicho.id, palavra)
            assert palavra == palavra.strip().lower(), (nicho.id, palavra)


def test_nicho_escolhido_libera_so_o_que_e_dele() -> None:
    filtros = {"nichos": ["pet"]}
    assert passa_filtros_espelho(_oferta("Ração Golden para cães adultos 15kg"), filtros)[0]
    ok, motivo = passa_filtros_espelho(_oferta("Panela de pressão 4,5L"), filtros)
    assert not ok
    assert "nicho" in motivo


def test_palavras_extras_somam_ao_nicho() -> None:
    filtros = {"nichos": ["pet"], "palavras_chave": ["panela"]}
    ok, motivo = passa_filtros_espelho(_oferta("Panela de pressão 4,5L"), filtros)
    assert ok
    assert motivo == "nicho:panela"


def test_bloqueio_vence_o_nicho_e_diz_a_palavra() -> None:
    filtros = {"nichos": ["casa"], "bloquear_produtos": ["geladeira"]}
    assert passa_filtros_espelho(_oferta("Panela antiaderente 24cm"), filtros)[0]
    ok, motivo = passa_filtros_espelho(_oferta("Geladeira Brastemp Frost Free 375L"), filtros)
    assert not ok
    assert "bloqueado: geladeira" in motivo


def test_sem_nicho_e_sem_palavra_mantem_a_lista_padrao() -> None:
    """Bots que já existem não mudam: nada escolhido continua no foco casa padrão."""
    ok, motivo = passa_filtros_espelho(_oferta("Geladeira Brastemp Frost Free 375L"), {})
    assert ok
    assert motivo == "nicho:geladeira"
    assert not passa_filtros_espelho(_oferta("Mouse gamer RGB 7200dpi"), {})[0]


def test_settings_recusam_nicho_desconhecido_e_tiram_repetidos() -> None:
    assert Filters(nichos=["casa", "pet", "casa"]).nichos == ["casa", "pet"]
    with pytest.raises(ValidationError, match="nicho desconhecido: inventado"):
        Filters(nichos=["casa", "inventado"])


def test_termos_e_nome_do_nicho_da_palavra() -> None:
    assert termos_dos_nichos(["nao-existe"]) == []
    assert "geladeira" in termos_dos_nichos(["casa"])
    assert nicho_da_palavra("Ração", ["pet"]) == "Pet"
    assert nicho_da_palavra("pet", ["pet"]) == "Pet"
    assert nicho_da_palavra("geladeira", ["pet"]) is None


def test_api_devolve_o_catalogo(client, session_factory: sessionmaker[Session]) -> None:
    user = add_user(session_factory, email="catalogo@nina.test")
    headers = auth_header(str(login(client, user.email)["access_token"]))
    response = client.get("/api/niches/catalog", headers=headers)
    assert response.status_code == 200
    por_id = {item["id"]: item for item in response.json()}
    assert por_id["casa"]["nome"] == "Casa & Cozinha"
    assert "pet!" in por_id["pet"]["palavras"]
    assert client.get("/api/niches/catalog").status_code == 401


def test_esteira_filtra_por_bot(client, session_factory: sessionmaker[Session]) -> None:
    from tests.test_bots_api import safe_settings

    admin = add_user(session_factory, email="esteira-bot@nina.test", role="admin")
    headers = auth_header(str(login(client, admin.email)["access_token"]))
    bot_a, bot_b = uuid4(), uuid4()
    with session_factory.begin() as session:
        phone = Phone(
            id=uuid4(),
            owner_id=admin.tenant_id,
            label="Escuta esteira",
            number="5511999000777",
            evolution_instance="escuta-esteira",
        )
        session.add(phone)
        session.flush()
        for bot_id, slug in ((bot_a, "esteira-a"), (bot_b, "esteira-b")):
            session.add(
                Bot(
                    id=bot_id,
                    owner_id=admin.tenant_id,
                    name=slug,
                    slug=slug,
                    status="paused",
                    settings=safe_settings(),
                )
            )
        session.flush()
        for bot_id, chave in ((bot_a, "a1"), (bot_b, "b1"), (bot_b, "b2")):
            session.add(
                MirrorInbox(
                    owner_id=admin.tenant_id,
                    bot_id=bot_id,
                    listen_phone_id=phone.id,
                    source_whatsapp_id="g@g.us",
                    source_group_name="Origem",
                    message_key=chave,
                    body_text="panela",
                    status="skipped",
                    skip_reason="nicho:fora do nicho do grupo (nenhum termo casou)",
                )
            )
    response = client.get(f"/api/v3/mirror-inbox?bot_id={bot_b}", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert {item["bot_id"] for item in body["items"]} == {str(bot_b)}
