"""Loop principal: busca ofertas, filtra, deduplica e envia ao WhatsApp.

1ª fase (baseline): marca estoque atual sem enviar.
Depois: só ofertas novas/quentes — com freio anti-ban no WhatsApp.
"""

from __future__ import annotations

import copy
import hashlib
import json
import time
from contextlib import nullcontext
from typing import Any, Callable
from uuid import UUID

from sqlalchemy.orm import Session

from core import db, relevancia, relogio, repositories
from core.config_provider import bot_runtime_atual
from core.credentials import platforms_with_usable_credentials
from core.cupom_cadencia import intervalo_cupom_minutos
from core.models import Oferta
from core.platforms import affiliate
from core.platforms.base import OfertaCapturada
from core.settings import settings
from worker import commands, cupom_card, dedup, formatter, telemetry, whatsapp
from worker.channels import (
    bot_atual,
    canal_atual,
    grupo_db_id,
    grupo_whatsapp,
    load_filtros,
    nome_canal,
    usar_canal,
)
from worker.filters import passa_nos_filtros
from worker.logger import logger
from worker.ranking import comissao_estimada_reais, pontuar
from worker.sources import FONTES

_baseline_ciclos_feitos: dict[str, int] = {}
_ciclo_n: dict[str, int] = {}
_silencio_avisado: set[str] = set()
_avisos_publico: dict[str, float] = {}


def _tenant_id_atual() -> UUID:
    runtime = bot_runtime_atual()
    if runtime is None:
        raise ValueError("sem bot em execução")
    return runtime.owner_id


def _motivo_publico(oferta: OfertaCapturada, filtros: dict) -> str:
    publico = filtros.get("publico_alvo", "")
    if not publico.strip() or (oferta.categoria or "").lower() in {
        "cupom",
        "campanha",
        "promocao",
        "promoção",
    }:
        return ""
    classificador = filtros.get("classificador_publico", "jev")
    if not relevancia.chave_disponivel(classificador):
        return ""
    dados = [
        classificador,
        publico,
        filtros.get("relevancia_minima", 0.6),
        relevancia.normalizar_nome(oferta.nome),
    ]
    return "publico:" + hashlib.sha256(json.dumps(dados).encode()).hexdigest()


def _avaliar_publico(
    session: Session,
    oferta_db: Oferta,
    oferta: OfertaCapturada,
    filtros: dict,
    grupos: tuple[str, ...],
) -> tuple[bool, float | None]:
    """Uma classificação por oferta/bot, antes do freio e de qualquer envio."""
    motivo = _motivo_publico(oferta, filtros)
    if not motivo:
        return True, None
    probabilidade = relevancia.avaliar_publico(
        oferta.nome,
        oferta.loja,
        oferta.preco,
        filtros["publico_alvo"],
        filtros.get("classificador_publico", "jev"),
    )
    runtime = bot_atual()
    if probabilidade is None:
        bot = str(runtime.id) if runtime else canal_atual()
        agora = time.monotonic()
        ultimo_aviso = _avisos_publico.get(bot)
        if ultimo_aviso is None or agora - ultimo_aviso >= 600:
            _avisos_publico[bot] = agora
            logger.warning(
                f"[{nome_canal()}] Público sem avaliação; seguindo com os filtros habituais."
            )
        return True, None
    if probabilidade < filtros.get("relevancia_minima", 0.6):
        logger.info(
            f"Fora do público (p={probabilidade:.2f} "
            f"{filtros.get('classificador_publico', 'jev')}): {oferta.nome[:60]}"
        )
        for grupo in grupos:
            with _contexto_do_grupo(runtime, grupo):
                repositories.registrar_visto(
                    session,
                    oferta_db.id,
                    oferta.preco,
                    grupo=grupo,
                    bot_id=runtime.id if runtime else None,
                    group_id=grupo_db_id(),
                    motivo=motivo,
                )
        return False, probabilidade
    return True, probabilidade


def _telemetria_best_effort(
    func: Callable[..., Any], *args: Any, default: Any = None, **kwargs: Any
) -> Any:
    try:
        return func(*args, **kwargs)
    except Exception as exc:
        logger.debug(f"Telemetria ignorada para preservar o ciclo: {exc}")
        return default


_NOME_DA_PRIORIDADE = {
    "mercado_livre": "Mercado Livre",
    "shopee": "Shopee",
    "magalu": "Magalu",
    "amazon": "Amazon",
}


def _prioridade_do_ciclo(filtros: dict, n: int) -> tuple[str, bool]:
    """Devolve a loja que começa a fila e se ela vai inteira na frente com reserva.

    `alternar` reveza: ciclo ímpar Shopee, par Mercado Livre. Uma loja escolhida
    fica na frente; as outras permanecem de reserva no mesmo ciclo.
    """
    escolha = filtros.get("prioridade_loja") or "alternar"
    nome = _NOME_DA_PRIORIDADE.get(str(escolha))
    if nome:
        return nome, True
    return ("Shopee" if n % 2 == 1 else "Mercado Livre"), False


