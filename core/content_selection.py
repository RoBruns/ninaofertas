"""Seleção de até 3 itens/dia para Produção de Conteúdo (puro, testável)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Sequence
from uuid import UUID
from zoneinfo import ZoneInfo

BR = ZoneInfo("America/Sao_Paulo")

LIMITE_DIARIO = 3
COOLDOWN_DIAS_TIPO = 2  # não repetir no mesmo dia nem nos 2 seguintes → janela D..D+2


@dataclass(frozen=True)
class CandidateItem:
    inbox_id: UUID
    product_key: str
    product_type: str
    title: str
    created_at: datetime
    has_image: bool = False


@dataclass(frozen=True)
class JobHistory:
    product_key: str
    product_type: str
    created_at: datetime
    status: str


def _dia_br(quando: datetime) -> date:
    if quando.tzinfo is None:
        quando = quando.replace(tzinfo=timezone.utc)
    return quando.astimezone(BR).date()


def _tipos_bloqueados(historico: Sequence[JobHistory], hoje: date) -> set[str]:
    """Tipos usados em [hoje - cooldown, hoje] (não repetir no dia nem nos 2 seguintes).

    Se um tipo saiu no dia D, bloqueia D, D+1 e D+2 → em `hoje` bloqueia jobs com
    created_at em [hoje-2, hoje].
    """
    inicio = hoje - timedelta(days=COOLDOWN_DIAS_TIPO)
    bloqueados: set[str] = set()
    for job in historico:
        dia = _dia_br(job.created_at)
        if inicio <= dia <= hoje and job.product_type:
            bloqueados.add(job.product_type)
    return bloqueados


def _item_ok(
    item: CandidateItem,
    *,
    used_keys: set[str],
    tipos_bloq: set[str],
) -> bool:
    if not item.product_key or not item.has_image:
        return False
    if item.product_key in used_keys:
        return False
    if item.product_type and item.product_type in tipos_bloq:
        return False
    return True


def _candidatos_por_dia(
    candidatos: Sequence[CandidateItem],
) -> dict[date, list[CandidateItem]]:
    por_dia: dict[date, list[CandidateItem]] = {}
    for item in candidatos:
        por_dia.setdefault(_dia_br(item.created_at), []).append(item)
    for lista in por_dia.values():
        lista.sort(key=lambda i: i.created_at, reverse=True)
    return por_dia


def _aceitar(
    item: CandidateItem,
    escolhidos: list[CandidateItem],
    used_keys: set[str],
    tipos_bloq: set[str],
) -> None:
    escolhidos.append(item)
    used_keys.add(item.product_key)
    if item.product_type:
        tipos_bloq.add(item.product_type)


def selecionar_itens(
    candidatos: Sequence[CandidateItem],
    historico: Sequence[JobHistory],
    *,
    hoje: date | None = None,
    limite: int = LIMITE_DIARIO,
) -> list[CandidateItem]:
    """Prioriza dia anterior, completa com o dia atual; dedup key + cooldown de tipo.

    Itens sem `product_key` ou sem `has_image` são ignorados (fidelidade ao anúncio).
    """
    dia = hoje or datetime.now(BR).date()
    ontem = dia - timedelta(days=1)
    used_keys = {j.product_key for j in historico if j.product_key}
    tipos_bloq = _tipos_bloqueados(historico, dia)
    por_dia = _candidatos_por_dia(candidatos)

    escolhidos: list[CandidateItem] = []
    for bucket in (ontem, dia):
        for item in por_dia.get(bucket, []):
            if len(escolhidos) >= limite:
                return escolhidos
            if not _item_ok(item, used_keys=used_keys, tipos_bloq=tipos_bloq):
                continue
            _aceitar(item, escolhidos, used_keys, tipos_bloq)
    return escolhidos
