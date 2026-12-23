"""Aplica os critérios de `config.json` sobre uma oferta capturada."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import NamedTuple
from unicodedata import normalize

from core.platforms.base import OfertaCapturada
from worker.ranking import comissao_estimada_reais

# Casa + público feminino (campanhas Shopee off-topic).
_NICHOS_CASA_PADRAO = (
    "casa",
    "lar",
    "decor",
    "cozinha",
    "sala",
    "quarto",
    "beleza",
    "make",
    "unha",
    "cabelo",
    "femin",
    "mulher",
    "planta",
    "jardim",
    "eletro",
    "poltrona",
    "sofá",
    "sofa",
)

# Título precisa parecer casa, eletro, beleza ou acessório feminino.
_FOCO_CASA_PADRAO = (
    "poltrona",
    "sofá",
    "sofa",
    "puff",
    "tapete",
    "carpete",
    "cortina",
    "almofada",
    "travesseiro",
    "edredom",
    "jogo de cama",
    "colchão",
    "colchao",
    "mesa",
    "cadeira",
    "estante",
    "nichos",
    "organizador",
    "luminária",
    "luminaria",
    "abajur",
    "espelho",
    "quadro",
    "vaso",
    "planta",
    "suculenta",
    "jardim",
    "cachepot",
    "decoração",
    "decoracao",
    "difusor",
    "aroma",
    "vela arom",
    "toalha",
    "panela",
    "frigideira",
    "air fryer",
    "airfryer",
    "liquidificador",
    "batedeira",
    "cafeteira",
    "mixer",
    "sanduicheira",
    "aspirador",
    "ventilador",
    "umidificador",
    "ferro de passar",
    "máquina de lavar",
    "maquina de lavar",
    "geladeira",
    "fogão",
    "fogao",
    "micro-ondas",
    "microondas",
    "cooktop",
    "forno",
    "unha",
    "unhas",
    "esmalte",
    "alongamento",
    "nail",
    "maquiagem",
    "batom",
    "rímel",
    "rimel",
    "paleta",
    "skincare",
    "sérum",
    "serum",
    "hidratante",
    "perfume",
    "colônia",
    "colonia",
    "bolsa",
    "carteira",
    "brinco",
    "colar",
    "pulseira",
    "anel",
    "cabelo",
    "chapinha",
    "secador",
    "progressiva",
    "lingerie",
    "sutiã",
    "sutia",
    "calcinha",
    "vestido",
    "blusa",
    "cropped",
    "saia",
    "scarpin",
    "salto",
    "rasteira",
    "sandália",
    "sandalia",
    "feminina",
    "feminino",
    "para mulheres",
    "make",
    "pincel",
    "esfoliante",
    "máscara facial",
    "mascara facial",
    "creme",
    "óleo essencial",
    "oleo essencial",
    "porta-joia",
    "porta joia",
    "necessaire",
    "nécessaire",
    "tiara",
    "presilha",
    "elástico cabelo",
    "elastico cabelo",
    "cozinha",
    "jogo de cozinha",
    "jogos de cozinha",
    "jogo de panelas",
    "faqueiro",
    "talher",
    "assadeira",
    "xícara",
    "xicara",
    "caneca",
    "body splash",
    "body kit",
    "loção",
    "locao",
    "corporal",
    "gloss",
    "blush",
    "corretivo",
    "delineador",
    "iluminador",
    "primer",
    "cílios",
    "cilios",
    "demaquilante",
    "acetona",
    "árvore de natal",
    "arvore de natal",
    "pinheiro",
    "pisca-pisca",
    "pisca pisca",
    "guirlanda",
    "enfeite de natal",
    "bola de natal",
    "bolas de natal",
    "enfeites de natal",
    "natalina",
    "natalino",
    "presépio",
    "presepio",
    "luzes de natal",
    "adorno de natal",
)

_BOMBA_AUTO = (
    "motor",
    "radiador",
    "arrefecimento",
    "automot",
    "carro",
    "gol ",
    "fiat",
    "volkswagen",
    "vw ",
    "chevrolet",
    "honda",
    "toyota",
    "ford",
    "hyundai",
    "renault",
    "nissan",
    "peugeot",
    "palio",
    "uno ",
    "onix",
    "celta",
    "corsa",
    "kombi",
    "fusca",
    "saveiro",
    "siena",
    "civic",
    "corolla",
    "hilux",
    "cabeçote",
    "cabecote",
)

_BOMBA_NAO_AUTO = (
    "irrig",
    "centrifug",
    "piscina",
    "poco",
    "poço",
    "cisterna",
    "submers",
    "aspersor",
    "horta",
    "drenagem",
    "esgoto",
    "chafariz",
    "pressurizador",
    "sap ",
    "lavadora",
    "alta pressao",
    "alta pressão",
    "hidropon",
)


def _contem_alguma(texto: str, termos: list[str]) -> str | None:
    """Primeiro termo que casa, ou None.

    Borda à esquerda sempre. Termos com 3 letras (após normalizar) também exigem
    borda à direita — evita `ar`/`top` dentro de palavra. A partir de 4 letras
    mantém prefixo (`panela`→`panelas`, `natal`→`natalina`). "!" no fim exige a
    palavra inteira (`pet!` não pega `peteca`) e aceita 2 letras (`tv!`).
    Devolve o termo sem o "!".
    """
    from core.filter_terms import TERM_MIN_LEN, sem_acento

    texto_lower = sem_acento(texto)
    for termo in termos:
        limpo = " ".join((termo or "").split()).strip()
        inteira = limpo.endswith("!")
        if inteira:
            limpo = limpo.rstrip("!").strip()
        if not limpo:
            continue
        chave = sem_acento(limpo)
        if len(chave) < (2 if inteira else TERM_MIN_LEN):
            continue
        escaped = re.escape(chave)
        if inteira or len(chave) <= 3:
            padrao = rf"(?<![a-z0-9]){escaped}(?![a-z0-9])"
        else:
            padrao = rf"(?<![a-z0-9]){escaped}"
        if re.search(padrao, texto_lower):
            return limpo
    return None


def _bomba_dagua_ok_no_auto(nome: str) -> bool:
    """Bomba d'água só vale se for de motor/carro, não irrigação/centrífuga."""
    n = nome.lower().replace("á", "a").replace("à", "a")
    if "bomba" not in n or "agua" not in n:
        return True
    if _contem_alguma(n, list(_BOMBA_NAO_AUTO)):
        return False
    return _contem_alguma(n, list(_BOMBA_AUTO))


