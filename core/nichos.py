"""Catálogo de nichos que o bot escolhe na tela (ADR-050).

Palavra com "!" no fim só casa a palavra inteira ("pet!" não pega "peteca").
Sem "!", casa o começo da palavra ("panela" pega "panelas"). A comparação
ignora acento e maiúsculas — ver `worker.filters._contem_alguma`.
"""

from __future__ import annotations

from dataclasses import dataclass

from core.filter_terms import sem_acento


@dataclass(frozen=True)
class Nicho:
    id: str
    nome: str
    palavras: tuple[str, ...]


NICHOS: tuple[Nicho, ...] = (
    Nicho(
        "casa",
        "Casa & Cozinha",
        (
            "airfryer", "air fryer", "fritadeira", "cafeteira", "liquidificador", "batedeira",
            "panela", "frigideira", "assadeira", "micro-ondas", "microondas", "geladeira",
            "refrigerador", "fogão", "cooktop", "forno", "aspirador", "robô aspirador",
            "ventilador", "ar condicionado", "ar-condicionado", "umidificador", "máquina de lavar",
            "lava e seca", "lava-louça", "ferro de passar", "sanduicheira", "mixer", "chaleira",
            "purificador", "faqueiro", "talher", "pote", "garrafa térmica", "xícara", "caneca",
            "jogo de cama", "lençol", "toalha", "travesseiro", "edredom", "colchão", "sofá",
            "poltrona", "cadeira", "mesa!", "tapete", "cortina", "organizador", "cozinha",
        ),
    ),
    Nicho(
        "decoracao",
        "Decoração & Natal",
        (
            "decoração", "luminária", "abajur", "espelho", "quadro", "vaso", "planta", "suculenta",
            "cachepot", "jardim", "almofada", "difusor", "vela aromática", "porta-retrato",
            "árvore de natal", "pinheiro", "pisca-pisca", "pisca pisca", "guirlanda",
            "enfeite de natal", "enfeites de natal", "bola de natal", "bolas de natal", "natalina",
            "natalino", "presépio", "luzes de natal",
        ),
    ),
    Nicho(
        "beleza",
        "Beleza & Cuidados",
        (
            "perfume", "eau de", "colônia", "body splash", "maquiagem", "batom", "gloss", "blush",
            "base líquida", "corretivo", "delineador", "iluminador", "primer", "rímel", "máscara de cílios",
            "cílios", "paleta", "pincel", "skincare", "skin care", "sérum", "hidratante", "creme",
            "protetor solar", "esfoliante", "demaquilante", "shampoo", "condicionador", "secador",
            "chapinha", "prancha", "escova rotativa", "esmalte", "unha", "barbeador", "aparador",
            "desodorante", "sabonete", "boticário", "natura", "loreal", "nivea",
        ),
    ),
    Nicho(
        "moda",
        "Moda & Acessórios",
        (
            "camiseta", "camisa", "blusa", "cropped", "calça", "bermuda", "short", "vestido", "saia",
            "tênis", "sapato", "sandália", "rasteira", "scarpin", "chinelo", "bota!", "bolsa",
            "mochila", "carteira", "relógio", "jaqueta", "moletom", "casaco", "cueca", "calcinha",
            "sutiã", "lingerie", "meia!", "meias!", "pijama", "óculos", "boné!", "brinco", "colar!",
            "pulseira", "anel!", "nike", "adidas", "puma", "olympikus", "havaianas",
        ),
    ),
    Nicho(
        "tech",
        "Tech & Informática",
        (
            "notebook", "pc!", "computador", "monitor", "ssd", "hd!", "placa de vídeo", "placa mãe",
            "processador", "ryzen", "memória ram", "teclado", "mouse", "webcam", "roteador",
            "impressora", "fone", "headset", "earbud", "caixa de som", "soundbar", "tv!", "smart tv",
            "televis", "tablet", "ipad", "kindle", "smartwatch", "smartband", "apple watch",
            "carregador", "power bank", "cabo usb", "filtro de linha", "alexa", "echo dot",
            "projetor", "drone", "pendrive", "cartão de memória", "nobreak", "airpods", "jbl",
        ),
    ),
    Nicho(
        "celulares",
        "Celulares",
        (
            "celular", "smartphone", "iphone", "galaxy", "motorola", "moto g", "xiaomi", "redmi",
            "poco!", "realme", "capinha", "capa para celular", "película",
        ),
    ),
    Nicho(
        "games",
        "Games",
        (
            "game", "playstation", "ps4!", "ps5!", "xbox", "nintendo", "switch!", "console",
            "dualsense", "controle sem fio", "joystick", "jogo!", "jogos!",
        ),
    ),
    Nicho(
        "fitness",
        "Fitness & Suplementos",
        (
            "whey", "creatina", "suplemento", "pré-treino", "pré treino", "bcaa", "colágeno",
            "proteína", "termogênico", "academia", "halter", "anilha", "kettlebell", "yoga",
            "bicicleta", "bike!", "squeeze", "growth", "max titanium", "integralmedica",
        ),
    ),
    Nicho(
        "bebes",
        "Bebês & Crianças",
        (
            "bebê", "fralda", "pampers", "huggies", "infantil", "criança", "carrinho de bebê",
            "mamadeira", "chupeta", "lenço umedecido", "berço", "cadeirinha", "fisher-price",
        ),
    ),
    Nicho(
        "brinquedos",
        "Brinquedos",
        (
            "brinquedo", "lego", "boneca", "boneco", "barbie", "hot wheels", "nerf", "pelúcia",
            "quebra-cabeça", "quebra cabeça", "jogo de tabuleiro", "carrinho de controle",
            "playmobil", "funko", "massinha", "play-doh", "slime", "beyblade", "pokemon",
            "patinete", "velotrol", "triciclo", "hasbro", "mattel", "monopoly", "cubo mágico",
            "action figure", "blocos de montar",
        ),
    ),
    Nicho(
        "pet",
        "Pet",
        (
            "pet!", "pets!", "cachorro", "cão!", "cães!", "gato!", "gatos!", "ração",
            "areia sanitária", "coleira", "peitoral", "petisco", "arranhador", "comedouro",
            "premier pet", "pedigree", "whiskas",
        ),
    ),
    Nicho(
        "mercado",
        "Mercado & Bebidas",
        (
            "biscoito", "bolacha", "café!", "cápsula", "chocolate", "cerveja", "vinho", "vodka",
            "whisky", "gin!", "refrigerante", "leite", "arroz", "feijão", "azeite", "açúcar",
            "sabão", "lava roupas", "detergente", "papel higiênico", "amaciante", "nescau",
            "nescafé", "oreo", "heineken",
        ),
    ),
    Nicho(
        "ferramentas",
        "Ferramentas & Reforma",
        (
            "furadeira", "parafusadeira", "martelete", "serra!", "esmerilhadeira", "ferramenta",
            "jogo de chaves", "lavadora de alta pressão", "wap!", "torneira", "chuveiro",
            "mangueira", "bosch", "makita", "dewalt", "black+decker", "tramontina",
        ),
    ),
    Nicho(
        "auto",
        "Carro & Moto",
        (
            "pneu", "carro", "moto!", "automotivo", "óleo de motor", "capacete", "som automotivo",
            "calibrador", "aspirador automotivo",
        ),
    ),
    Nicho(
        "livros",
        "Livros",
        ("livro", "ebook", "e-book", "box!", "hq!", "mangá!", "coleção"),
    ),
    Nicho(
        "viagem",
        "Viagem",
        (
            "passagem", "passagens", "hotel", "hospedagem", "viagem", "mala de viagem", "voo!",
            "voos!", "milhas",
        ),
    ),
)

NICHOS_POR_ID: dict[str, Nicho] = {nicho.id: nicho for nicho in NICHOS}


def termos_dos_nichos(ids: list[str] | None) -> list[str]:
    """Palavras dos nichos escolhidos, na ordem do catálogo; ids desconhecidos somem."""
    escolhidos = set(ids or [])
    return [palavra for nicho in NICHOS if nicho.id in escolhidos for palavra in nicho.palavras]


def nicho_da_palavra(palavra: str, ids: list[str] | None) -> str | None:
    """Nome do nicho escolhido que contém a palavra (para o log dizer de onde veio)."""
    chave = sem_acento(palavra.rstrip("!"))
    escolhidos = set(ids or [])
    for nicho in NICHOS:
        if nicho.id in escolhidos and any(sem_acento(p.rstrip("!")) == chave for p in nicho.palavras):
            return nicho.nome
    return None
