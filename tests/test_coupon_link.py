from core.coupon_radar import aplicar_link_do_dono


def test_link_de_outro_afiliado_vira_o_da_loja() -> None:
    mensagem = (
        "🎟️ CUPOM NOVO — Mercado Livre\n"
        "\n"
        "Código: DESCONTO\n"
        "👉 Resgate aqui: https://meli.la/2Eh5duu\n"
        "\n"
        "Via @ninamegaofertas"
    )
    texto = aplicar_link_do_dono(mensagem, "https://meli.la/nina-loja")
    assert "https://meli.la/2Eh5duu" not in texto
    assert "https://meli.la/nina-loja" in texto
    assert "DESCONTO" in texto
    assert "@ninamegaofertas" in texto


def test_sem_link_da_loja_nao_republica_o_do_grupo() -> None:
    texto = aplicar_link_do_dono(
        "Código: DESCONTO\n👉 Resgate aqui: https://meli.la/2Eh5duu\nVia @nina",
        None,
    )
    assert "meli.la" not in texto
    assert "DESCONTO" in texto
    assert "@nina" in texto
