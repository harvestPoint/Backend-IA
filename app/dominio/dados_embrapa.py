"""Base de conhecimento agronômico do Semiárido brasileiro.

Contém parâmetros técnicos, fenológicos, operacionais, climáticos e
mercadológicos calibrados com dados da Embrapa Semiárido e Valexport
para o Polo Petrolina-PE / Juazeiro-BA (Vale do São Francisco).
"""

from __future__ import annotations

import copy
import unicodedata
from typing import Any

NOMES_MESES: tuple[str, ...] = (
    "Janeiro",
    "Fevereiro",
    "Março",
    "Abril",
    "Maio",
    "Junho",
    "Julho",
    "Agosto",
    "Setembro",
    "Outubro",
    "Novembro",
    "Dezembro",
)

CULTURAS_EMBRAPA: dict[str, dict[str, Any]] = {
    "manga": {
        "nome_exibicao": "Manga Palmer",
        "tipo": "perene",
        "categoria": "ciclo_longo",
        "espacamento_recomendado": "6m x 4m (416 plantas/ha)",
        "sistema_conducao": "Pomar irrigado com podas de formação e produção",
        "irrigacao_padrao": "Gotejamento ou microaspersão",
        "consumo_hidrico_mm_dia": 5.5,
        "meses_primeira_safra": 24.0,
        "anos_maturidade": 3.5,
        "custo_implantacao_ha": 28000.0,
        "custo_manutencao_anual_ha": 14000.0,
        "produtividade_ton_ha_ano": 25.0,
        "preco_medio_kg": 4.20,
        "calendario_poda": (
            "Poda de produção em Julho/Agosto para colheita em Outubro a Dezembro "
            "(janela de exportação premium)"
        ),
        "risco_climatico_base": 0.20,
        "sensores_iot_por_ha": 0.5,
        "dias_ciclo_poda_colheita": 115,
        "meses_ciclo_poda_colheita": 4,
    },
    "uva": {
        "nome_exibicao": "Uva de Mesa (BRS Vitória / Crimson)",
        "tipo": "perene",
        "categoria": "alta_rentabilidade",
        "espacamento_recomendado": "Sistema Latada com espaçamento 3m x 2m (1.666 plantas/ha)",
        "sistema_conducao": "Pérgula/Latada com arames galvanizados",
        "irrigacao_padrao": "Gotejamento duplo pressurizado",
        "consumo_hidrico_mm_dia": 6.0,
        "meses_primeira_safra": 18.0,
        "anos_maturidade": 2.0,
        "custo_implantacao_ha": 45000.0,
        "custo_manutencao_anual_ha": 22000.0,
        "produtividade_ton_ha_ano": 22.0,
        "preco_medio_kg": 7.50,
        "calendario_poda": (
            "Duas podas anuais: Janeiro/Fevereiro e Julho/Agosto para colheita "
            "em Maio/Junho e Outubro/Novembro"
        ),
        "risco_climatico_base": 0.25,
        "sensores_iot_por_ha": 0.5,
        "dias_ciclo_poda_colheita": 105,
        "meses_ciclo_poda_colheita": 3,
    },
    "melao": {
        "nome_exibicao": "Melão Amarelo / Cantaloupe",
        "tipo": "temporaria",
        "categoria": "ciclo_curto",
        "espacamento_recomendado": "2.0m x 0.3m com mulching plástico",
        "sistema_conducao": "Rasteiro sob mulching",
        "irrigacao_padrao": "Gotejamento sob mulching plástico",
        "consumo_hidrico_mm_dia": 4.2,
        "meses_primeira_safra": 2.5,
        "anos_maturidade": 0.3,
        "custo_implantacao_ha": 11000.0,
        "custo_manutencao_anual_ha": 8000.0,
        "produtividade_ton_ha_ano": 28.0,
        "preco_medio_kg": 2.30,
        "calendario_poda": (
            "Semeadura escalonada. Evitar meses de chuva intensa (janeiro/fevereiro)"
        ),
        "risco_climatico_base": 0.15,
        "sensores_iot_por_ha": 0.33,
        "dias_ciclo_poda_colheita": 75,
        "meses_ciclo_poda_colheita": 2,
    },
    "tomate": {
        "nome_exibicao": "Tomate de Mesa / Rasteiro",
        "tipo": "temporaria",
        "categoria": "ciclo_curto",
        "espacamento_recomendado": "1.2m x 0.4m",
        "sistema_conducao": "Tutorado ou cultivo protegido",
        "irrigacao_padrao": "Gotejamento",
        "consumo_hidrico_mm_dia": 4.8,
        "meses_primeira_safra": 3.0,
        "anos_maturidade": 0.3,
        "custo_implantacao_ha": 13500.0,
        "custo_manutencao_anual_ha": 9500.0,
        "produtividade_ton_ha_ano": 35.0,
        "preco_medio_kg": 2.80,
        "calendario_poda": "Desbrota semanal e condução em haste única ou dupla",
        "risco_climatico_base": 0.30,
        "sensores_iot_por_ha": 0.33,
        "dias_ciclo_poda_colheita": 95,
        "meses_ciclo_poda_colheita": 3,
    },
}