_BLOQUEIO_AUTO_PADRAO = (
    "automot",
    "para carro",
    "p/ carro",
    "ignição",
    "ignicao",
    "bico injetor",
    "escapamento",
    "amortecedor",
    "pastilha de freio",
    "disco de freio",
    "embreagem",
    "calota",
    "pneu aro",
    "roda aro",
    "óleo motor",
    "oleo motor",
    "ngk",
    "para moto",
    "p/ moto",
    "veicular",
    "parachoque",
    "para-choque",
    "spoiler",
    "papel higiênico",
    "papel higienico",
    "câmera",
    "camera",
    "cftv",
)


_BLOQUEIO_INFANTIL_PADRAO = (
    "infantil",
    "infantis",
    "bebê",
    "bebe",
    "baby",
    "criança",
    "crianca",
    "kids",
    "berço",
    "berco",
    "fralda",
    "mamadeira",
    "chocalho",
    "mordedor",
    "carrinho de bebê",
    "carrinho de bebe",
    "cadeirinha bebê",
    "cadeirinha bebe",
    "roupa infantil",
    "sapato infantil",
    "para bebês",
    "para bebes",
    "para crianças",
    "para criancas",
    "brinquedo",
    "brinquedos",
    "toy ",
    " toys",
    "pelúcia",
    "pelucia",
    "boneca",
    "boneco",
    "lego",
    "escola infantil",
    "jardim de infância",
    "jardim de infancia",
)

_EXCECOES_COLECIONADOR_PADRAO = (
    "colecion",
    "colecao",
    "diecast",
    "die-cast",
    "hot wheels",
    "hotwheels",
    "miniatura escala",
    "escala 1:",
    "escala 1/",
    "1/18",
    "1/24",
    "1/43",
    "1/64",
)


def _eh_conteudo_infantil(nome: str, filtros: dict) -> bool:
    bloqueios = list(filtros.get("bloquear_termos") or _BLOQUEIO_INFANTIL_PADRAO)
    excecoes = list(filtros.get("excecoes_bloqueio") or _EXCECOES_COLECIONADOR_PADRAO)

    if _contem_alguma(nome, excecoes):
        bloqueios = [
            t
            for t in bloqueios
            if t.strip().lower()
            not in {"brinquedo", "brinquedos", "toy", "toys", "lego", "boneco", "boneca", "pelúcia", "pelucia"}
        ]

    return _contem_alguma(nome, bloqueios) is not None


def _fora_do_foco(nome: str, filtros: dict) -> str | None:
    """Termo de `bloquear_produtos` (ou do bloqueio padrão) que barrou o nome."""
    termos = filtros.get("bloquear_produtos") or list(_BLOQUEIO_AUTO_PADRAO)
    return _contem_alguma(nome, termos)


def termos_nicho(filtros: dict) -> list[str]:
    """Palavras dos nichos escolhidos + palavras extras; nada escolhido = foco casa padrão."""
    from core.nichos import termos_dos_nichos

    termos = termos_dos_nichos(filtros.get("nichos")) + list(filtros.get("palavras_chave") or [])
    return termos or list(filtros.get("termos_peca") or []) or list(_FOCO_CASA_PADRAO)


def passa_nos_filtros(oferta: OfertaCapturada, filtros: dict) -> tuple[bool, str]:
    """Retorna (passou, motivo). `motivo` é usado apenas para log quando falha."""

    cat = (oferta.categoria or "").lower()
    eh_cupom = cat == "cupom"
    eh_campanha = cat in {"campanha", "promocao", "promoção"}

    if eh_cupom:
        if filtros.get("aceitar_cupons") is False:
            return False, "envio de cupons desligado no bot"
        if _eh_conteudo_infantil(oferta.nome, filtros):
            return False, "conteúdo infantil bloqueado"
        lojas = filtros.get("lojas")
        if lojas and oferta.loja and oferta.loja.lower() not in [l.lower() for l in lojas]:
            return False, f"loja '{oferta.loja}' não está na lista permitida"
        return True, ""

    if bloqueio := _fora_do_foco(oferta.nome, filtros):
        return False, f"produto fora do foco do grupo (bloqueado: {bloqueio})"

    if filtros.get("nicho") == "auto" and not _bomba_dagua_ok_no_auto(oferta.nome):
        return False, "bomba d'água fora do automotivo"

    if _eh_conteudo_infantil(oferta.nome, filtros):
        return False, "conteúdo infantil bloqueado"

    if eh_campanha:
        if filtros.get("aceitar_campanhas") is False:
            return False, "campanhas desabilitadas no config"
        termos_campanha = (
            filtros.get("palavras_chave_campanha")
            or filtros.get("termos_busca")
            or list(_NICHOS_CASA_PADRAO)
        )
        if not _contem_alguma(oferta.nome, termos_campanha):
            return False, "campanha fora do nicho do grupo"

    if not eh_campanha:
        preco_maximo = filtros.get("preco_maximo")
        if preco_maximo and oferta.preco > preco_maximo:
            return False, f"preço R${oferta.preco:.2f} acima do máximo R${preco_maximo:.2f}"

        preco_minimo = filtros.get("preco_minimo")
        if preco_minimo and oferta.preco < preco_minimo:
            return False, f"preço R${oferta.preco:.2f} abaixo do mínimo R${preco_minimo:.2f}"

        ignora_regras_ml = oferta.loja.lower() == "mercado livre" and filtros.get(
            "ml_ignora_desconto_e_vendas", False
        )
        desconto_minimo = filtros.get("desconto_minimo")
        if oferta.origem_mais_vendidos and not ignora_regras_ml:
            if oferta.desconto is None:
                return False, "mais vendido sem desconto conhecido"
            min_vendas = int(filtros.get("min_vendas", 100))
            if min_vendas > 0 and oferta.vendas is not None and oferta.vendas < min_vendas:
                return False, f"vendas {oferta.vendas} abaixo do mínimo {min_vendas} para mais vendidos"
        if (
            not ignora_regras_ml
            and desconto_minimo
            and oferta.desconto is not None
            and oferta.desconto < desconto_minimo
        ):
            return False, f"desconto {oferta.desconto}% abaixo do mínimo {desconto_minimo}%"

        max_vendas = filtros.get("max_vendas")
        # 0 = sem limite, como nos tetos diários (decisão do usuário, 2026-09-24).
        # Antes, max_vendas=0 descartava todo produto com 1 venda ou mais — na
        # prática, quase toda a Shopee, a única fonte que informa vendas.
        if (
            not ignora_regras_ml
            and not oferta.origem_mais_vendidos
            and max_vendas not in (None, 0, "0")
            and oferta.vendas is not None
            and oferta.vendas > int(max_vendas)
        ):
            return False, f"vendas {oferta.vendas} acima do máximo {max_vendas} (provável anúncio antigo)"

        max_idade_h = filtros.get("max_idade_oferta_horas")
        if max_idade_h and oferta.oferta_desde is not None:
            agora = datetime.now(timezone.utc)
            desde = oferta.oferta_desde
            if desde.tzinfo is None:
                desde = desde.replace(tzinfo=timezone.utc)
            idade_h = (agora - desde).total_seconds() / 3600
            if idade_h > float(max_idade_h):
                return False, f"oferta com {idade_h:.0f}h (máx {max_idade_h}h) — não é quente"

        piso = filtros.get("comissao_minima_reais") or 0
        estimada = comissao_estimada_reais(oferta)
        if piso and estimada is not None and estimada < float(piso):
            return (
                False,
                f"comissão estimada R${estimada:.2f} abaixo do mínimo R${float(piso):.2f}",
            )

    lojas = filtros.get("lojas")
    if lojas and oferta.loja and oferta.loja.lower() not in [l.lower() for l in lojas]:
        return False, f"loja '{oferta.loja}' não está na lista permitida"

    categorias = filtros.get("categorias")
    if categorias and oferta.categoria and not _contem_alguma(oferta.categoria, categorias):
        return False, f"categoria '{oferta.categoria}' não está na lista permitida"

    termos = termos_nicho(filtros)
    dispensa_nicho_ml = (
        filtros.get("ml_categoria_dispensa_nicho", False)
        and oferta.loja.lower() == "mercado livre"
        and oferta.origem_categoria_meli
    )
    if not dispensa_nicho_ml and termos and not _contem_alguma(oferta.nome, termos):
        n = oferta.nome.lower().replace("á", "a")
        bomba_auto = (
            filtros.get("nicho") == "auto"
            and "bomba" in n
            and "agua" in n
            and _bomba_dagua_ok_no_auto(oferta.nome)
        )
        if not bomba_auto:
            return False, "fora do nicho do grupo (nenhum termo casou)"

    produtos_especificos = filtros.get("produtos_especificos")
    if produtos_especificos and not _contem_alguma(oferta.nome, produtos_especificos):
        return False, "não corresponde a nenhum produto específico monitorado"

    return True, ""


