"""Contrato versionado da configuracao operacional consumida pelo worker."""

from __future__ import annotations

from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.json_schema import SkipJsonSchema

from core.filter_terms import dedupe_termos
from core.safety import validate_safe_pacing

FILTER_KEYS = {
    "preco_minimo",
    "preco_maximo",
    "desconto_minimo",
    "desconto_minimo_aplica_em",
    "espelho_filtra_preco",
    "nota_minima",
    "top_mais_vendidos",
    "lojas",
    "nicho",
    "categorias",
    "categorias_meli",
    "termos_busca",
    "nichos",
    "palavras_chave",
    "produtos_especificos",
    "bloquear_produtos",
    "bloquear_termos",
    "excecoes_bloqueio",
    "max_vendas",
    "origem_produtos",
    "publico_alvo",
    "classificador_publico",
    "relevancia_minima",
    "min_vendas",
    "comissao_minima_reais",
    "prioridade_loja",
    "max_idade_oferta_horas",
    "uma_loja_por_ciclo",
    "ml_ignora_desconto_e_vendas",
    "ml_categoria_dispensa_nicho",
}
PACING_KEYS = {
    "max_ofertas_por_ciclo",
    "intervalo_minutos_entre_ofertas",
    "max_ofertas_por_rajada",
    "janela_rajada_minutos",
    "pausa_entre_rajadas_minutos",
    "max_ofertas_por_hora",
    "max_ofertas_por_dia",
    "max_ofertas_globais_por_hora",
    "max_ofertas_globais_por_dia",
    "dedup_horas_produto",
}
CONTENT_KEYS = {
    "recado_instagram",
    "aceitar_cupons",
    "aceitar_campanhas",
    "cupom_venda_indireta",
    "max_cupons_por_dia",
    "intervalo_cupom_minutos",
    "cupons_meli",
    "produtos_meli",
    "baseline_ciclos",
    "cartao_so_foto",
}
SCHEDULE_KEYS = {"check_interval", "quiet_hours"}
LEGACY_KEYS = FILTER_KEYS | PACING_KEYS | CONTENT_KEYS | SCHEDULE_KEYS | {"mensagem_template"}


class Filters(BaseModel):
    model_config = ConfigDict(extra="allow")

    preco_minimo: float = Field(default=20, ge=0)
    preco_maximo: float = Field(default=5000, ge=0)
    desconto_minimo: float = Field(default=15, ge=0)
    # Desconto mínimo e faixa de preço também no espelho (ADR-051). Desligado
    # por padrão: os valores acima já existiam só para a busca automática.
    espelho_filtra_preco: bool = False
    # Nota de 0 a 100 da oferta espelhada (ADR-052); 0 = não filtra.
    nota_minima: int = Field(default=0, ge=0, le=100)
    lojas: list[str] = Field(default_factory=list)
    categorias_meli: list[str] = Field(default_factory=list)
    termos_busca: list[str] = Field(default_factory=list)
    # Ids de core.nichos.NICHOS. Somam-se às palavras_chave (palavras extras).
    nichos: list[str] = Field(default_factory=list)
    palavras_chave: list[str] = Field(default_factory=list)
    bloquear_produtos: list[str] = Field(default_factory=list)
    bloquear_termos: list[str] = Field(default_factory=list)
    excecoes_bloqueio: list[str] = Field(default_factory=list)
    max_vendas: int = Field(default=20, ge=0)
    origem_produtos: Literal["novidades", "mais_vendidos", "ambos"] = "novidades"
    publico_alvo: str = Field(default="", max_length=500)
    classificador_publico: Literal["jev", "haiku"] = "jev"
    relevancia_minima: float = Field(default=0.6, ge=0, le=1)
    min_vendas: int = Field(default=100, ge=0)
    # 0 desliga. Não corta oferta sem taxa: o Mercado Livre não informa comissão na captura.
    comissao_minima_reais: float = Field(default=0, ge=0)
    # alternar reveza quem começa o ciclo. Uma loja escolhida vai inteira na frente.
    prioridade_loja: Literal["alternar", "mercado_livre", "shopee", "magalu", "amazon"] = (
        "alternar"
    )
    max_idade_oferta_horas: int = Field(default=0, ge=0)
    uma_loja_por_ciclo: bool = False
    ml_ignora_desconto_e_vendas: bool = False
    ml_categoria_dispensa_nicho: bool = False

    @field_validator(
        "palavras_chave",
        "termos_busca",
        "bloquear_produtos",
        "bloquear_termos",
        "excecoes_bloqueio",
        mode="before",
    )
    @classmethod
    def _normaliza_listas_nicho(cls, value: object) -> list[str]:
        if value is None:
            return []
        if not isinstance(value, list):
            raise TypeError("lista de termos esperada")
        return dedupe_termos([str(item) for item in value])

    @field_validator("nichos", mode="before")
    @classmethod
    def _valida_nichos(cls, value: object) -> list[str]:
        from core.nichos import NICHOS_POR_ID

        if value is None:
            return []
        if not isinstance(value, list):
            raise TypeError("lista de nichos esperada")
        desconhecidos = [str(item) for item in value if str(item) not in NICHOS_POR_ID]
        if desconhecidos:
            raise ValueError(f"nicho desconhecido: {', '.join(desconhecidos)}")
        return list(dict.fromkeys(str(item) for item in value))

    @field_validator("lojas", "categorias_meli", mode="before")
    @classmethod
    def _normaliza_listas_livres(cls, value: object) -> list[str]:
        if value is None:
            return []
        if not isinstance(value, list):
            raise TypeError("lista esperada")
        return dedupe_termos([str(item) for item in value], min_len=1)