CLIMA_SEMIARIDO: dict[str, Any] = {
    "regiao": "Polo Juazeiro-BA / Petrolina-PE",
    "horas_sol_ano": 3000.0,
    "precipitacao_media_anual_mm": 450.0,
    "temperatura_media_c": 26.5,
    "umidade_relativa_media": 60.0,
    "janela_exportacao_ouro": (
        "Outubro a Dezembro (inverno europeu/norte-americano com preços máximos)"
    ),
}

CATEGORIAS_CULTURA: tuple[str, ...] = ("manga", "uva", "melao", "tomate")
CATEGORIAS_EVENTO: tuple[str, ...] = ("poda_producao", "plantio", "semeadura")
CATEGORIAS_IRRIGACAO: tuple[str, ...] = ("Gotejamento", "Microaspersao")


def _remover_acentos(texto: str) -> str:
    """Remove diacríticos de uma string para comparações normalizadas."""
    normalizado = unicodedata.normalize("NFKD", texto)
    return "".join(ch for ch in normalizado if not unicodedata.combining(ch))


def obter_informacoes_culturas() -> dict[str, dict[str, Any]]:
    """Retorna cópia do dicionário de parâmetros agronômicos das culturas.

    Returns:
        Dicionário indexado por identificador padronizado (`manga`, `uva`, `melao`, `tomate`).
    """
    return copy.deepcopy(CULTURAS_EMBRAPA)


def obter_clima_semiarido() -> dict[str, Any]:
    """Retorna as médias climatológicas típicas do Polo Juazeiro-BA / Petrolina-PE.

    Returns:
        Dicionário com insolação, precipitação, temperatura, umidade e janela de exportação.
    """
    return copy.deepcopy(CLIMA_SEMIARIDO)


def obter_nome_mes(mes_num: int) -> str:
    """Mapeia um inteiro de `1` a `12` para o nome do mês em Português-BR.

    Args:
        mes_num: Número do mês (`1` = Janeiro, ..., `12` = Dezembro).

    Returns:
        Nome do mês por extenso ou `"Desconhecido"` se fora do intervalo `1..12`.
    """
    try:
        idx = int(mes_num)
    except (TypeError, ValueError):
        return "Desconhecido"
    if 1 <= idx <= 12:
        return NOMES_MESES[idx - 1]
    return "Desconhecido"


def normalizar_identificador_cultura(texto_cultura: str | None) -> str:
    """Normaliza variações de grafia da cultura para o identificador padrão.

    Args:
        texto_cultura: Nome da cultura recebido do Rails ou usuário (ex.: `"Manga Palmer"`, `"Uva de Mesa"`).

    Returns:
        Um dos identificadores: `"manga"`, `"uva"`, `"melao"` ou `"tomate"`.
        Caso não reconhecido, utiliza `"manga"` como fallback padrão do Semiárido.
    """
    if not texto_cultura:
        return "manga"
    limpa = _remover_acentos(str(texto_cultura).strip().lower())
    if "manga" in limpa:
        return "manga"
    if "uva" in limpa:
        return "uva"
    if "melao" in limpa:
        return "melao"
    if "tomate" in limpa:
        return "tomate"
    return "manga"


def normalizar_tipo_irrigacao(tipo_irrigacao: str | None) -> str:
    """Padroniza o tipo de irrigação para as categorias suportadas pelo modelo."""
    if not tipo_irrigacao:
        return "Gotejamento"
    limpa = _remover_acentos(str(tipo_irrigacao).strip().lower())
    if "micro" in limpa or "aspers" in limpa:
        return "Microaspersao"
    return "Gotejamento"


def normalizar_tipo_evento(tipo_evento: str | None, cultura_id: str) -> str:
    """Padroniza o tipo de evento inicial conforme a cultura quando omitido."""
    if tipo_evento:
        limpa = _remover_acentos(str(tipo_evento).strip().lower())
        if "poda" in limpa:
            return "poda_producao"
        if "seme" in limpa:
            return "semeadura"
        if "plant" in limpa:
            return "plantio"
    return "poda_producao" if cultura_id in {"manga", "uva"} else "plantio"
