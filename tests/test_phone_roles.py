# ruff: noqa: F401, F811
"""Papel do telefone (escuta/envio/ambos) e fontes do espelho por telefone (ADR-049)."""

from uuid import uuid4

from api.security import create_access_token
from core.evolution import EvolutionClient
from core.models import Bot, MirrorInbox, Phone, Tenant
from tests.test_api import add_user, auth_header, client, session_factory
from tests.test_bots_api import safe_settings


def _headers(user):
    return auth_header(create_access_token(str(user.id), session_version=user.session_version))


def _sem_evolution(monkeypatch) -> list[str]:
    webhooks: list[str] = []
    monkeypatch.setattr(EvolutionClient, "connection_status", lambda *args, **kwargs: "unknown")
    monkeypatch.setattr(
        EvolutionClient, "set_webhook", lambda self, instance, url: webhooks.append(instance)
    )
    monkeypatch.setenv("PUBLIC_API_BASE_URL", "https://api.teste")
    monkeypatch.setenv("EVOLUTION_WEBHOOK_SECRET", "segredo")
    return webhooks


def test_papel_e_fontes_pelo_dashboard_com_webhook_em_cada_escuta(
    client, session_factory, monkeypatch
):
    webhooks = _sem_evolution(monkeypatch)
    admin = add_user(session_factory, email="papeis@teste.com", role="admin")
    criados = []
    for label, instance in (("Escuta 1", "escuta-1"), ("Escuta 2", "escuta-2")):
        response = client.post(
            "/api/phones",
            headers=_headers(admin),
            json={
                "label": label,
                "evolution_instance": instance,
                "role": "listen",
                "mirror_sources": ["MELHORES OFERTAS", " melhores  ofertas ", "Tech do Dia"],
            },
        )
        assert response.status_code == 201, response.text
        assert response.json()["role"] == "listen"
        assert response.json()["mirror_sources"] == ["MELHORES OFERTAS", "Tech do Dia"]
        criados.append(response.json()["id"])
    envio = client.post(
        "/api/phones",
        headers=_headers(admin),
        json={"label": "Envio", "evolution_instance": "envio-1"},
    )
    assert envio.status_code == 201
    assert envio.json()["role"] == "send"
    assert "escuta-1" in webhooks and "escuta-2" in webhooks
    assert "envio-1" not in webhooks

    with session_factory() as session:
        assert all(session.get(Phone, pid).is_platform_listen for pid in criados)

    fontes = client.get("/api/phones/mirror-sources", headers=_headers(admin))
    assert fontes.status_code == 200
    assert {(item["name"], item["phone_label"]) for item in fontes.json()} == {
        ("MELHORES OFERTAS", "Escuta 1"),
        ("Tech do Dia", "Escuta 1"),
        ("MELHORES OFERTAS", "Escuta 2"),
        ("Tech do Dia", "Escuta 2"),
    }

    nulo = client.patch(f"/api/phones/{criados[0]}", headers=_headers(admin), json={"role": None})
    assert nulo.status_code == 422


def test_numero_que_envia_nao_vira_so_escuta_e_bot_nao_envia_por_escuta(
    client, session_factory, monkeypatch
):
    _sem_evolution(monkeypatch)
    admin = add_user(session_factory, email="papel-bot@teste.com", role="admin")
    envio_id, escuta_id, bot_id = uuid4(), uuid4(), uuid4()
    with session_factory.begin() as session:
        session.add_all(
            [
                Phone(id=envio_id, owner_id=admin.tenant_id, label="Envio", role="send"),
                Phone(
                    id=escuta_id,
                    owner_id=admin.tenant_id,
                    label="Escuta",
                    role="listen",
                    mirror_sources=["MELHORES OFERTAS"],
                ),
            ]
        )
        session.flush()
        session.add(
            Bot(
                id=bot_id,
                owner_id=admin.tenant_id,
                name="Casa",
                slug="casa-papel",
                status="paused",
                phone_id=envio_id,
                settings=safe_settings(),
            )
        )

    virar_escuta = client.patch(
        f"/api/phones/{envio_id}", headers=_headers(admin), json={"role": "listen"}
    )
    assert virar_escuta.status_code == 409
    assert "Casa" in virar_escuta.json()["error"]["message"]
    assert (
        client.patch(f"/api/phones/{envio_id}", headers=_headers(admin), json={"role": "both"}).status_code
        == 200
    )

    trocar = client.patch(
        f"/api/bots/{bot_id}", headers=_headers(admin), json={"phone_id": str(escuta_id)}
    )
    assert trocar.status_code == 422
    assert trocar.json()["error"]["fields"]["phone_id"]


def test_tirar_grupo_das_fontes_tira_da_fila(client, session_factory, monkeypatch):
    _sem_evolution(monkeypatch)
    admin = add_user(session_factory, email="papel-fila@teste.com", role="admin")
    escuta_id, bot_id = uuid4(), uuid4()
    with session_factory.begin() as session:
        session.add(
            Phone(
                id=escuta_id,
                owner_id=admin.tenant_id,
                label="Escuta",
                role="listen",
                mirror_sources=["MELHORES OFERTAS", "Tech do Dia"],
            )
        )
        session.add(
            Bot(id=bot_id, owner_id=admin.tenant_id, name="B", slug="b-fila", status="paused", settings={})
        )
        session.flush()
        for chave, nome in (("fica", "MELHORES OFERTAS"), ("sai", "Tech do Dia")):
            session.add(
                MirrorInbox(
                    owner_id=admin.tenant_id,
                    bot_id=bot_id,
                    listen_phone_id=escuta_id,
                    source_whatsapp_id=f"{chave}@g.us",
                    source_group_name=nome,
                    message_key=chave,
                    body_text="oferta",
                    status="pending",
                )
            )

    response = client.patch(
        f"/api/phones/{escuta_id}",
        headers=_headers(admin),
        json={"mirror_sources": ["MELHORES OFERTAS"]},
    )
    assert response.status_code == 200, response.text
    with session_factory() as session:
        status = {item.message_key: item.status for item in session.query(MirrorInbox).all()}
    assert status == {"fica": "pending", "sai": "skipped"}


def test_cliente_nao_ve_fontes_de_outro_cliente(client, session_factory, monkeypatch):
    _sem_evolution(monkeypatch)
    a = add_user(session_factory, email="fontes-a@teste.com", role="admin", is_platform_admin=False)
    b = add_user(session_factory, email="fontes-b@teste.com", role="admin", is_platform_admin=False)
    with session_factory.begin() as session:
        for user in (a, b):
            session.get(Tenant, user.tenant_id).is_internal = False
        session.add(
            Phone(
                id=uuid4(),
                owner_id=a.tenant_id,
                label="Escuta A",
                role="listen",
                mirror_sources=["Grupo do A"],
            )
        )
    assert client.get("/api/phones/mirror-sources", headers=_headers(b)).json() == []
    assert [item["name"] for item in client.get("/api/phones/mirror-sources", headers=_headers(a)).json()] == [
        "Grupo do A"
    ]