def _motivo_preco_espelho(precos: PrecosMensagem | None, filtros: dict) -> str | None:
    """Desconto mínimo e faixa de preço no espelho, só com `espelho_filtra_preco`.

    Como no Pega Oferta: sem preço lido sai; sem preço antigo o desconto é 0%.
    Cupom não passa por aqui (o chamador manda `precos=None`).
    """
    if not filtros.get("espelho_filtra_preco") or precos is None:
        return None
    atual, anterior = precos.atual, precos.anterior
    if not atual:
        return "sem preço na mensagem"
    desconto = round((anterior - atual) / anterior * 100) if anterior and anterior > atual else 0
    desconto_minimo = float(filtros.get("desconto_minimo") or 0)
    if desconto_minimo > 0 and desconto < desconto_minimo:
        return f"desconto {desconto}% (mínimo {desconto_minimo:g}%)"
    preco_minimo = float(filtros.get("preco_minimo") or 0)
    if preco_minimo > 0 and atual < preco_minimo:
        return f"preço R${atual:.2f} abaixo do mínimo R${preco_minimo:.2f}"
    preco_maximo = float(filtros.get("preco_maximo") or 0)
    if preco_maximo > 0 and atual > preco_maximo:
        return f"preço R${atual:.2f} acima do máximo R${preco_maximo:.2f}"
    return None


_LOJAS_NOTA_CHEIA = frozenset({"mercado livre", "amazon", "magalu"})
_LOJAS_NOTA_MEIA = frozenset({"shopee"})


class DadosNota(NamedTuple):
    """O que a mensagem espelhada mostra além do preço, para a nota."""

    titulo: str
    tem_foto: bool
    cupom: str | None = None


def nota_oferta_espelho(
    precos: PrecosMensagem, dados: DadosNota, loja: str
) -> tuple[int, list[tuple[str, int, int]]]:
    """Nota de 0 a 100, a mesma conta do Pega Oferta: (nota, [(parte, pontos, máximo)])."""
    atual, anterior = precos.atual, precos.anterior
    confirmado = bool(atual and anterior and anterior > atual)
    desconto = round((anterior - atual) / anterior * 100) if confirmado else 0
    loja_n = (loja or "").lower()
    titulo = (dados.titulo or "").strip()
    partes = [
        # 60% ou mais de desconto já vale os 50 pontos.
        ("Desconto", round(min(desconto, 60) / 60 * 50), 50),
        ("Preço antigo confirmado", 10 if confirmado else 0, 10),
        ("Cupom", 10 if (dados.cupom or "").strip() else 0, 10),
        ("Foto", 10 if dados.tem_foto else 0, 10),
        ("Loja", 10 if loja_n in _LOJAS_NOTA_CHEIA else 5 if loja_n in _LOJAS_NOTA_MEIA else 0, 10),
        ("Título claro", 10 if 15 <= len(titulo) <= 140 else 0, 10),
    ]
    return min(100, sum(pontos for _, pontos, _ in partes)), partes


def passa_filtros_espelho(
    oferta: OfertaCapturada,
    filtros: dict,
    *,
    texto_nicho: str | None = None,
    precos: PrecosMensagem | None = None,
    nicho_fonte: str | None = None,
    dados_nota: DadosNota | None = None,
) -> tuple[bool, str]:
    """Gate do espelho: bloqueios, lojas, nicho e, se ligados, preço/desconto e nota.

    Preço e desconto só valem com `espelho_filtra_preco` (desligado por padrão):
    mensagem de WhatsApp nem sempre traz preço legível. Nicho = palavras dos
    nichos escolhidos + palavras extras; nada escolhido cai no foco casa padrão.
    `nicho_fonte` (nicho marcado para o grupo de origem) libera o nicho sem
    palavra, se esse nicho estiver marcado no bot; bloqueios continuam valendo.
    Cupom chega sem `precos` e sem `dados_nota`: não passa por preço nem nota.

    Bloqueios olham `oferta.nome` (mensagem inteira); o nicho olha só
    `texto_nicho` (nome do produto), senão "cozinha" numa linha qualquer
    libera uma geladeira.
    """
    alvo_nicho = texto_nicho or oferta.nome
    if bloqueio := _fora_do_foco(oferta.nome, filtros):
        return False, f"produto fora do foco do grupo (bloqueado: {bloqueio})"
    if filtros.get("nicho") == "auto" and not _bomba_dagua_ok_no_auto(oferta.nome):
        return False, "bomba d'água fora do automotivo"
    if _eh_conteudo_infantil(oferta.nome, filtros):
        return False, "conteúdo infantil bloqueado"

    lojas = filtros.get("lojas")
    if lojas and oferta.loja and oferta.loja.lower() not in [l.lower() for l in lojas]:
        return False, f"loja '{oferta.loja}' não está na lista permitida"

    termos = termos_nicho(filtros)
    casou = _contem_alguma(alvo_nicho, termos) if termos else None
    pela_fonte = (
        nicho_fonte
        if not casou and nicho_fonte and nicho_fonte in (filtros.get("nichos") or [])
        else None
    )
    if termos and not casou and not pela_fonte:
        n = alvo_nicho.lower().replace("á", "a")
        bomba_auto = (
            filtros.get("nicho") == "auto"
            and "bomba" in n
            and "agua" in n
            and _bomba_dagua_ok_no_auto(alvo_nicho)
        )
        if not bomba_auto:
            return False, "fora do nicho do grupo (nenhum termo casou)"
    if motivo_preco := _motivo_preco_espelho(precos, filtros):
        return False, motivo_preco
    nota_minima = int(filtros.get("nota_minima") or 0)
    if nota_minima > 0 and precos is not None and dados_nota is not None:
        nota, _partes = nota_oferta_espelho(precos, dados_nota, oferta.loja)
        if nota < nota_minima:
            return False, f"nota {nota} (mínimo {nota_minima})"
    if casou:
        return True, f"nicho:{casou}"
    return True, f"fonte:{pela_fonte}" if pela_fonte else ""