def _intercalar_lojas(
    ofertas: list[OfertaCapturada], prioridade: str, empilhar: bool = False
) -> list[OfertaCapturada]:
    """MELI e Shopee se revezam; `prioridade` começa a fila pra não ficar só uma loja.

    Com `empilhar`, a loja escolhida vai inteira na frente e a outra fica de reserva.
    """
    if empilhar:
        preferidas = [oferta for oferta in ofertas if oferta.loja == prioridade]
        reserva = [oferta for oferta in ofertas if oferta.loja != prioridade]
        return [*preferidas, *reserva]
    from collections import defaultdict, deque

    filas: dict[str, deque] = defaultdict(deque)
    for o in ofertas:
        filas[o.loja].append(o)
    lojas = sorted(filas.keys(), key=lambda l: (0 if l == prioridade else 1, l))
    out: list[OfertaCapturada] = []
    while any(filas.values()):
        for loja in lojas:
            if filas[loja]:
                out.append(filas[loja].popleft())
    return out


def _priorizar_comissao(
    produtos: list[OfertaCapturada], origem_produtos: str
) -> list[OfertaCapturada]:
    """Dentro de cada loja, quem tem taxa estimada maior vai na frente.

    Sem taxa, a oferta fica no fim da fila da loja, na ordem que já tinha.
    Campanha não muda de lugar. O score de mais vendidos só desempata.
    """
    categorias_conteudo = {"campanha", "promocao", "promoção"}
    filas: dict[str, Any] = {}
    for loja in {o.loja for o in produtos}:
        itens = [
            (indice, oferta)
            for indice, oferta in enumerate(produtos)
            if oferta.loja == loja and (oferta.categoria or "").lower() not in categorias_conteudo
        ]

        def chave(par: tuple[int, OfertaCapturada], origem: str = origem_produtos) -> tuple:
            indice, oferta = par
            estimada = comissao_estimada_reais(oferta)
            if estimada is None:
                return (1, 0.0, indice)
            desempate = -pontuar(oferta) if origem != "novidades" else indice
            return (0, -estimada, desempate)

        filas[loja] = iter(oferta for _, oferta in sorted(itens, key=chave))
    return [
        oferta
        if (oferta.categoria or "").lower() in categorias_conteudo
        else next(filas[oferta.loja])
        for oferta in produtos
    ]


def _cupons_na_frente(
    cupons: list[OfertaCapturada], prioridade: str, indireta: bool
) -> list[OfertaCapturada] | None:
    """Com cadência/novo cupom, preferida na frente e a outra de reserva."""
    if not indireta:
        return None
    frente = [cupom for cupom in cupons if cupom.loja == prioridade]
    reserva = [cupom for cupom in cupons if cupom.loja != prioridade]
    return frente + reserva


def _cupom_deve_disputar_vaga(
    ofertas: list[OfertaCapturada], filtros: dict | None = None
) -> bool:
    """True se passou o intervalo desde o último cupom ou há cupom novo (nunca enviado)."""
    cupons = [o for o in ofertas if (o.categoria or "").lower() == "cupom"]
    if not cupons:
        return False
    intervalo = intervalo_cupom_minutos(filtros)
    runtime = bot_runtime_atual()
    grupos = tuple(runtime.group_ids) if runtime and runtime.group_ids else (None,)
    try:
        tenant_id = _tenant_id_atual()
    except ValueError:
        return True
    with db.get_session() as session:
        for grupo in grupos:
            minutos = repositories.minutos_desde_ultimo_cupom(
                session, grupo=grupo, tenant_id=tenant_id
            )
            if minutos is None or minutos >= intervalo:
                return True
            for cupom in cupons:
                if not cupom.sku:
                    continue
                if not repositories.sku_ja_enviado(
                    session,
                    cupom.sku,
                    cupom.loja,
                    grupo=grupo,
                    tenant_id=tenant_id,
                ):
                    return True
    return False


def _ordenar_envio(
    ofertas: list[OfertaCapturada],
    n: int,
    prioridade: str,
    origem_produtos: str = "novidades",
    empilhar: bool = False,
    cupom_indireta: bool = False,
) -> list[OfertaCapturada]:
    cupons = [o for o in ofertas if (o.categoria or "").lower() == "cupom"]
    produtos = [o for o in ofertas if (o.categoria or "").lower() != "cupom"]
    if origem_produtos != "novidades":
        # Ordena só os produtos, preservando as posições das campanhas na fila de cada loja.
        categorias_conteudo = {"campanha", "promocao", "promoção"}
        filas = {
            loja: iter(
                sorted(
                    [
                        o
                        for o in produtos
                        if o.loja == loja and (o.categoria or "").lower() not in categorias_conteudo
                    ],
                    key=pontuar,
                    reverse=True,
                )
            )
            for loja in {o.loja for o in produtos}
        }
        produtos = [
            o if (o.categoria or "").lower() in categorias_conteudo else next(filas[o.loja])
            for o in produtos
        ]
    if empilhar:
        preferidos = [cupom for cupom in cupons if cupom.loja == prioridade]
        reserva = [cupom for cupom in cupons if cupom.loja != prioridade]
        cupons = [*preferidos, *reserva]
    produtos = _priorizar_comissao(produtos, origem_produtos)
    produtos = _intercalar_lojas(produtos, prioridade, empilhar)
    indiretos = _cupons_na_frente(cupons, prioridade, cupom_indireta)
    if indiretos is not None:
        return [*indiretos, *produtos]
    # Sem venda indireta, o cupom não rouba a vaga do produto a cada ciclo.
    return [*produtos, *cupons]


