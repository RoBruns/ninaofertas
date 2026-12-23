"""`GET /api/v3/decisions`: a Home de decisões do V3 (ordem e contagens)."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy.orm import Session, sessionmaker

from core.models import Bot, MirrorInbox, Phone
from tests.test_api import add_user, auth_header, login
from tests.test_bots_api import safe_settings


def _headers(client, session_factory: sessionmaker[Session], email: str):
    admin = add_user(session_factory, email=email, role="admin")
    return admin, auth_header(str(login(client, admin.email)["access_token"]))


def test_sem_nada_pendente_diz_que_esta_calmo(client, session_factory) -> None:
    _admin, headers = _headers(client, session_factory, "decisoes-vazio@nina.test")
    response = client.get("/api/v3/decisions", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert [item["id"] for item in body["items"]] == ["ok"]
    assert body["stats"] == {
        "mirror_pending": 0,
        "open_alerts": 0,
        "cups_active": 0,
        "vip_waiting": 0,
        "monitors_hit": 0,
    }


def test_decisoes_seguem_a_ordem_e_a_gravidade(client, session_factory) -> None:
    admin, headers = _headers(client, session_factory, "decisoes-cheio@nina.test")
    with session_factory.begin() as session:
        escuta = Phone(
            id=uuid4(),
            owner_id=admin.tenant_id,
            label="Escuta caída",
            number="5511999000111",
            evolution_instance="escuta-caida",
            status="disconnected",
        )
        session.add(escuta)
        bot_id = uuid4()
        session.add(
            Bot(
                id=bot_id,
                owner_id=admin.tenant_id,
                name="decisoes",
                slug="decisoes",
                status="paused",
                settings=safe_settings(),
            )
        )
        session.flush()
        for indice in range(21):
            session.add(
                MirrorInbox(
                    owner_id=admin.tenant_id,
                    bot_id=bot_id,
                    listen_phone_id=escuta.id,
                    source_whatsapp_id="g@g.us",
                    source_group_name="Origem",
                    message_key=f"k{indice}",
                    body_text="panela",
                    status="pending",
                )
            )
    body = client.get("/api/v3/decisions", headers=headers).json()
    ids = [item["id"] for item in body["items"]]
    assert ids == ["mirror-pending", f"phone-{escuta.id}"]
    assert body["items"][0]["severity"] == "urgent"
    assert body["items"][0]["title"] == "21 oferta(s) na esteira do espelho"
    assert body["items"][1]["title"] == "Telefone Escuta caída offline"
    assert body["stats"]["mirror_pending"] == 21
