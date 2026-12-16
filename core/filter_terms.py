"""Normalização de termos de filtro (nicho / bloqueios)."""

from __future__ import annotations

from unicodedata import combining, normalize

# Abaixo disso o termo é ignorado no match e rejeitado no save (exceto se for
# exatamente token com borda — ver _contem_alguma para len <= 3).
TERM_MIN_LEN = 3


def sem_acento(valor: str) -> str:
    return "".join(
        char for char in normalize("NFD", (valor or "").lower()) if not combining(char)
    )


def normalizar_termo(valor: str, *, min_len: int = TERM_MIN_LEN) -> str | None:
    """Trim + colapsa espaços. None se vazio ou curto demais após normalizar."""
    limpo = " ".join((valor or "").split()).strip()
    if not limpo:
        return None
    if len(sem_acento(limpo)) < min_len:
        return None
    return limpo


def chave_dedupe(valor: str) -> str:
    return sem_acento(valor)


def dedupe_termos(
    valores: list[str] | None,
    *,
    min_len: int = TERM_MIN_LEN,
) -> list[str]:
    """Remove vazios/curtos e duplicatas sem acento (mantém a 1ª forma)."""
    vistos: set[str] = set()
    saida: list[str] = []
    for bruto in valores or []:
        termo = normalizar_termo(bruto, min_len=min_len)
        if termo is None:
            continue
        chave = chave_dedupe(termo)
        if chave in vistos:
            continue
        vistos.add(chave)
        saida.append(termo)
    return saida