def _salvar_oferta(session, oferta: OfertaCapturada):
    return repositories.upsert_oferta(
        session,
        {
            "nome": oferta.nome,
            "preco": oferta.preco,
            "preco_anterior": oferta.preco_anterior,
            "desconto": oferta.desconto,
            "loja": oferta.loja,
            "categoria": oferta.categoria,
            "url": oferta.url,
            "imagem": oferta.imagem,
            "sku": oferta.sku,
        },
    )


def _baseline_oferta(session, oferta: OfertaCapturada, filtros: dict) -> bool:
    passou, motivo = passa_nos_filtros(oferta, filtros)
    if not passou:
        logger.debug(f"Baseline descartada '{oferta.nome[:60]}': {motivo}")
        return False

    oferta_db = _salvar_oferta(session, oferta)
    grupo = grupo_whatsapp()
    if repositories.ja_conhecida(session, oferta_db.id, grupo=grupo, tenant_id=_tenant_id_atual()):
        return False
    runtime = bot_atual()
    repositories.registrar_visto(
        session,
        oferta_db.id,
        oferta.preco,
        grupo=grupo,
        bot_id=runtime.id if runtime else None,
        group_id=grupo_db_id(),
    )
    return True


def _freio_anti_ban(
    session, filtros: dict, grupo: str, oferta: OfertaCapturada | None = None
) -> tuple[bool, str]:
    """Ritmo da produção ou do próprio teste, mantendo proteção por grupo.

    Cupom e produto são trilhas separadas: intervalo/rajada de produto ignoram
    envios de cupom; cupom só usa a própria cadência (+ tetos hora/dia).
    """
    from datetime import timedelta

    runtime = bot_runtime_atual()
    if runtime is None:
        return False, "freio: sem bot em execução"
    teste = runtime.is_test
    escopo = {
        "tenant_id": runtime.owner_id,
        **({"escopo_bot_id": runtime.id} if teste else {"excluir_bots_teste": True}),
    }
    limite = "no bot de teste" if teste else "na conta"
    eh_cupom = bool(oferta and (oferta.categoria or "").lower() == "cupom")
    # Produto com cupom digitável na origem (espelho): fura intervalo/rajada e
    # teto/hora do grupo — cupom esgota; tetos globais da conta continuam (ADR-044).
    from worker.filters import _cupom_espelho_ok

    tem_cupom_origem = bool(
        oferta
        and not eh_cupom
        and _cupom_espelho_ok(getattr(oferta, "codigo_cupom", None))
    )
    decorridos_conta = repositories.minutos_desde_ultimo_envio(
        session, excluir_cupons=True, **escopo
    )

    if not eh_cupom and not tem_cupom_origem:
        intervalo_min = filtros.get("intervalo_minutos_entre_ofertas")
        if (
            intervalo_min
            and decorridos_conta is not None
            and decorridos_conta < float(intervalo_min)
        ):
            falta = float(intervalo_min) - decorridos_conta
            return False, f"freio: intervalo {intervalo_min} min {limite} (faltam ~{falta:.0f} min)"

        max_rajada = int(filtros.get("max_ofertas_por_rajada") or 0)
        janela = float(filtros.get("janela_rajada_minutos") or 12)
        pausa = float(filtros.get("pausa_entre_rajadas_minutos") or 0)
        if max_rajada and pausa:
            n_janela = repositories.contar_envios_desde(
                session,
                relogio.agora_banco() - timedelta(minutes=janela),
                excluir_cupons=True,
                **escopo,
            )
            if n_janela >= max_rajada and decorridos_conta is not None and decorridos_conta < pausa:
                falta = pausa - decorridos_conta
                return False, (
                    f"freio: rajada de {n_janela}/{max_rajada} {limite} — "
                    f"pausa {pausa:.0f} min (faltam ~{falta:.0f} min)"
                )

    max_hora_grupo = filtros.get("max_ofertas_por_hora")
    if (
        not tem_cupom_origem
        and max_hora_grupo
        and repositories.contar_envios_ultima_hora(
            session, grupo=grupo, tenant_id=_tenant_id_atual()
        )
        >= int(max_hora_grupo)
    ):
        return False, f"freio: limite {max_hora_grupo}/hora neste grupo"

    max_hora_global = filtros.get("max_ofertas_globais_por_hora")
    if max_hora_global and repositories.contar_envios_desde(
        session, relogio.agora_banco() - timedelta(hours=1), **escopo
    ) >= int(max_hora_global):
        return False, f"freio: limite {max_hora_global}/hora {limite}"

    max_dia_grupo = filtros.get("max_ofertas_por_dia")
    if max_dia_grupo not in (None, 0, "0") and repositories.contar_envios_hoje(
        session, grupo=grupo, tenant_id=_tenant_id_atual()
    ) >= int(max_dia_grupo):
        return False, f"freio: limite {max_dia_grupo}/dia neste grupo"

    max_dia_global = filtros.get("max_ofertas_globais_por_dia")
    if max_dia_global not in (None, 0, "0") and repositories.contar_envios_desde(
        session, relogio.inicio_do_dia_banco(), **escopo
    ) >= int(max_dia_global):
        return False, f"freio: limite {max_dia_global}/dia {limite}"

    if oferta and (oferta.categoria or "").lower() == "cupom":
        intervalo = intervalo_cupom_minutos(filtros)
        minutos = repositories.minutos_desde_ultimo_cupom(
            session, grupo=grupo, tenant_id=_tenant_id_atual()
        )
        if minutos is not None and minutos < intervalo:
            # Cupom novo (SKU nunca enviado) fura a cadência; repetido espera o intervalo.
            sku = getattr(oferta, "sku", None)
            if sku and repositories.sku_ja_enviado(
                session, sku, oferta.loja, grupo=grupo, tenant_id=_tenant_id_atual()
            ):
                falta = intervalo - minutos
                return False, f"freio: próximo cupom em {falta:.0f} min"
            if not sku:
                falta = intervalo - minutos
                return False, f"freio: próximo cupom em {falta:.0f} min"

    return True, ""