class Pacing(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_ofertas_por_ciclo: int = Field(default=1, ge=1)
    intervalo_minutos_entre_ofertas: int = Field(default=5, ge=0)
    max_ofertas_por_rajada: int = Field(default=3, ge=1)
    janela_rajada_minutos: int = Field(default=15, ge=1)
    pausa_entre_rajadas_minutos: int = Field(default=35, ge=0)
    max_ofertas_por_hora: int = Field(default=6, ge=1)
    # 0 = sem teto diário (ADR-018); o ritmo por hora e o intervalo continuam obrigatórios.
    max_ofertas_por_dia: int = Field(default=80, ge=0)
    max_ofertas_globais_por_hora: int = Field(default=8, ge=1)
    max_ofertas_globais_por_dia: int = Field(default=90, ge=0)
    # Mesmo produto (MLB / shop.item) não sai de novo dentro desta janela, salvo queda de preço.
    dedup_horas_produto: int = Field(default=24, ge=1, le=168)

    @model_validator(mode="after")
    def safe_limits(self) -> Self:
        validate_safe_pacing(self.model_dump())
        return self


class Content(BaseModel):
    recado_instagram: bool = False
    model_config = ConfigDict(extra="allow")

    aceitar_cupons: bool = True
    aceitar_campanhas: bool = False
    # Legado (sempre ligado quando aceitar_cupons): mantido no schema.
    cupom_venda_indireta: bool = True
    max_cupons_por_dia: int = Field(default=2, ge=0)
    intervalo_cupom_minutos: int = Field(default=90, ge=15)
    cupons_meli: list[dict] = Field(default_factory=list)
    # Fila manual de produtos ML (URL + preço). HTML mais-vendidos está bloqueado.
    produtos_meli: list[dict] = Field(default_factory=list, max_length=50)
    baseline_ciclos: int = Field(default=5, ge=0)
    # Prévia só com a foto (formato Gio). Default off — ligar no bot de teste primeiro.
    cartao_so_foto: bool = False

    @field_validator("produtos_meli")
    @classmethod
    def validar_produtos_meli(cls, value: list[dict]) -> list[dict]:
        import re
        from decimal import Decimal, InvalidOperation

        out: list[dict] = []
        for raw in value or []:
            if not isinstance(raw, dict):
                continue
            url = str(raw.get("url") or "").strip()
            if not url:
                continue
            host_ok = "mercadolivre.com.br" in url.lower()
            mlb = re.search(r"MLB-?(\d+)", url, re.IGNORECASE)
            if not host_ok or mlb is None:
                raise ValueError(
                    "produtos_meli: cada item precisa de URL mercadolivre.com.br com id MLB"
                )
            titulo = str(raw.get("titulo") or "").strip()
            preco_raw = raw.get("preco")
            if preco_raw is None or str(preco_raw).strip() == "":
                raise ValueError("produtos_meli: preco é obrigatório (string decimal)")
            try:
                preco = str(Decimal(str(preco_raw).replace(",", ".")))
            except (InvalidOperation, ValueError) as exc:
                raise ValueError("produtos_meli: preco inválido") from exc
            item: dict[str, Any] = {
                "url": url,
                "titulo": titulo or f"Produto MLB{mlb.group(1)}",
                "preco": preco,
            }
            ant = raw.get("preco_anterior")
            if ant is not None and str(ant).strip() != "":
                try:
                    item["preco_anterior"] = str(Decimal(str(ant).replace(",", ".")))
                except (InvalidOperation, ValueError) as exc:
                    raise ValueError("produtos_meli: preco_anterior inválido") from exc
            imagem = str(raw.get("imagem") or "").strip()
            if imagem:
                item["imagem"] = imagem
            adicionado = str(raw.get("adicionado_em") or "").strip()
            if adicionado:
                item["adicionado_em"] = adicionado
            out.append(item)
        return out


class QuietHours(BaseModel):
    start: str = Field(default="00:00", pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    end: str = Field(default="08:00", pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")


class Schedule(BaseModel):
    model_config = ConfigDict(extra="allow")

    check_interval: int = Field(default=60, ge=1)
    quiet_hours: QuietHours = Field(default_factory=QuietHours)


class Attribution(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ml_tag: str | None = Field(
        default=None,
        description=(
            "Etiqueta de rastreamento do Mercado Livre: 3 a 40 caracteres, "
            "somente letras minúsculas, números, _ e -."
        ),
    )

    @field_validator("ml_tag")
    @classmethod
    def validate_ml_tag(cls, value: str | None) -> str | None:
        import re

        if value is not None and re.fullmatch(r"[a-z0-9_-]{3,40}", value) is None:
            raise ValueError(
                "ml_tag deve ter de 3 a 40 caracteres: apenas letras minúsculas, "
                "números, _ e -"
            )
        return value


class Mirror(BaseModel):
    """Espelho: telefones de escuta capturam; todo bot ativo envia pelo phone dele.

    `enabled` fica sempre True (sem toggle). Campo permanece só por compatibilidade
    com settings antigos — a API/worker tratam bot ativo como inscrito.
    """

    # ignore: settings antigos podiam ter listen_phone_id (por-tenant).
    model_config = ConfigDict(extra="ignore")

    enabled: bool = True
    source_group_names: list[str] = Field(
        default_factory=list,
        max_length=40,
        description=(
            "Grupos de origem que este bot espelha, entre as fontes dos "
            "telefones de escuta. Vazio = todas as fontes da conta."
        ),
    )

    @field_validator("source_group_names")
    @classmethod
    def validate_source_names(cls, value: list[str]) -> list[str]:
        out: list[str] = []
        seen: set[str] = set()
        for raw in value or []:
            name = " ".join(str(raw or "").split()).strip()
            if not name or len(name) > 120:
                continue
            key = name.casefold()
            if key in seen:
                continue
            seen.add(key)
            out.append(name)
        return out[:40]

    nicho_por_fonte: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "Grupo de origem → id do catálogo de nichos. Oferta dessa fonte conta "
            "como do nicho, se ele estiver marcado no bot, mesmo sem palavra no nome."
        ),
    )

    @field_validator("nicho_por_fonte")
    @classmethod
    def validate_nicho_por_fonte(cls, value: dict[str, str]) -> dict[str, str]:
        from core.mirror_match import normalizar_nome_grupo
        from core.nichos import NICHOS_POR_ID

        out: dict[str, str] = {}
        seen: set[str] = set()
        for raw_name, raw_id in (value or {}).items():
            name = " ".join(str(raw_name or "").split()).strip()
            nicho = str(raw_id or "").strip()
            if not name or not nicho:
                continue
            if len(name) > 120:
                raise ValueError("nome de grupo de origem com mais de 120 caracteres")
            if nicho not in NICHOS_POR_ID:
                raise ValueError(f"nicho desconhecido: {nicho}")
            key = normalizar_nome_grupo(name)
            if not key or key in seen:
                continue
            seen.add(key)
            out[name] = nicho
        if len(out) > 40:
            raise ValueError("no máximo 40 grupos de origem com nicho")
        return out


class BotSettings(BaseModel):
    """Formato novo aninhado, com leitura e escrita lossless do config legado.

    `_legacy_input` e interno e excluido do schema. Ele permite que os JSONs que
    hoje alimentam o worker facam round-trip byte-a-byte no nivel de chaves,
    enquanto configuracoes novas sao persistidas no contrato aninhado.
    """

    model_config = ConfigDict(extra="allow")

    schema_version: Literal[1] = 1
    filters: Filters = Field(default_factory=Filters)
    pacing: Pacing = Field(default_factory=Pacing)
    content: Content = Field(default_factory=Content)
    schedule: Schedule = Field(default_factory=Schedule)
    attribution: Attribution = Field(default_factory=Attribution)
    mirror: Mirror = Field(default_factory=Mirror)
    # Internos do round-trip do config.json legado: fora da saída (exclude) e
    # fora do schema publicado (SkipJsonSchema), senão o contrato os exporia
    # como campos que o cliente precisa enviar.
    legacy_input: SkipJsonSchema[bool] = Field(default=False, exclude=True, alias="_legacy_input")
    legacy_keys: SkipJsonSchema[list[str]] = Field(
        default_factory=list, exclude=True, alias="_legacy_keys"
    )

    @model_validator(mode="before")
    @classmethod
    def accept_legacy_config(cls, value: Any) -> Any:
        # A 0007 adiciona apenas content.recado_instagram aos settings antigos.
        # Esse campo não pode transformar uma configuração plana em uma
        # configuração estruturada e introduzir defaults no runtime existente.
        if (
            isinstance(value, dict)
            and isinstance(value.get("content"), dict)
            and set(value["content"]) <= {"recado_instagram"}
            and not any(
                key in value for key in ("filters", "pacing", "schedule", "attribution", "mirror")
            )
            and set(value) & LEGACY_KEYS
        ):
            value = {**{key: item for key, item in value.items() if key != "content"}, **value["content"]}
        if not isinstance(value, dict) or any(
            key in value
            for key in ("filters", "pacing", "content", "schedule", "attribution", "mirror")
        ):
            return value
        if not (set(value) & LEGACY_KEYS):
            return value
        source = dict(value)
        nested: dict[str, Any] = {
            "schema_version": 1,
            "filters": {key: source[key] for key in FILTER_KEYS if key in source},
            "pacing": {key: source[key] for key in PACING_KEYS if key in source},
            "content": {key: source[key] for key in CONTENT_KEYS if key in source},
            "schedule": {key: source[key] for key in SCHEDULE_KEYS if key in source},
            "_legacy_input": True,
            "_legacy_keys": list(source),
        }
        known = FILTER_KEYS | PACING_KEYS | CONTENT_KEYS | SCHEDULE_KEYS
        nested.update({key: item for key, item in source.items() if key not in known})
        return nested

    def model_dump(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        dumped = super().model_dump(*args, **kwargs)
        if not self.legacy_input:
            return dumped
        legacy: dict[str, Any] = {}
        for section in ("filters", "pacing", "content", "schedule"):
            legacy.update(dumped.pop(section, {}))
        dumped.pop("schema_version", None)
        legacy.update(dumped)
        return {key: legacy[key] for key in self.legacy_keys}
