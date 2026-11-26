"""Simulador agronômico e econômico do Semiárido (Curva J e geração de datasets).

Realiza simulações plurianuais de fluxo de caixa e gera conjuntos de dados
calibrados com a fenologia Embrapa Semiárido para treinamento supervisionado dos
modelos Random Forest (colheita mensal, payback e viabilidade).
"""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np
import pandas as pd

from app.dominio.dados_embrapa import (
    _remover_acentos,
    obter_clima_semiarido,
    obter_informacoes_culturas,
)


def codificar_cultura(cultura: str | Sequence[str]) -> float:
    """Converte nome(s) de cultura(s) em código numérico representativo para regressão financeira.

    Args:
        cultura: String ou sequência de strings com o(s) nome(s) da(s) cultura(s).

    Returns:
        Código numérico compatível com o dataset de regressão financeira.
    """
    texto = " ".join(cultura) if not isinstance(cultura, str) else cultura
    limpa = _remover_acentos(texto.lower())

    tem_manga = "manga" in limpa
    tem_uva = "uva" in limpa
    tem_melao = "melao" in limpa
    tem_tomate = "tomate" in limpa

    if tem_manga and tem_uva:
        return 5.0
    if tem_manga and tem_melao:
        return 6.0
    if tem_uva and tem_melao:
        return 2.5
    if tem_manga:
        return 1.0
    if tem_uva:
        return 2.0
    if tem_melao:
        return 3.0
    if tem_tomate:
        return 4.0
    return 1.0


def simular_cenario_economico(
    area_total: float,
    investimento_inicial: float,
    culturas: Sequence[str] | str,
    risco_climatico: float = 0.20,
) -> dict[str, Any]:
    """Simula projeção de 5 anos de receita, custos e Curva J de fluxo de caixa.

    Args:
        area_total: Área total produtiva em hectares.
        investimento_inicial: Capital inicial aportado pelo produtor em R$.
        culturas: Cultura ou lista de culturas desejadas.
        risco_climatico: Índice de risco climático (`0.0` a `1.0`, padrão `0.20`).

    Returns:
        Dicionário com `payback_anos`, `lucro_anual_projetado`, `ponto_equilibrio_safra`,
        `classe_viabilidade`, custos de implantação, fluxo anual e divisão de áreas.
    """
    culturas_info = obter_informacoes_culturas()
    texto_culturas = (
        culturas if isinstance(culturas, str) else " ".join(str(c) for c in culturas)
    )
    limpa = _remover_acentos(texto_culturas.lower())

    tem_manga = "manga" in limpa
    tem_uva = "uva" in limpa
    tem_tomate = "tomate" in limpa

    if tem_manga and tem_uva:
        if area_total >= 10.0:
            area_manga = round(area_total * 0.53, 1)
            area_uva = round(area_total * 0.27, 1)
            area_giro = max(0.0, round(area_total - area_manga - area_uva, 1))
        else:
            area_manga = round(area_total * 0.60, 1)
            area_uva = round(area_total * 0.40, 1)
            area_giro = 0.0
    elif tem_manga:
        area_manga = round(area_total * 0.75, 1)
        area_uva = 0.0
        area_giro = round(area_total - area_manga, 1)
    elif tem_uva:
        area_manga = 0.0
        area_uva = round(area_total * 0.75, 1)
        area_giro = round(area_total - area_uva, 1)
    else:
        area_manga = 0.0
        area_uva = 0.0
        area_giro = float(area_total)

    giro_chave = "tomate" if tem_tomate else "melao"

    custo_implantacao_total = (
        area_manga * culturas_info["manga"]["custo_implantacao_ha"]
        + area_uva * culturas_info["uva"]["custo_implantacao_ha"]
        + area_giro * culturas_info[giro_chave]["custo_implantacao_ha"]
    )
    custo_implantacao_ha = custo_implantacao_total / area_total if area_total > 0 else 0.0

    manut_manga_ha = culturas_info["manga"]["custo_manutencao_anual_ha"]
    manut_uva_ha = culturas_info["uva"]["custo_manutencao_anual_ha"]
    manut_giro_ha = culturas_info[giro_chave]["custo_manutencao_anual_ha"]

    fator_clima = 1.0 - risco_climatico * 0.5
    prod_manga = culturas_info["manga"]["produtividade_ton_ha_ano"] * fator_clima
    preco_manga = culturas_info["manga"]["preco_medio_kg"] * 1000.0

    prod_uva = culturas_info["uva"]["produtividade_ton_ha_ano"] * fator_clima
    preco_uva = culturas_info["uva"]["preco_medio_kg"] * 1000.0

    prod_giro = culturas_info[giro_chave]["produtividade_ton_ha_ano"] * 2.0
    preco_giro = culturas_info[giro_chave]["preco_medio_kg"] * 1000.0

    fluxo_anos: list[dict[str, Any]] = []
    saldo_acumulado = -float(investimento_inicial)
    payback_anos = 0.0
    payback_encontrado = False
    lucro_ano_pleno = 0.0
    ponto_equilibrio_safra = "A partir do 4º ano"

    for ano in range(1, 6):
        fator_manga = 0.0 if ano == 1 else (0.25 if ano == 2 else (0.75 if ano == 3 else 1.0))
        fator_uva = 0.0 if ano == 1 else (0.60 if ano == 2 else 1.0)
        fator_giro = 1.0 if ano <= 2 else 0.5

        receita_ano = (
            area_manga * prod_manga * fator_manga * preco_manga
            + area_uva * prod_uva * fator_uva * preco_uva
            + area_giro * prod_giro * fator_giro * preco_giro
        )
        custo_op_ano = (
            area_manga * manut_manga_ha
            + area_uva * manut_uva_ha
            + area_giro * (manut_giro_ha * 2.0)
        )
        lucro_liquido_ano = receita_ano - custo_op_ano
        saldo_anterior = saldo_acumulado
        saldo_acumulado += lucro_liquido_ano

        if ano == 3:
            lucro_ano_pleno = lucro_liquido_ano

        if not payback_encontrado and saldo_acumulado >= 0:
            fracao_ano = abs(saldo_anterior) / (lucro_liquido_ano + 1e-5)
            fracao_ano = min(0.95, max(0.05, fracao_ano))
            payback_anos = (ano - 1) + fracao_ano
            payback_encontrado = True
            ponto_equilibrio_safra = f"A partir da 2ª safra comercial (ano {ano})"

        fluxo_anos.append(
            {
                "ano": ano,
                "receita": round(receita_ano, 2),
                "custo": round(custo_op_ano, 2),
                "lucro_liquido": round(lucro_liquido_ano, 2),
                "saldo_acumulado": round(saldo_acumulado, 2),
            }
        )

    if not payback_encontrado:
        payback_anos = 4.5 + max(0.0, (custo_implantacao_total - investimento_inicial) / 50000.0)
        ponto_equilibrio_safra = "A partir da 3ª safra comercial (ano 4 ou superior)"

    cobertura = investimento_inicial / (custo_implantacao_total + 1e-5)
    tem_giro_rapido = area_giro > 0

    if cobertura < 0.35:
        classe_viabilidade = "Alto Risco"
    elif cobertura < 0.65 and not tem_giro_rapido:
        classe_viabilidade = "Moderado"
    elif cobertura >= 0.90 or (cobertura >= 0.55 and tem_giro_rapido and payback_anos <= 2.8):
        classe_viabilidade = "Alta Rentabilidade"
    else:
        classe_viabilidade = "Equilibrado"

    return {
        "payback_anos": round(float(payback_anos), 2),
        "lucro_anual_projetado": round(float(max(35000.0, lucro_ano_pleno)), 2),
        "ponto_equilibrio_safra": ponto_equilibrio_safra,
        "classe_viabilidade": classe_viabilidade,
        "custo_implantacao_ha": round(float(custo_implantacao_ha), 2),
        "custo_implantacao_total": round(float(custo_implantacao_total), 2),
        "fluxo_anos": fluxo_anos,
        "area_manga": area_manga,
        "area_uva": area_uva,
        "area_giro": area_giro,
    }