def _enviar_oferta_no_grupo(session, oferta: OfertaCapturada, oferta_db) -> str:
    """Envia uma oferta ja escolhida para o grupo ativo e registra o resultado."""
    grupo = grupo_whatsapp()
    if oferta.desconto is not None:
        logger.info(f"Desconto: {oferta.desconto}%")

    current_group_id = grupo_db_id()
    affiliate_link = affiliate.garantir_afiliado(
        oferta.loja,
        oferta.url,
        group_id=current_group_id,
        origin_url=oferta.product_url,
    )
    if not affiliate.afiliado_pertence_ao_bot(affiliate_link):
        logger.error(
            f"[{nome_canal()}] Link de afiliado de outro bot; pulando "
            f"'{oferta.nome[:60]}'."
        )
        return "afiliado"
    oferta.url = str(affiliate_link)
    if not affiliate.link_rastreado(oferta.loja, oferta.url):
        logger.debug(f"[{nome_canal()}] Sem link de afiliado; pulando '{oferta.nome[:60]}'.")
        return "afiliado"
    envio_sub_id = getattr(affiliate_link, "sub_id", None)
    if oferta.url_carrinho:
        oferta.url_carrinho = str(
            affiliate.garantir_afiliado(
                oferta.loja,
                oferta.url_carrinho,
                group_id=current_group_id,
            )
        )
    if (oferta.categoria or "").lower() == "cupom":
        try:
            card = cupom_card.gerar_card(oferta)
            if card:
                oferta.imagem = card
        except Exception as e:
            logger.warning(f"Não deu pra gerar print do cupom: {e}")

    if not oferta.imagem:
        logger.info(f"[{nome_canal()}] Sem representação; oferta não enviada.")
        return "sem_foto"

    mensagem = formatter.montar_mensagem(oferta)

    logger.info(f"[{nome_canal()}] Enviando para WhatsApp...")
    sucesso = whatsapp.enviar_mensagem(mensagem, imagem=oferta.imagem, grupo=grupo)

    repositories.registrar_envio(
        session,
        oferta_id=oferta_db.id,
        grupo=grupo,
        mensagem=mensagem,
        preco=oferta.preco,
        status="sucesso" if sucesso else "falha",
        bot_id=bot_atual().id if bot_atual() else None,
        group_id=current_group_id,
        sub_id=envio_sub_id,
    )

    if sucesso:
        logger.info("Oferta enviada com sucesso.")
        return "enviou"
    # Produção (6d07915): falha de envio não conta como envio — o ciclo tenta a próxima.
    logger.error("Falha ao enviar oferta para o WhatsApp.")
    runtime = bot_atual()
    current_group_id = grupo_db_id()
    _telemetria_best_effort(
        telemetry.registrar_evento,
        "send_failed",
        "Falha ao enviar oferta para o WhatsApp",
        bot_id=runtime.id if runtime else None,
        entity_type="group",
        entity_id=str(current_group_id) if current_group_id else grupo,
    )
    return "falhou"