# Linhas de origem que não entram no título (convite, aviso, CTA vazio…).
_LINHA_RUIDO_ESPELHO = re.compile(
    r"(?i)("
    r"chat\.whatsapp\.com|wa\.me/|"
    r"convide\s+uma\s+amiga|participar\s+do\s+grupo|"
    r"sujeita\s+a\s+altera|"
    r"pagamentos?\s+no\s+pix|"
    r"^\s*compre\s+aqui\s*:?\s*$|"
    r"^\s*link\s*:?\s*$|"
    r"grupo\s+da\s+gio|"
    r"ei,?\s*convide|"
    r"pegar\s+promo|"
    r"siga\s+a\s+nossa\s+p[aá]gina|"
    r"^\W*(?:use\s+(?:o\s+)?)?cupom\s*:"
    r")"
)
_LINHA_SO_PRECO = re.compile(
    r"(?i)^\s*(?:de|por)\s*:?\s*(?:R\$\s*)?\d",
)
# "R$1.000 DE DESCONTO" / "50% OFF" — chamada, não nome do produto.
_LINHA_BANNER_DESCONTO = re.compile(
    r"(?i)("
    r"R\$\s*[\d.,]+\s*(?:de\s+)?desconto|"
    r"desconto\s+de\s+R\$\s*[\d.,]+|"
    r"R\$\s*[\d.,]+\s*off|"
    r"[\d.,]+\s*%\s*off|"
    r"^\W*r\$\s*[\d.,]+\s*$"
    r")"
)


def _normalizar_espacos_espelho(texto: str) -> str:
    # NBSP / fine space do WhatsApp quebram o parse de "R$ 169,90".
    # Fonte decorada (𝐑$, 𝟏.𝟖𝟗𝟗, 𝙋𝙤𝙧) vira ASCII; sem isso o preço não casa.
    # U+200B entre R e $ ("R​$") é comum na Gio e some do "R$".
    dobrado = normalize("NFKC", texto or "")
    for invisivel in ("\u200b", "\u200c", "\u200d", "\ufeff"):
        dobrado = dobrado.replace(invisivel, "")
    return (
        dobrado
        .replace("\u00a0", " ")
        .replace("\u202f", " ")
        .replace("\u2007", " ")
    )


_STOP_TITULO = {
    "de", "da", "do", "das", "dos", "com", "para", "por", "mais", "uma", "uns",
    "um", "em", "no", "na", "nos", "nas", "the", "and", "of",
}


def _linha_slogan(texto: str) -> bool:
    """Faixa de seção, tipo 'COZINHA MAIS PRÁTICA', não o nome do item."""
    nucleo = re.sub(r"[^\w\s]", " ", texto, flags=re.UNICODE)
    palavras = [p for p in nucleo.split() if p]
    if not 2 <= len(palavras) <= 8:
        return False
    if any(any(ch.isdigit() for ch in p) for p in palavras):
        return False
    letras = "".join(ch for p in palavras for ch in p if ch.isalpha())
    return bool(letras) and letras == letras.upper()


def _linha_e_preco(linha: str) -> bool:
    if _LINHA_SO_PRECO.search(linha):
        return True
    sem = _PRECO_BR_RE.sub(" ", linha)
    sem = re.sub(r"(?i)\b(de|por)\b", " ", sem)
    sem = re.sub(r"[\d|:./]+", " ", sem)
    return len(re.sub(r"\W+", "", sem, flags=re.UNICODE)) < 3


def _linha_banner_desconto(linha: str) -> bool:
    """Faixa de desconto ('R$1.000 DE DESCONTO'), não o nome do item."""
    return bool(_LINHA_BANNER_DESCONTO.search(linha or ""))


def _linha_preco_isolado(linha: str) -> bool:
    """'R$ 1.899' ou '✅ R$ 1.899,00'. É o preço, não a faixa 'DE DESCONTO'."""
    return bool(re.match(r"(?i)^\W*R\$\s*[\d.,]+\s*$", linha or ""))


def linhas_uteis_espelho(texto: str) -> list[str]:
    limpo = re.sub(r"https?://\S+", " ", _normalizar_espacos_espelho(texto))
    saida: list[str] = []
    for linha in limpo.splitlines():
        if (
            _LINHA_RUIDO_ESPELHO.search(linha)
            or _linha_e_preco(linha)
            or _linha_banner_desconto(linha)
        ):
            continue
        t = " ".join(linha.split()).strip(" -•*|")
        t = re.sub(r"^[\W_]+", "", t)
        if len(re.sub(r"\W+", "", t, flags=re.UNICODE)) < 3:
            continue
        if len(t) >= 3:
            saida.append(t[:200])
    return saida


_LOJAS_TITULO = {
    "shopee", "mercado", "livre", "magalu", "magazine", "luiza", "amazon", "meli",
}
_VITRINE_RE = re.compile(r"(?i)direto\s+do\s+estoque")
# Campanha Shopee ("Espaço Tecnologia | Shopee 2026"), não o nome do item.
_PAGINA_CAMPANHA_SHOPEE_RE = re.compile(
    r"(?i)^\W*espa[cç]o\s+\w+(\s+\w+)?(\s*[|\-–].*)?$"
)
# Post/landing de cupom (não PDP). Só no começo do título — "use o cupom" em
# produto real não casa.
_TITULO_CUPOM_OFERTA_RE = re.compile(
    r"(?i)^\W*("
    r"cupom(?:s)?\s+de\s+desconto|"
    r"cupons?\s+di[aá]rios?|"
    r"resgate\s+(?:o\s+)?cupom|"
    r"cupom\s+(?:shopee|meli|mercado(?:\s+livre)?|magalu|amazon)|"
    r"cupom(?:s)?\b"
    r")"
)
_PAGINA_CUPOM_RE = re.compile(
    r"(?i)cupons?\s+di[aá]rios?|daily\s+coupons?|voucher\s+offer|"
    r"cupom\s+de\s+desconto|resgate\s+(?:o\s+)?cupom|coupon\s+center|"
    r"central\s+de\s+cupons?"
)