def gerar_dataset_inicial_colheita(n_amostras: int = 600, seed: int = 42) -> pd.DataFrame:
    """Gera dataset sintético agronomicamente calibrado para previsão mensal de colheita.

    Considera fenologia das culturas do Semiárido, calendário de podas/plantio,
    ciclo em dias, área, tipo de irrigação, risco climático, temperatura, umidade
    relativa, precipitação e insolação anual. Garante diversidade nos 12 meses.

    Args:
        n_amostras: Quantidade de exemplos sintéticos (padrão: `600`).
        seed: Semente para reprodutibilidade.

    Returns:
        `DataFrame` pronto para treinamento do `RandomForestClassifier`, com coluna
        alvo inteira `mes_colheita` no intervalo `1..12`.
    """
    rng = np.random.default_rng(seed)
    culturas_info = obter_informacoes_culturas()
    clima = obter_clima_semiarido()

    culturas_possiveis = ["manga", "uva", "melao", "tomate"]
    prob_culturas = [0.35, 0.35, 0.15, 0.15]
    irrigacoes_possiveis = ["Gotejamento", "Microaspersao"]
    prob_irrigacoes = [0.80, 0.20]

    prob_manga_poda = np.array(
        [0.05, 0.05, 0.05, 0.05, 0.05, 0.10, 0.35, 0.25, 0.03, 0.01, 0.01, 0.00]
    )
    prob_manga_poda /= prob_manga_poda.sum()

    prob_uva_poda = np.array(
        [0.20, 0.20, 0.05, 0.02, 0.02, 0.05, 0.25, 0.20, 0.01, 0.00, 0.00, 0.00]
    )
    prob_uva_poda /= prob_uva_poda.sum()

    meses = np.arange(1, 13)
    registros: list[dict[str, Any]] = []

    for _ in range(n_amostras):
        cultura_nome = str(rng.choice(culturas_possiveis, p=prob_culturas))
        info = culturas_info[cultura_nome]

        if cultura_nome in {"manga", "uva"}:
            tipo_evento = str(rng.choice(["poda_producao", "plantio"], p=[0.85, 0.15]))
        else:
            tipo_evento = str(rng.choice(["plantio", "semeadura"], p=[0.50, 0.50]))

        if cultura_nome == "manga" and tipo_evento == "poda_producao":
            mes_inicial = int(rng.choice(meses, p=prob_manga_poda))
        elif cultura_nome == "uva" and tipo_evento == "poda_producao":
            mes_inicial = int(rng.choice(meses, p=prob_uva_poda))
        else:
            mes_inicial = int(rng.integers(1, 13))

        tipo_irrigacao = str(rng.choice(irrigacoes_possiveis, p=prob_irrigacoes))
        area_ha = round(float(rng.uniform(2.0, 60.0)), 1)
        risco_climatico = round(float(rng.uniform(0.10, 0.40)), 2)
        temperatura_media_c = round(float(rng.normal(clima["temperatura_media_c"], 1.5)), 1)
        umidade_relativa = round(
            float(np.clip(rng.normal(clima["umidade_relativa_media"], 8.0), 25.0, 95.0)), 1
        )
        precipitacao_mm = round(float(max(100.0, rng.normal(450.0, 60.0))), 0)
        horas_sol_ano = round(float(max(2000.0, rng.normal(3000.0, 150.0))), 0)

        dias_ciclo_base = float(info["dias_ciclo_poda_colheita"])

        # Ajuste fenológico: maior temperatura acelera levemente; alta umidade ou risco posterga
        ajuste_dias = round(
            (temperatura_media_c - 26.5) * (-2.0)
            + (risco_climatico - 0.20) * 15.0
            + (umidade_relativa - 60.0) * 0.25
        )
        dias_ciclo_real = max(45.0, dias_ciclo_base + ajuste_dias)
        variacao_natural = int(rng.integers(-12, 13))
        dias_ciclo_observado = max(35.0, dias_ciclo_real + variacao_natural)
        meses_transcorridos = max(1, round(dias_ciclo_observado / 30.4))

        mes_colheita_calculado = ((mes_inicial - 1 + meses_transcorridos) % 12) + 1

        registros.append(
            {
                "cultura": cultura_nome,
                "mes_evento_inicial": mes_inicial,
                "tipo_evento": tipo_evento,
                "dias_ciclo_base": dias_ciclo_base,
                "tipo_irrigacao": tipo_irrigacao,
                "area_ha": area_ha,
                "risco_climatico": risco_climatico,
                "temperatura_media_c": temperatura_media_c,
                "umidade_relativa": umidade_relativa,
                "precipitacao_mm": precipitacao_mm,
                "horas_sol_ano": horas_sol_ano,
                "mes_colheita": int(mes_colheita_calculado),
            }
        )

    return pd.DataFrame(registros)