def _processar_oferta(session, oferta: OfertaCapturada, filtros: dict) -> str:
    """Compatibilidade para o fluxo de um grupo; retorna o resultado do envio."""
    passou, motivo = passa_nos_filtros(oferta, filtros)
    if not passou:
        logger.debug(f"Descartada '{oferta.nome[:60]}': {motivo}")
        return "pulou"

    oferta_db = _salvar_oferta(session, oferta)
    grupo = grupo_whatsapp()
    pode_enviar, motivo_dedup = dedup.deve_enviar(
        session,
        oferta_db.id,
        oferta.preco,
        settings.reenvio_queda_minima,
        nome=oferta.nome,
        sku=oferta.sku,
        loja=oferta.loja,
        grupo=grupo,
        categoria=oferta.categoria,
        tenant_id=_tenant_id_atual(),
    )
    if not pode_enviar:
        if "duplicata" in motivo_dedup or "igual/parecida" in motivo_dedup:
            if not repositories.ja_conhecida(
                session, oferta_db.id, grupo=grupo, tenant_id=_tenant_id_atual()
            ):
                repositories.registrar_visto(
                    session, oferta_db.id, oferta.preco, grupo=grupo, bot_id=bot_atual().id
                )
        logger.debug(f"Pulando '{oferta.nome[:60]}': {motivo_dedup}")
        return "pulou"

    motivo_publico = _motivo_publico(oferta, filtros)
    runtime = bot_atual()
    if motivo_publico and repositories.rejeitada_pelo_publico(
        session,
        oferta_db.id,
        grupo,
        motivo_publico,
        runtime.id if runtime else None,
        tenant_id=_tenant_id_atual(),
    ):
        return "pulou"
    publico_ok, probabilidade = _avaliar_publico(session, oferta_db, oferta, filtros, (grupo,))
    if not publico_ok:
        return "pulou"

    ok_ritmo, motivo_freio = _freio_anti_ban(session, filtros, grupo, oferta)
    if not ok_ritmo:
        logger.warning(f"[{nome_canal()}] {motivo_freio}")
        return "freio"

    publico_log = (
        f" (p={probabilidade:.2f} {filtros.get('classificador_publico', 'jev')})"
        if probabilidade is not None
        else ""
    )
    logger.info(f"[{nome_canal()}] Oferta NOVA{publico_log}: {oferta.nome}")
    logger.info(f"Motivo: {motivo_dedup}")
    return _enviar_oferta_no_grupo(session, oferta, oferta_db)


_SLUG_POR_LOJA = {
    "Shopee": "shopee",
    "Mercado Livre": "mercadolivre",
    "Magalu": "magalu",
    "Amazon": "amazon",
}
_ORDEM_UMA_LOJA = ("Shopee", "Mercado Livre", "Magalu", "Amazon")


def _loja_unica_do_ciclo(n: int, plataformas: set[str]) -> str | None:
    """Revezamento fixo só entre as lojas que o bot consegue publicar."""
    disponiveis = [
        loja for loja in _ORDEM_UMA_LOJA if _SLUG_POR_LOJA.get(loja) in plataformas
    ]
    if not disponiveis:
        return None
    return disponiveis[(n - 1) % len(disponiveis)]
_MOTIVO_AFILIADO = "afiliado"
_avisos_sem_conta: dict[str, frozenset[str]] = {}


def _marcar_falha_afiliado(
    session: Session,
    oferta_db: Oferta,
    oferta: OfertaCapturada,
    grupos: tuple[str, ...],
) -> None:
    """Grava visto por grupo para não retentar createLink na mesma oferta."""
    runtime = bot_atual()
    for grupo in grupos:
        with _contexto_do_grupo(runtime, grupo):
            if repositories.rejeitada_pelo_publico(
                session,
                oferta_db.id,
                grupo,
                _MOTIVO_AFILIADO,
                runtime.id if runtime else None,
                tenant_id=_tenant_id_atual(),
            ):
                continue
            repositories.registrar_visto(
                session,
                oferta_db.id,
                oferta.preco,
                grupo=grupo,
                bot_id=runtime.id if runtime else None,
                group_id=grupo_db_id(),
                motivo=_MOTIVO_AFILIADO,
            )


def _sem_afiliado_previo(
    session: Session, oferta_db: Oferta, grupos: tuple[str, ...]
) -> tuple[str, ...]:
    """Remove grupos que já falharam afiliado nesta oferta/bot."""
    runtime = bot_atual()
    return tuple(
        grupo
        for grupo in grupos
        if not repositories.rejeitada_pelo_publico(
            session,
            oferta_db.id,
            grupo,
            _MOTIVO_AFILIADO,
            runtime.id if runtime else None,
            tenant_id=_tenant_id_atual(),
        )
    )


def _plataformas_do_bot(runtime: Any) -> set[str]:
    """Plataformas com conta utilizável; avisa só quando o conjunto muda."""
    if runtime is None:
        return set()
    try:
        plataformas = platforms_with_usable_credentials(runtime.account_ids)
    except Exception as exc:
        logger.error(f"[{nome_canal()}] falha ao ler contas do bot: {exc}")
        return set()
    faltando = frozenset(set(_SLUG_POR_LOJA.values()) - plataformas)
    if _avisos_sem_conta.get(str(runtime.id)) != faltando:
        _avisos_sem_conta[str(runtime.id)] = faltando
        if faltando:
            nomes = ", ".join(
                sorted(loja for loja, slug in _SLUG_POR_LOJA.items() if slug in faltando)
            )
            logger.warning(
                f"[{nome_canal()}] sem conta com credencial válida vinculada para: {nomes}. "
                "Ofertas dessas plataformas ficam de fora (dashboard → Contas / Bots)."
            )
    return plataformas