def titulo_de_vitrine(titulo: str) -> bool:
    """Título da loja, não do item. Ex.: 'Direto do estoque da Shopee'."""
    limpo = limpar_titulo_pagina(titulo)
    nucleo = re.sub(r"\b20\d{2}\b", " ", limpo)
    tokens = _tokens_titulo(nucleo)
    produto = tokens - _LOJAS_TITULO - {"brasil", "oficial", "ofertas"}
    if _VITRINE_RE.search(limpo) and not (produto - {"direto", "estoque"}):
        return True
    return bool(tokens) and not produto


def pagina_de_cupom(titulo: str | None) -> bool:
    """OG/título de landing de cupom (ex.: 'Cupons Diários'), não de produto."""
    limpo = limpar_titulo_pagina(titulo or "")
    return bool(limpo) and bool(_PAGINA_CUPOM_RE.search(limpo))


def pagina_de_campanha_shopee(titulo: str | None) -> bool:
    """OG de hub Shopee ('Espaço Tecnologia | Shopee'), não PDP do item."""
    limpo = (titulo or "").strip()
    if not limpo:
        return False
    return bool(_PAGINA_CAMPANHA_SHOPEE_RE.search(limpo))


def mensagem_eh_cupom_espelho(
    titulo: str,
    *,
    pagina: str | None = None,
) -> bool:
    """True quando a origem é cupom/campanha, não anúncio de um item.

    O espelho ainda envia; só não deve montar 'De x por' com preço ornamental.
    """
    if pagina_de_cupom(pagina):
        return True
    limpo = limpar_titulo_pagina(titulo or "")
    if not limpo:
        return False
    return bool(_TITULO_CUPOM_OFERTA_RE.search(limpo))


def titulo_mensagem_espelho(texto: str) -> str:
    """Nome do item. Faixa e título de vitrine não servem."""
    linhas = linhas_uteis_espelho(texto)
    for linha in linhas:
        if not _linha_slogan(linha) and not titulo_de_vitrine(linha):
            return linha
    if linhas:
        return linhas[0]
    limpo = re.sub(r"https?://\S+", " ", _normalizar_espacos_espelho(texto))
    t = " ".join(limpo.split()).strip()
    return (t or "oferta espelhada")[:200]


def texto_nicho_espelho(texto: str) -> str:
    """Nome do produto para o filtro de nicho.

    Só quando nenhuma linha serve de nome (tudo faixa ou vitrine) cai para as
    linhas úteis inteiras — melhor que descartar a oferta.
    """
    linhas = linhas_uteis_espelho(texto)
    for linha in linhas:
        if not _linha_slogan(linha) and not titulo_de_vitrine(linha):
            return linha
    return " ".join(linhas) or titulo_mensagem_espelho(texto)


def _tokens_titulo(texto: str) -> set[str]:
    bruto = re.sub(r"[^\w\s]", " ", (texto or "").lower(), flags=re.UNICODE)
    return {
        p
        for p in bruto.split()
        if len(p) >= 3 and p not in _STOP_TITULO and not p.isdigit()
    }


def _tokens_produto(texto: str) -> set[str]:
    return _tokens_titulo(texto) - _LOJAS_TITULO


def titulo_bate_com_pagina(titulo: str, pagina: str) -> bool:
    """True se o título e o nome da página falam do mesmo item."""
    nosso = _tokens_produto(titulo)
    deles = _tokens_produto(pagina)
    if not nosso or not deles:
        return True
    return bool(nosso & deles)


def titulo_confirmado(titulo: str, pagina: str | None) -> str:
    """Nome do anúncio; página só entra se o anúncio for fraco e ela nomear o item.

    Dois nomes de produto sem tokens em comum (ex.: 'Saco de lixo' vs 'KIT
    PRINCIPIA') mantêm o caption — a foto da mensagem costuma bater com ele,
    e o og:title do short link às vezes aponta outro item.
    """
    if not pagina or titulo_de_vitrine(pagina) or pagina_de_cupom(pagina):
        return titulo
    if titulo_bate_com_pagina(titulo, pagina):
        return titulo
    anuncio_fraco = (
        titulo_de_vitrine(titulo)
        or _linha_slogan(titulo)
        or not _tokens_produto(titulo)
    )
    if not anuncio_fraco:
        return titulo
    return limpar_titulo_pagina(pagina)


def limpar_titulo_pagina(titulo: str) -> str:
    partes = re.split(r"\s+[|\-–]\s+", (titulo or "").strip())
    return (partes[0] or titulo).strip()[:200]


