"""Classe base para todas as fontes de ofertas.

Cada scraper concreto só precisa implementar `buscar()`. `executar()` cuida de
timeout, retries e isolamento de erro — uma fonte instável nunca derruba o bot.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import httpx
from loguru import logger

from core.config_provider import registrar_evento_runtime
from core import relogio

@dataclass
class OfertaCapturada:
    nome: str
    preco: float
    loja: str
    url: str
    preco_anterior: Optional[float] = None
    desconto: Optional[float] = None
    categoria: Optional[str] = None
    imagem: Optional[str] = None
    sku: Optional[str] = None
    capturado_em: datetime = field(default_factory=relogio.agora_banco)
    # Proxies de "oferta quente" (quando a fonte informa).
    vendas: Optional[int] = None
    oferta_desde: Optional[datetime] = None
    codigo_cupom: Optional[str] = None
    min_gasto: Optional[float] = None
    url_carrinho: Optional[str] = None
    # Shopee/Gio: "Resgate aqui: https://…" (sem código digitável).
    url_cupom: Optional[str] = None
    beneficio: Optional[str] = None
    validade: Optional[str] = None
    # URL original usada para gerar tracking; `url` continua sendo o offerLink
    # afiliado entregue pela fonte e serve de fallback seguro.
    product_url: Optional[str] = None
    # Mantem a origem separada de `categoria`, usada por cupons e campanhas.
    origem_categoria_meli: bool = False
    origem_mais_vendidos: bool = False
    posicao_ranking: int | None = None
    nota: float | None = None
    comissao_pct: float | None = None
    # Parcelamento lido da origem ("12x de R$ 50"). `preco` continua o valor
    # comparável: o total quando a oferta é só a parcela, ou o à vista quando
    # os dois aparecem.
    parcelas: int | None = None
    valor_parcela: float | None = None
    # True quando a origem não trouxe à vista: `preco` é n × valor da parcela.
    preco_so_parcela: bool = False

    def __post_init__(self):
        if self.desconto is None and self.preco_anterior and self.preco_anterior > 0:
            self.desconto = round((1 - self.preco / self.preco_anterior) * 100, 1)


class Scraper:
    nome_fonte: str = "base"
    timeout: float = 10.0
    tentativas: int = 3

    def buscar(self) -> list[OfertaCapturada]:
        """Deve retornar a lista de ofertas encontradas nesta fonte. Sobrescrever."""
        raise NotImplementedError

    def executar(self) -> list[OfertaCapturada]:
        """Roda `buscar()` com retry e isolamento de exceções."""
        for tentativa in range(1, self.tentativas + 1):
            try:
                return self.buscar()
            except (httpx.TimeoutException, httpx.ConnectError) as e:
                logger.warning(
                    f"[{self.nome_fonte}] falha de conexão (tentativa {tentativa}/{self.tentativas}): {e}"
                )
                registrar_evento_runtime(
                    "platform_error",
                    f"Falha de conexao em {self.nome_fonte}",
                    detail={"source": self.nome_fonte, "attempt": tentativa},
                )
                time.sleep(1.5 * tentativa)
            except Exception as e:
                logger.error(f"[{self.nome_fonte}] erro inesperado: {e}")
                registrar_evento_runtime(
                    "platform_error",
                    f"Falha na plataforma {self.nome_fonte}",
                    detail={"source": self.nome_fonte, "error": str(e)[:1000]},
                )
                break
        logger.error(f"[{self.nome_fonte}] indisponível após {self.tentativas} tentativas. Seguindo sem esta fonte.")
        return []