def _grupos_candidatos(
    session, oferta_db, oferta: OfertaCapturada, grupos: tuple[str, ...]
) -> tuple[str, ...]:
    """Avalia deduplicacao por grupo e conserva o visto de cada um."""
    candidatos: list[str] = []
    for grupo in grupos:
        pode_enviar, motivo = dedup.deve_enviar(
            session,
            oferta_db.id,
            oferta.preco,
            settings.reenvio_queda_minima,
            nome=oferta.nome,
            sku=oferta.sku,
            loja=oferta.loja,
            grupo=grupo,
            categoria=oferta.categoria,
            tenant_id=_tenant_id_atual(),
        )
        if pode_enviar:
            candidatos.append(grupo)
            continue
        if "duplicata" in motivo or "igual/parecida" in motivo:
            if not repositories.ja_conhecida(
                session, oferta_db.id, grupo=grupo, tenant_id=_tenant_id_atual()
            ):
                repositories.registrar_visto(
                    session, oferta_db.id, oferta.preco, grupo=grupo, bot_id=bot_atual().id
                )
        logger.debug(f"[{nome_canal()}] Pulando '{oferta.nome[:60]}' em {grupo}: {motivo}")
    return tuple(candidatos)


def _contexto_do_grupo(runtime: Any, grupo: str):
    if runtime is None:
        return nullcontext()
    return usar_canal(f"db:{runtime.id}:{grupo}")


