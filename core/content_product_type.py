"""Heurística de tipo de produto a partir do título (anti-repetição na produção)."""

from __future__ import annotations

import re
import unicodedata

_TIPOS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("geladeira", ("geladeira", "refrigerador", "freezer", "frigobar")),
    ("microondas", ("microondas", "micro-ondas", "micro ondas")),
    ("fogao", ("fogao", "cooktop", "forno")),
    ("maquina_lavar", ("lava e seca", "lavadora", "maquina de lavar", "tanquinho")),
    ("aspirador", ("aspirador", "robo aspirador")),
    ("airfryer", ("air fryer", "airfryer", "fritadeira")),
    ("liquidificador", ("liquidificador", "mixer", "processador de alimentos")),
    ("cafeteira", ("cafeteira", "espresso", "nespresso")),
    ("ventilador", ("ventilador", "climatizador", "ar condicionado", "split")),
    ("notebook", ("notebook", "laptop", "ultrabook")),
    ("smartphone", ("smartphone", "celular", "iphone", "galaxy")),
    ("tablet", ("tablet", "ipad")),
    ("fone", ("fone de ouvido", "headphone", "earbud", "airpods", "headset")),
    ("tv", ("smart tv", "televisao", "tv led", "tv 4k", "tv 55", "tv 50", "tv 43")),
    ("monitor", ("monitor gamer", "monitor ")),
    ("cadeira", ("cadeira", "poltrona")),
    ("mesa", ("mesa ", "escrivaninha")),
    ("sofa", ("sofa", "sofa-cama", "sofa cama")),
    ("colchao", ("colchao", "travesseiro")),
    ("ferro", ("ferro de passar", "passadeira")),
    ("secador", ("secador de cabelo", "escova secadora")),
    ("perfume", ("perfume", "colonia", "body splash")),
    ("tenis", ("tenis", "sapatilha", "chinelo", "sandalia")),
    ("mochila", ("mochila", "bolsa ", "mala ")),
)


def _norm(texto: str) -> str:
    s = unicodedata.normalize("NFKD", texto or "")
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).casefold()
    s = re.sub(r"[^\w\s+-]", " ", s, flags=re.UNICODE)
    return " ".join(s.split())


def tipo_produto(titulo: str) -> str:
    """Retorna um slug de tipo ou 'outro' se não reconhecer."""
    nome = _norm(titulo)
    if not nome:
        return "outro"
    for slug, termos in _TIPOS:
        for termo in termos:
            if _norm(termo) in nome:
                return slug
    # fallback: primeiras 2 palavras significativas
    palavras = [p for p in nome.split() if len(p) > 2][:2]
    if palavras:
        return "gen:" + "_".join(palavras)[:40]
    return "outro"