_NUM_PRECO = r"(\d{1,3}(?:\.\d{3})*,\d{2}|\d{1,3}(?:\.\d{3})+|\d+(?:,\d{2})?)"
# Gio risca/negrita o valor: "~R$ 220,44~", "*R$ 149,90*".
_RS = r"[*_~`]*R\$\s*"
_PRECO_BR_RE = re.compile(
    rf"(?i){_RS}{_NUM_PRECO}",
)
# "De: 2.309 | Por: R$1.017" — R$ opcional, mas exige ":" ou "R$" (não "de 10 peças").
_PRECO_DE_RE = re.compile(
    rf"(?i)\bde\s*(?:{_RS}|:\s*(?:{_RS})?){_NUM_PRECO}",
)
# "Por: R$1.017", "por R$ 248,31", "Por apenas: R$208" (até 3 palavras no meio).
_PRECO_POR_RE = re.compile(
    rf"(?i)\bpor(?:\s+[A-Za-zÀ-ÿ]{{1,20}}){{0,3}}\s*(?:{_RS}|:\s*(?:{_RS})?){_NUM_PRECO}",
)
# "De 800$" / "por 50R$" — cifra depois do número, comum nos grupos de origem.
_PRECO_DE_SUFIXO_RE = re.compile(
    rf"(?i)\bde\s*:?\s*{_NUM_PRECO}\s*(?:[*_~`]*R\$|\$)",
)
_PRECO_POR_SUFIXO_RE = re.compile(
    rf"(?i)\bpor(?:\s+[A-Za-zÀ-ÿ]{{1,20}}){{0,3}}\s*:?\s*{_NUM_PRECO}\s*(?:[*_~`]*R\$|\$)",
)
# "12x de R$ 50", "12x 50R$", "12 x $50". Não é "12x 50ml" nem "10x20x30".
_PARCELA_RE = re.compile(
    rf"(?i)(?<![\d.,])(\d{{1,2}})\s*[x×]\s*(de\s+)?"
    rf"((?:[*_~`]*R\$|\$)\s*)?{_NUM_PRECO}(\s*(?:[*_~`]*R\$|\$))?",
)
_POS_NAO_PRECO = re.compile(
    r"(?i)^\s*(?:%|x(?=\d)|cm\b|mm\b|ml\b|kg\b|mg\b|"
    r"un\b|unid|pç|peças|pecas|pcs?\b|pol\b|w\b|mah\b|gb\b)",
)
# Só a keyword — o código vem nos tokens seguintes (pula loja/ruído).
_CUPOM_KW_RE = re.compile(
    r"(?ix)"
    r"(?:use\s+(?:o\s+)?|aplica(?:r)?\s+(?:o\s+)?|com\s+|mais\s+|\+\s*)?"
    r"cupom(?:\s+de\s+desconto)?"
    r"|"
    r"c[oó]digo(?:\s+do\s+cupom)?"
)
# Linha só com ticket + código (sem a palavra cupom): "🎟️ SUPEROFERTA"
_CUPOM_TICKET_RE = re.compile(
    r"(?i)(?:🎟️|🎫)\s*[*_~`]{0,2}([A-Za-z0-9][A-Za-z0-9\-]{2,15})[*_~`]{0,2}\b"
)
_CUPOM_TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-]{2,15}")
_CUPOM_DENY = frozenset(
    {
        "HTTP",
        "HTTPS",
        "MLB",
        "JSON",
        "TYPE",
        "CUPOM",
        "CUPONS",
        "OFF",
        "PIX",
        "LINK",
        "AQUI",
        "SHOP",
        "SHOPEE",
        "MAGALU",
        "MELI",
        "AMAZON",
        "MERCADO",
        "LIVRE",
        "PARA",
        "HOJE",
        "LIBERADO",
        "DISPONIVEL",
        "DISPONÍVEL",
        "DESCONTO",
        "GANHAR",
        "PROMOCIONAL",
        "PRODUTO",
        "COMPRA",
        "USAR",
        "USE",
        "APLICAR",
        "CODIGO",
        "CÓDIGO",
        "VALIDO",
        "VÁLIDO",
        "CHECKOUT",
        "APENAS",
        "INFORMADO",
        "CHEGAR",
        "VALOR",
        # CTA da Gio ("Resgate aqui" / "Compre aqui"), não código digitável.
        "RESGATE",
        "RESGATAR",
        "RESGATEAQUI",
        "COMPRE",
        "COMPRAR",
        "PEGAR",
        "PROMO",
        "PROMOCAO",
        "PROMOÇÃO",
        "CLIQUE",
        "CLICA",
        "TOQUE",
        "TOCA",
        "ABAIXO",
    }
)


def _parse_preco_br(raw: str) -> float | None:
    texto = _normalizar_espacos_espelho(raw).strip()
    if not texto:
        return None
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    else:
        texto = texto.replace(".", "")
    try:
        valor = float(texto)
    except ValueError:
        return None
    return valor if valor > 0 else None


def _texto_sem_banner_desconto(texto: str) -> str:
    """Tira faixas 'R$1.000 DE DESCONTO' pra não virar preço do produto.

    Linha que é só o valor ('✅ R$ 1.899') fica, salvo se o resto já tem preço
    — aí ela é a chamada 'R$ 1.000' e o De/Por vale.
    """
    linhas = []
    for linha in (texto or "").splitlines():
        if _linha_banner_desconto(linha) and not _linha_preco_isolado(linha):
            continue
        linhas.append(linha)
    if any(_linha_preco_isolado(linha) for linha in linhas):
        resto = "\n".join(linha for linha in linhas if not _linha_preco_isolado(linha))
        if _match_de(resto) or _match_por(resto) or _PRECO_BR_RE.search(resto):
            linhas = [linha for linha in linhas if not _linha_preco_isolado(linha)]
    return "\n".join(linhas)


# Frete, cashback e mínimo de compra não são o preço do produto (regras e casos
# portados do Pega Oferta, src/lib/preco.ts). Frete: valor depois de "frete" na
# mesma linha, com até 12 palavras no meio; vírgula, ponto, "!" e "|" fecham a
# frase. "frete grátis por R$ 99" e "frete Full por R$ 99" são o preço.
_FRETE_GRATIS_RE = re.compile(r"(?i)^(?:gr[aá]tis|gratuito|free|incluso|inclu[ií]do)$")
_FRETE_VALOR_RE = re.compile(
    r"(?i)frete((?:(?:[ \t]*[:=\u2013-][ \t]*|[ \t]+)[A-Za-zÀ-ÿ0-9/]+){0,12})"
    r"[ \t]*[:=\u2013-]?[ \t]*[*_~`]*R\$\s*([\d.,]+)"
)
_ANUNCIA_PRECO_RE = re.compile(r"(?i)^(?:por|apenas|s[oó]|agora|hoje)$")
_VERBO_DO_FRETE_RE = re.compile(r"(?i)^(?:sai|saindo|fica|ficando|custa|custando|[eé]|est[aá]|vai|vem)$")
_VALOR_DE_CASHBACK_RE = re.compile(r"(?i)[*_~`]*R\$\s*\d[\d.,]*[ \t]*(?:(?:de|em|no)[ \t]+)?cashback\b")
_VALOR_QUE_NAO_E_PRECO_RE = re.compile(
    r"(?i)(?:acima\s+de\s*|compras?\s+(?:a\s+partir\s+)?de\s*|m[ií]nimo\s+(?:de\s*)?"
    r"|cashback\s+(?:de\s*)?|economi[az]e?\s+(?:de\s*)?)[*_~`]*R\$\s*[\d.,]+"
)


def _fala_do_frete(meio: str) -> bool:
    """"frete por R$ 12" e "frete sai por R$ 12" são frete; "frete Full por R$ 99" é o preço."""
    palavras = [p for p in re.split(r"[^A-Za-zÀ-ÿ0-9/]+", meio) if p]
    if any(_FRETE_GRATIS_RE.match(p) for p in palavras):
        return False
    return all(
        not _ANUNCIA_PRECO_RE.match(p)
        or i == 0
        or _VERBO_DO_FRETE_RE.match(palavras[i - 1])
        or _ANUNCIA_PRECO_RE.match(palavras[i - 1])
        for i, p in enumerate(palavras)
    )