def _executar_ciclo() -> tuple[int, int, bool]:
    canal = canal_atual()
    runtime = bot_atual()
    feitos = (
        telemetry.quantidade_baselines(runtime.id)
        if runtime is not None
        else _baseline_ciclos_feitos.get(canal, 0)
    )
    n = _ciclo_n.get(canal, 0)

    logger.info(f"[{nome_canal()}] Buscando novas ofertas...")
    affiliate.reset_aviso_ciclo()
    filtros = load_filtros()
    baseline_alvo = int(filtros.get("baseline_ciclos") or 0)
    max_por_ciclo = int(filtros.get("max_ofertas_por_ciclo") or 1)
    grupos = runtime.group_ids if runtime is not None else (grupo_whatsapp(),)

    plataformas = _plataformas_do_bot(runtime)
    todas_ofertas: list[OfertaCapturada] = []
    for fonte in FONTES:
        slug = _SLUG_POR_LOJA.get(fonte.nome_fonte)
        if slug is not None and slug not in plataformas:
            continue
        todas_ofertas.extend(fonte.executar())
    todas_ofertas = [
        oferta for oferta in todas_ofertas if _SLUG_POR_LOJA.get(oferta.loja) in plataformas
    ]

    n += 1
    _ciclo_n[canal] = n
    prioridade, empilhar = _prioridade_do_ciclo(filtros, n)
    if filtros.get("uma_loja_por_ciclo") and len(plataformas) > 1:
        loja_do_ciclo = _loja_unica_do_ciclo(n, plataformas)
        if loja_do_ciclo is not None:
            todas_ofertas = [oferta for oferta in todas_ofertas if oferta.loja == loja_do_ciclo]
            prioridade = loja_do_ciclo
            empilhar = False
            logger.info(f"[{nome_canal()}] Uma loja por ciclo: {loja_do_ciclo}.")
    elif empilhar:
        logger.info(f"[{nome_canal()}] Prioridade da loja: {prioridade}.")
    origem_produtos = filtros.get("origem_produtos", "novidades")
    if origem_produtos != "novidades":
        for loja in sorted({o.loja for o in todas_ofertas}):
            candidatos = [o for o in todas_ofertas if o.loja == loja and o.origem_mais_vendidos]
            melhores = sorted(candidatos, key=pontuar, reverse=True)[:3]
            resumo = "; ".join(f"{o.nome[:40]} ({pontuar(o):.3f})" for o in melhores)
            logger.info(
                f"[{nome_canal()}] Mais vendidos {loja}: "
                f"{len(candidatos)} candidatos; top 3: {resumo}"
            )
    # Cupom e produto são trilhas separadas: ambos podem sair no mesmo ciclo.
    cupons_capturados = [o for o in todas_ofertas if (o.categoria or "").lower() == "cupom"]
    produtos_capturados = [o for o in todas_ofertas if (o.categoria or "").lower() != "cupom"]
    intervalo = intervalo_cupom_minutos(filtros)
    if cupons_capturados:
        logger.info(
            f"[{nome_canal()}] [Cupons] {len(cupons_capturados)} capturados "
            f"(trilha própria, cadência {intervalo} min; não compete com produto)."
        )
    cupons_fila = _ordenar_envio(
        cupons_capturados, n, prioridade, origem_produtos, empilhar, cupom_indireta=True
    )
    produtos_fila = _ordenar_envio(
        produtos_capturados, n, prioridade, origem_produtos, empilhar, cupom_indireta=False
    )
    todas_ofertas = [*cupons_fila, *produtos_fila]

    logger.info(
        f"[{nome_canal()}] {len(todas_ofertas)} ofertas na varredura "
        f"({len(cupons_fila)} cupom, {len(produtos_fila)} produto)."
    )

    enviadas_ciclo = 0
    ofertas_enviadas = 0
    with db.get_session() as session:
        # Restart no Railway zera a memória; se o grupo já blipou, não marca o catálogo de novo.
        if (
            not (runtime and runtime.is_test)
            and feitos < baseline_alvo
            and all(
                repositories.grupo_ja_enviou(session, grupo, tenant_id=_tenant_id_atual())
                for grupo in grupos
            )
        ):
            feitos = baseline_alvo
            if runtime is None:
                _baseline_ciclos_feitos[canal] = feitos
            logger.info(
                f"[{nome_canal()}] Baseline pulada (banco já tem envios). Seguindo com ofertas novas."
            )
        # Depois do ajuste acima: senão a telemetria marcaria como baseline um ciclo que envia.
        em_baseline = feitos < baseline_alvo

        if feitos < baseline_alvo:
            feitos += 1
            if runtime is None:
                _baseline_ciclos_feitos[canal] = feitos
            logger.info(
                f"[{nome_canal()}] Baseline {feitos}/{baseline_alvo}: "
                "marcando estoque atual (sem enviar)."
            )
            novas_marcadas = 0
            for oferta in todas_ofertas:
                for grupo in grupos:
                    try:
                        with _contexto_do_grupo(runtime, grupo):
                            if _baseline_oferta(session, oferta, filtros):
                                novas_marcadas += 1
                    except Exception as e:
                        logger.error(f"Erro no baseline para {grupo}: {e}")
            logger.info(
                f"[{nome_canal()}] Baseline: +{novas_marcadas} ofertas marcadas neste ciclo."
            )
            if feitos >= baseline_alvo:
                logger.info(
                    f"[{nome_canal()}] Baseline concluída. Próximas novidades serão blipadas "
                    "com freio anti-ban."
                )
        else:
            puladas = 0
            falhas = 0
            sem_afiliado = 0
            # Com empilhar: uma falha de afiliado na preferida libera a reserva no mesmo ciclo.
            lojas_sem_afiliado: set[str] = set()
            cupom_enviado = False
            produtos_enviados = 0

            def _processar(oferta: OfertaCapturada, *, trilha_cupom: bool) -> str:
                """Tenta um item. Retorna enviou|pulou|freio|afiliado|erro."""
                nonlocal puladas, falhas, sem_afiliado, enviadas_ciclo
                slug = _SLUG_POR_LOJA.get(oferta.loja)
                if slug and affiliate.plataforma_bloqueada_no_ciclo(slug):
                    puladas += 1
                    return "pulou"
                if empilhar and oferta.loja in lojas_sem_afiliado:
                    puladas += 1
                    return "pulou"
                try:
                    passou, motivo = passa_nos_filtros(oferta, filtros)
                    if not passou:
                        logger.debug(f"Descartada '{oferta.nome[:60]}': {motivo}")
                        puladas += 1
                        return "pulou"
                    oferta_db = _salvar_oferta(session, oferta)
                    grupos_ordenados = repositories.ordenar_grupos_por_ultimo_envio(
                        session, grupos, tenant_id=_tenant_id_atual()
                    )
                    candidatos = _grupos_candidatos(session, oferta_db, oferta, grupos_ordenados)
                except Exception as e:
                    logger.error(f"Erro ao processar oferta '{oferta.nome[:60]}': {e}")
                    falhas += 1
                    return "erro"
                if not candidatos:
                    puladas += 1
                    return "pulou"
                candidatos = _sem_afiliado_previo(session, oferta_db, candidatos)
                if not candidatos:
                    puladas += 1
                    return "pulou"
                motivo_publico = _motivo_publico(oferta, filtros)
                if motivo_publico:
                    candidatos = tuple(
                        grupo
                        for grupo in candidatos
                        if not repositories.rejeitada_pelo_publico(
                            session,
                            oferta_db.id,
                            grupo,
                            motivo_publico,
                            runtime.id if runtime else None,
                            tenant_id=_tenant_id_atual(),
                        )
                    )
                if not candidatos:
                    puladas += 1
                    return "pulou"
                publico_ok, probabilidade = _avaliar_publico(
                    session, oferta_db, oferta, filtros, candidatos
                )
                if not publico_ok:
                    puladas += 1
                    return "pulou"
                ok_ritmo, motivo_freio = _freio_anti_ban(session, filtros, candidatos[0], oferta)
                if not ok_ritmo:
                    if trilha_cupom or "próximo cupom" in motivo_freio:
                        puladas += 1
                        logger.debug(f"[{nome_canal()}] {motivo_freio}")
                        return "pulou"
                    logger.warning(f"[{nome_canal()}] {motivo_freio}")
                    return "freio"
                publico_log = (
                    f" (p={probabilidade:.2f} {filtros.get('classificador_publico', 'jev')})"
                    if probabilidade is not None
                    else ""
                )
                tipo = "Cupom" if trilha_cupom else "Oferta"
                logger.info(f"[{nome_canal()}] {tipo} NOVA{publico_log}: {oferta.nome}")
                mensagens_enviadas = 0
                falhou_afiliado = False
                for indice, grupo in enumerate(candidatos):
                    if indice:
                        time.sleep(8)
                    try:
                        with _contexto_do_grupo(runtime, grupo):
                            resultado = _enviar_oferta_no_grupo(
                                session, copy.copy(oferta), oferta_db
                            )
                    except Exception as e:
                        logger.error(f"Erro ao enviar oferta para {grupo}: {e}")
                        falhas += 1
                        continue
                    if resultado == "enviou":
                        mensagens_enviadas += 1
                    elif resultado == "sem_foto":
                        break
                    elif resultado == "afiliado":
                        falhou_afiliado = True
                        sem_afiliado += 1
                        break
                    else:
                        falhas += 1
                if falhou_afiliado:
                    _marcar_falha_afiliado(session, oferta_db, oferta, candidatos)
                    if empilhar and oferta.loja == prioridade:
                        lojas_sem_afiliado.add(oferta.loja)
                        logger.info(
                            f"[{nome_canal()}] Sem afiliado em {oferta.loja}; "
                            "seguindo com a reserva neste ciclo."
                        )
                    if slug and affiliate.plataforma_bloqueada_no_ciclo(slug):
                        lojas_sem_afiliado.add(oferta.loja)
                    return "afiliado"
                enviadas_ciclo += mensagens_enviadas
                return "enviou" if mensagens_enviadas else "pulou"

            for oferta in cupons_fila:
                resultado = _processar(oferta, trilha_cupom=True)
                if resultado == "enviou":
                    cupom_enviado = True
                    ofertas_enviadas += 1
                    break

            for oferta in produtos_fila:
                resultado = _processar(oferta, trilha_cupom=False)
                if resultado == "freio":
                    break
                if resultado == "enviou":
                    produtos_enviados += 1
                    ofertas_enviadas += 1
                if produtos_enviados >= max_por_ciclo:
                    logger.info(
                        f"[{nome_canal()}] Freio anti-ban: já enviou {produtos_enviados} "
                        f"produto(s) neste ciclo (máx {max_por_ciclo})"
                        + ("; cupom também saiu" if cupom_enviado else "")
                        + "."
                    )
                    break
            if enviadas_ciclo == 0:
                logger.warning(
                    f"[{nome_canal()}] Ciclo sem blip: {len(todas_ofertas)} capturadas, "
                    f"{puladas} filtro/dedup, {sem_afiliado} sem afiliado, {falhas} falhas de envio."
                )

    logger.info(f"[{nome_canal()}] Próxima verificação em {settings.check_interval}s.")
    return len(todas_ofertas), 0 if em_baseline else enviadas_ciclo, em_baseline