def gerar_dataset_financeiro(n_amostras: int = 350, seed: int = 42) -> pd.DataFrame:
    """Gera dataset calibrado com Curva J para regressão de payback e viabilidade."""
    rng = np.random.default_rng(seed)
    culturas_lista = [
        {"culturas": ["manga", "uva"], "cod": 5.0, "preco_base": 5.85},
        {"culturas": ["manga"], "cod": 1.0, "preco_base": 4.20},
        {"culturas": ["uva"], "cod": 2.0, "preco_base": 7.50},
        {"culturas": ["manga", "melao"], "cod": 6.0, "preco_base": 3.25},
        {"culturas": ["uva", "melao"], "cod": 2.5, "preco_base": 4.90},
    ]

    registros: list[dict[str, Any]] = []
    for _ in range(n_amostras):
        area = round(float(rng.uniform(5.0, 50.0)), 1)
        opcao = culturas_lista[int(rng.integers(0, len(culturas_lista)))]
        investimento = round(float(rng.uniform(area * 4000.0, area * 18000.0)), -3)
        risco_clim = round(float(rng.uniform(0.10, 0.35)), 2)
        preco_mercado = round(float(opcao["preco_base"] * rng.uniform(0.85, 1.20)), 2)

        sim = simular_cenario_economico(
            area_total=area,
            investimento_inicial=investimento,
            culturas=opcao["culturas"],
            risco_climatico=risco_clim,
        )

        registros.append(
            {
                "area_total": area,
                "investimento_inicial": investimento,
                "custo_implantacao_ha": sim["custo_implantacao_ha"],
                "codigo_cultura": opcao["cod"],
                "historico_preco_mercado": preco_mercado,
                "risco_climatico": risco_clim,
                "payback_anos": sim["payback_anos"],
                "lucro_anual_projetado": sim["lucro_anual_projetado"],
                "classe_viabilidade": sim["classe_viabilidade"],
            }
        )

    return pd.DataFrame(registros)
