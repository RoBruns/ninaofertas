"""Regras de seleção e anti-repetição da Produção de Conteúdo."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from core.content_product_type import tipo_produto
from core.content_selection import CandidateItem, JobHistory, selecionar_itens


def _dt(dias: int, hora: int = 12) -> datetime:
    base = datetime(2026, 12, 15, hora, 0, tzinfo=timezone.utc)
    return base + timedelta(days=dias)


def _item(
    *,
    key: str,
    tipo: str,
    dias: int,
    title: str = "Produto",
    has_image: bool = True,
    hora: int = 12,
) -> CandidateItem:
    return CandidateItem(
        inbox_id=uuid4(),
        product_key=key,
        product_type=tipo,
        title=title,
        created_at=_dt(dias, hora),
        has_image=has_image,
    )


def test_prioriza_ontem_e_completa_com_hoje() -> None:
    hoje = _dt(0).date()
    candidatos = [
        _item(key="a", tipo="geladeira", dias=0, title="Geladeira A", hora=10),
        _item(key="b", tipo="microondas", dias=-1, title="Micro B", hora=10),
        _item(key="c", tipo="fogao", dias=-1, title="Fogão C", hora=18),
        _item(key="d", tipo="tv", dias=0, title="TV D", hora=15),
    ]
    # ontem (mais recente primeiro) depois hoje
    escolhidos = selecionar_itens(candidatos, [], hoje=hoje, limite=3)
    assert [i.product_key for i in escolhidos] == ["c", "b", "d"]


def test_nunca_repete_product_key() -> None:
    hoje = _dt(0).date()
    hist = [
        JobHistory(
            product_key="a",
            product_type="geladeira",
            created_at=_dt(-10),
            status="approved",
        )
    ]
    candidatos = [
        _item(key="a", tipo="notebook", dias=-1),
        _item(key="b", tipo="notebook", dias=-1),
    ]
    # tipo notebook livre (hist antigo); key a bloqueada
    out = selecionar_itens(candidatos, hist, hoje=hoje)
    assert [i.product_key for i in out] == ["b"]


def test_cooldown_tipo_tres_dias() -> None:
    hoje = _dt(0).date()
    hist = [
        JobHistory(
            product_key="old",
            product_type="geladeira",
            created_at=_dt(-1),
            status="pending",
        )
    ]
    candidatos = [
        _item(key="x", tipo="geladeira", dias=-1),
        _item(key="y", tipo="microondas", dias=-1),
        _item(key="z", tipo="fogao", dias=0),
    ]
    out = selecionar_itens(candidatos, hist, hoje=hoje, limite=3)
    assert [i.product_key for i in out] == ["y", "z"]
    assert all(i.product_type != "geladeira" for i in out)


def test_menos_de_tres_sem_quebrar() -> None:
    hoje = _dt(0).date()
    candidatos = [_item(key="so", tipo="tv", dias=-1)]
    out = selecionar_itens(candidatos, [], hoje=hoje, limite=3)
    assert len(out) == 1
    assert out[0].product_key == "so"


def test_sem_foto_nao_entra() -> None:
    hoje = _dt(0).date()
    candidatos = [
        _item(key="sem", tipo="tv", dias=-1, has_image=False),
        _item(key="com", tipo="tv", dias=-1, has_image=True),
    ]
    out = selecionar_itens(candidatos, [], hoje=hoje)
    assert [i.product_key for i in out] == ["com"]


def test_nao_repete_tipo_no_mesmo_lote() -> None:
    hoje = _dt(0).date()
    candidatos = [
        _item(key="1", tipo="geladeira", dias=-1),
        _item(key="2", tipo="geladeira", dias=-1),
        _item(key="3", tipo="microondas", dias=-1),
    ]
    out = selecionar_itens(candidatos, [], hoje=hoje, limite=3)
    assert [i.product_key for i in out] == ["1", "3"]


def test_tipo_produto_heuristica() -> None:
    assert tipo_produto("Geladeira Frost Free 400L") == "geladeira"
    assert tipo_produto("Micro-ondas Electrolux 20L") == "microondas"
    assert tipo_produto("Notebook Gamer RTX") == "notebook"