def ciclo() -> None:
    """Executa o pipeline legado envolvido apenas por operacao best-effort."""
    from core.discovery import scraper_discovery_enabled

    if not scraper_discovery_enabled():
        # ADR-037: produto só espelha WhatsApp; scraper/API ficam off.
        return
    commands.drenar_comandos()
    runtime = bot_atual()
    if runtime is not None and not commands.bot_esta_ativo(runtime.id):
        logger.info(f"[{nome_canal()}] Bot pausado; ciclo ignorado.")
        return
    filtros = load_filtros()
    quiet_hours = filtros.get("quiet_hours")
    canal = str(runtime.id) if runtime is not None else canal_atual()
    if relogio.em_silencio(quiet_hours):
        if canal not in _silencio_avisado:
            _silencio_avisado.add(canal)
            start = (quiet_hours or {}).get("start", "00:00")
            end = (quiet_hours or {}).get("end", "08:00")
            fim = relogio.fim_do_silencio(quiet_hours)
            logger.info(
                f"[{nome_canal()}] Fora do horário de envio ({start}–{end}, Brasília). "
                f"Sem envio até {fim.strftime('%H:%M')}."
            )
        return
    _silencio_avisado.discard(canal)
    inicio = _telemetria_best_effort(
        telemetry.iniciar_ciclo,
        runtime.id if runtime else None,
        None,
        default=(None, 0.0),
    )
    # Telemetria nunca derruba o ciclo: retorno fora do formato vira "sem run".
    run_id, started = inicio if isinstance(inicio, tuple) and len(inicio) == 2 else (None, 0.0)
    try:
        found, sent, baseline = _executar_ciclo()
    except Exception as exc:
        _telemetria_best_effort(
            telemetry.finalizar_ciclo,
            run_id,
            started,
            status="failed",
            offers_found=0,
            offers_sent=0,
            error=str(exc)[:1000],
        )
        _telemetria_best_effort(
            telemetry.registrar_evento,
            "platform_error",
            "Ciclo do worker falhou",
            bot_id=runtime.id if runtime else None,
            detail={"error": str(exc)[:1000]},
        )
        raise
    _telemetria_best_effort(
        telemetry.finalizar_ciclo,
        run_id,
        started,
        status="success",
        offers_found=found,
        offers_sent=sent,
        baseline=baseline,
    )