def _texto_sem_frete_e_cashback(texto: str) -> tuple[str, list[float]]:
    """Texto sem os valores de frete, cashback e mínimo de compra, e os fretes tirados."""
    fretes: list[float] = []

    def trocar(match: re.Match[str]) -> str:
        meio = match.group(1)
        if not _fala_do_frete(meio):
            return match.group(0)
        # "frete Full de R$ 149,90 por R$ 99,90" é o de/por do produto.
        depois = texto[match.end() :]
        if re.search(r"(?i)(?:^|[^A-Za-zÀ-ÿ0-9])de$", meio) and re.match(
            r"(?i)^[ \t]*~?[ \t]*\*?[ \t]*por\b", depois
        ):
            return match.group(0)
        if (valor := _parse_preco_br(match.group(2).rstrip(".,"))) is not None:
            fretes.append(valor)
        return " "

    sem_frete = _FRETE_VALOR_RE.sub(trocar, texto)
    limpo = _VALOR_QUE_NAO_E_PRECO_RE.sub(" ", _VALOR_DE_CASHBACK_RE.sub(" ", sem_frete))
    return limpo, fretes


class _Parcela(NamedTuple):
    n: int
    valor: float
    inicio: int
    fim: int


class PrecosMensagem(NamedTuple):
    atual: float | None
    anterior: float | None
    parcelas: int | None = None
    valor_parcela: float | None = None
    so_parcela: bool = False


def _total_parcelas(n: int, valor: float) -> float:
    """n × valor da parcela, em reais com 2 casas. Evita 12 * 49.90 virar lixo de float."""
    centavos = round(valor * 100)
    return (n * centavos) / 100


def _sobrepoe(a0: int, a1: int, b0: int, b1: int) -> bool:
    return a0 < b1 and b0 < a1


def _match_de(texto: str) -> re.Match[str] | None:
    return _PRECO_DE_RE.search(texto) or _PRECO_DE_SUFIXO_RE.search(texto)


def _match_por(texto: str) -> re.Match[str] | None:
    return _PRECO_POR_RE.search(texto) or _PRECO_POR_SUFIXO_RE.search(texto)


def _achar_parcela(texto: str) -> _Parcela | None:
    """Primeira parcela que é dinheiro, de preferência a que vem depois de 'por'."""
    candidatos: list[_Parcela] = []
    for match in _PARCELA_RE.finditer(texto):
        n = int(match.group(1))
        if not 2 <= n <= 48:
            continue
        if _POS_NAO_PRECO.match(texto[match.end() :]):
            continue
        valor = _parse_preco_br(match.group(4))
        if valor is None:
            continue
        tem_de = bool(match.group(2))
        tem_moeda = bool(match.group(3) or match.group(5))
        antes = texto[max(0, match.start() - 16) : match.start()]
        tem_gancho = bool(re.search(r"(?i)(?:por|parcela|vezes|at[eé])\s*$", antes))
        if not (tem_de or tem_moeda or tem_gancho):
            continue
        candidatos.append(_Parcela(n, valor, match.start(), match.end()))
    if not candidatos:
        return None
    for parcela in candidatos:
        antes = texto[max(0, parcela.inicio - 24) : parcela.inicio]
        if re.search(r"(?i)\bpor\b", antes):
            return parcela
    return candidatos[0]


def _de_fora_da_parcela(texto: str, parcela: _Parcela) -> float | None:
    for regex in (_PRECO_DE_RE, _PRECO_DE_SUFIXO_RE):
        for match in regex.finditer(texto):
            if _sobrepoe(match.start(), match.end(), parcela.inicio, parcela.fim):
                continue
            valor = _parse_preco_br(match.group(1))
            if valor:
                return valor
    return None


def _por_a_vista(texto: str, parcela: _Parcela) -> float | None:
    """Preço 'por' que não é a contagem nem o valor da parcela."""
    for regex in (_PRECO_POR_RE, _PRECO_POR_SUFIXO_RE):
        for match in regex.finditer(texto):
            if _sobrepoe(match.start(), match.end(), parcela.inicio, parcela.fim):
                continue
            valor = _parse_preco_br(match.group(1))
            if valor is None:
                continue
            if abs(valor - parcela.n) < 0.01 or abs(valor - parcela.valor) < 0.01:
                continue
            return valor
    return None


def _a_vista_restante(texto: str, parcela: _Parcela, de: float | None) -> float | None:
    """R$ solto que não é o 'de' nem o miolo da parcela. Ex.: 'R$ 499 em até 12x de R$ 41,58'."""
    for match in _PRECO_BR_RE.finditer(texto):
        if _sobrepoe(match.start(), match.end(), parcela.inicio, parcela.fim):
            continue
        valor = _parse_preco_br(match.group(1))
        if valor is None:
            continue
        if de is not None and abs(valor - de) < 0.01:
            continue
        if abs(valor - parcela.valor) < 0.01 or abs(valor - parcela.n) < 0.01:
            continue
        return valor
    return None


def _extrair_precos_simples(texto_n: str) -> tuple[float | None, float | None]:
    de = _match_de(texto_n)
    por = _match_por(texto_n)
    if de and por:
        anterior = _parse_preco_br(de.group(1))
        atual = _parse_preco_br(por.group(1))
        if atual and anterior and anterior - atual >= 0.01:
            return atual, anterior
        if atual:
            return atual, None
    valores = [
        v
        for m in _PRECO_BR_RE.finditer(texto_n)
        if (v := _parse_preco_br(m.group(1))) is not None
    ]
    if not valores:
        return None, None
    if len(valores) == 1:
        return valores[0], None
    primeiro, segundo = valores[0], valores[1]
    if abs(primeiro - segundo) < 0.01:
        return primeiro, None
    # "De R$ maior por R$ menor" — ou o inverso na ordem do texto.
    atual = min(primeiro, segundo)
    anterior = max(primeiro, segundo)
    return atual, anterior


def _extrair_com_parcela(texto_n: str, parcela: _Parcela) -> PrecosMensagem:
    de = _de_fora_da_parcela(texto_n, parcela)
    a_vista = _por_a_vista(texto_n, parcela)
    if a_vista is None:
        a_vista = _a_vista_restante(texto_n, parcela, de)
    if a_vista is not None:
        anterior = de if de is not None and de - a_vista >= 0.01 else None
        return PrecosMensagem(a_vista, anterior, parcela.n, parcela.valor)
    total = _total_parcelas(parcela.n, parcela.valor)
    anterior = de if de is not None and de - total >= 0.01 else None
    return PrecosMensagem(total, anterior, parcela.n, parcela.valor, True)


def ler_precos_mensagem(texto: str) -> PrecosMensagem:
    """Preço à vista, preço antigo e, quando houver, o parcelamento da origem.

    '12x de R$ 50' não é R$ 50. Sem à vista ao lado, o preço comparável é o
    total (12 × 50) e a mensagem continua dizendo a parcela. Frete, cashback e
    mínimo de compra não contam; se o único valor era o de "frete", ele é o
    preço (perder a oferta é pior que esse frete ser o preço).
    """
    texto_n, fretes = _texto_sem_frete_e_cashback(
        _texto_sem_banner_desconto(_normalizar_espacos_espelho(texto))
    )
    parcela = _achar_parcela(texto_n)
    if parcela is None:
        atual, anterior = _extrair_precos_simples(texto_n)
        if atual is None and fretes:
            return PrecosMensagem(fretes[0], None)
        return PrecosMensagem(atual, anterior)
    return _extrair_com_parcela(texto_n, parcela)


def extrair_precos_mensagem(texto: str) -> tuple[float | None, float | None]:
    """Retorna (preço atual, preço anterior) a partir de 'R$ …' / De:/Por:."""
    info = ler_precos_mensagem(texto)
    return info.atual, info.anterior


def _cupom_espelho_ok(codigo: str | None) -> str | None:
    raw = (codigo or "").strip().upper().replace("-", "")
    if re.fullmatch(r"[A-Z0-9]{4,16}", raw) is None:
        return None
    if raw in _CUPOM_DENY:
        return None
    return raw


def _sem_urls(texto: str) -> str:
    """Tira http(s) pra o slug do meli.la/shopee não virar 'cupom'."""
    return re.sub(r"https?://\S+", " ", texto or "", flags=re.I)


_CUPOM_CTA_LINK_RE = re.compile(
    r"(?i)\b(?:resgate|compre|pegar(?:\s+promo(?:[cç][aã]o)?)?)\s+aqui\b"
)


def _tokens_cupom_na_cauda(cauda: str) -> list[str]:
    """Códigos na cauda da keyword; para antes de CTA de link (Resgate/Compre)."""
    if not cauda:
        return []
    pedaco = _CUPOM_CTA_LINK_RE.split(cauda, maxsplit=1)[0]
    out: list[str] = []
    for tok in _CUPOM_TOKEN_RE.findall(pedaco):
        codigo = _cupom_espelho_ok(tok)
        if codigo:
            out.append(codigo)
    return out


def _candidatos_cupom(bloco: str) -> list[str]:
    """Códigos digitáveis; só na linha do 'cupom' (ou na seguinte se for só o código).

    Não varre título/produto: com dois shorts (resgate+compra) a janela antiga
    puxava 'FORNO'/'INDU' e a Gio/Shopee virava *RESGATE*/*COMPRE*.
    """
    limpo = _sem_urls(bloco)
    encontrados: list[str] = []
    linhas = limpo.splitlines()
    for i, linha in enumerate(linhas):
        for match in _CUPOM_KW_RE.finditer(linha):
            encontrados.extend(_tokens_cupom_na_cauda(linha[match.end() :]))
            if encontrados:
                continue
            # "Use o cupom 👇\nTECHVIP" — código sozinho na próxima linha.
            for j in range(i + 1, min(i + 3, len(linhas))):
                prox = linhas[j].strip()
                if not prox:
                    continue
                if _CUPOM_CTA_LINK_RE.search(prox) or re.search(
                    r"(?i)\b(?:de|por)\b|R\$|https?://", prox
                ):
                    break
                so_codigo = _tokens_cupom_na_cauda(prox)
                # Linha de código curto: evita engolir nome de produto.
                if so_codigo and len(prox) <= 40:
                    encontrados.extend(so_codigo)
                    break
                break
        for match in _CUPOM_TICKET_RE.finditer(linha):
            # "🎟️ Use o cupom" não é código; "🎟️ MEGA50" sim.
            if _CUPOM_KW_RE.search(linha):
                continue
            codigo = _cupom_espelho_ok(match.group(1))
            if codigo:
                encontrados.append(codigo)
        for bruto in re.findall(r"\*([A-Za-z0-9\-]{4,16})\*", linha):
            codigo = _cupom_espelho_ok(bruto)
            if codigo:
                encontrados.append(codigo)
    # Dedup preservando ordem.
    vistos: set[str] = set()
    unicos: list[str] = []
    for code in encontrados:
        if code not in vistos:
            vistos.add(code)
            unicos.append(code)
    # Preferir dígito só se o token misturar letra+dígito (L40FH…), não "10" puro.
    mistos = [
        c
        for c in unicos
        if any(ch.isdigit() for ch in c) and any(ch.isalpha() for ch in c)
    ]
    return mistos or unicos


def mensagem_menciona_cupom(texto: str) -> bool:
    """True se a origem fala em cupom (mesmo sem código digitável)."""
    limpo = _sem_urls(texto or "").casefold()
    # Evita cupons?+re.I (no CPython, `s?` com IGNORECASE não casa "cupom").
    return "cupom" in limpo or "🎟️" in (texto or "") or "🎫" in (texto or "")


def extrair_cupom_mensagem(texto: str) -> str | None:
    """Cupom digitável na origem — prioriza linha perto do link de compra."""
    texto_n = _normalizar_espacos_espelho(texto)
    linhas = texto_n.splitlines()
    # 1) Linhas vizinhas a URL de marketplace (onde o cupom costuma aparecer).
    idxs_link = [
        i
        for i, linha in enumerate(linhas)
        if re.search(
            r"https?://(?:\S+\.)?(?:shopee|meli\.la|mercadolivre|amazon|magalu|magazinevoce)",
            linha,
            re.I,
        )
    ]
    idxs_viz: list[int] = []
    vistos_idx: set[int] = set()
    for i in idxs_link:
        for j in range(max(0, i - 4), min(len(linhas), i + 5)):
            if j not in vistos_idx:
                vistos_idx.add(j)
                idxs_viz.append(j)
    vizinhas = [linhas[j] for j in idxs_viz]
    for bloco in ("\n".join(vizinhas), texto_n):
        candidatos = _candidatos_cupom(bloco)
        if candidatos:
            return candidatos[0]
    return None


def extrair_link_resgate_cupom(texto: str) -> str | None:
    """URL do 'Resgate aqui' / linha de cupom — distinto do 'Compre aqui'.

    Na Gio a Shopee manda cupom só com link de campanha, sem código digitável.
    """
    from core.link_parser import detectar_loja

    texto_n = _normalizar_espacos_espelho(texto)
    for match in re.finditer(r"https?://[^\s<>\"'\)\]]+", texto_n or "", re.I):
        url = match.group(0).rstrip(".,;:!?)】》\"'")
        if not detectar_loja(url):
            continue
        inicio_linha = texto_n.rfind("\n", 0, match.start()) + 1
        linha = texto_n[inicio_linha : match.start()].casefold()
        if re.search(r"compre\s+aqui|pegar\s+promo|🛒", linha):
            continue
        if re.search(r"resgate|cupom|voucher|🎟️|🎫", linha):
            return url
    return None
