"""
Gerador de Datasets e Modelagem de Simulação Econômico-Agronômica
Baseado nos dados técnicos da Embrapa Semiárido e histórico do Vale do São Francisco.
"""

import random
from typing import List, Tuple, Dict, Any
from app.data.embrapa_semiarido import CULTURAS_INFO


def encode_cultura(cultura: str) -> float:
    mapping = {"manga": 1.0, "uva": 2.0, "melao": 3.0, "tomate": 4.0, "manga_uva": 5.0, "manga_melao": 6.0}
    return mapping.get(cultura.lower(), 1.0)


def simular_cenario(
    area_total: float,
    investimento_inicial: float,
    culturas: List[str],
    risco_climatico: float = 0.20
) -> Dict[str, Any]:
    """
    Simula realisticamente os fluxos de caixa da propriedade ano a ano (Curva J)
    para fornecer os targets de treino da Camada 1 e Camada 2.
    """
    # Mapear culturas principais
    has_manga = any("manga" in c.lower() for c in culturas)
    has_uva = any("uva" in c.lower() for c in culturas)
    has_melao = any("melao" in c.lower() or "melão" in c.lower() for c in culturas)
    has_tomate = any("tomate" in c.lower() for c in culturas)

    # Distribuição de área
    if has_manga and has_uva:
        # Reserva parte para giro rápido se área permitir
        if area_total >= 10:
            area_manga = round(area_total * 0.53, 1)  # ~8 ha em 15
            area_uva = round(area_total * 0.27, 1)    # ~4 ha em 15
            area_giro = max(0.0, round(area_total - area_manga - area_uva, 1)) # ~3 ha
        else:
            area_manga = round(area_total * 0.6, 1)
            area_uva = round(area_total * 0.4, 1)
            area_giro = 0.0
    elif has_manga:
        area_manga = round(area_total * 0.75, 1)
        area_uva = 0.0
        area_giro = round(area_total * 0.25, 1)
    elif has_uva:
        area_manga = 0.0
        area_uva = round(area_total * 0.75, 1)
        area_giro = round(area_total * 0.25, 1)
    else:
        area_manga = 0.0
        area_uva = 0.0
        area_giro = area_total

    # Custos médios ponderados de implantação
    custo_manga_ha = CULTURAS_INFO["manga"]["custo_implantacao_ha"]
    custo_uva_ha = CULTURAS_INFO["uva"]["custo_implantacao_ha"]
    custo_melao_ha = CULTURAS_INFO["melao"]["custo_implantacao_ha"]

    custo_implantacao_total = (
        area_manga * custo_manga_ha +
        area_uva * custo_uva_ha +
        area_giro * custo_melao_ha
    )
    custo_implantacao_ha = custo_implantacao_total / area_total if area_total > 0 else 0

    # Simulação da Curva J (Anos 0 a 5)
    fluxo_anos = []
    saldo_acumulado = -investimento_inicial

    # Faturamento e custo de manutenção anual
    manut_manga_ha = CULTURAS_INFO["manga"]["custo_manutencao_anual_ha"]
    manut_uva_ha = CULTURAS_INFO["uva"]["custo_manutencao_anual_ha"]
    manut_melao_ha = CULTURAS_INFO["melao"]["custo_manutencao_anual_ha"]

    # Produtividades e preços
    prod_manga = CULTURAS_INFO["manga"]["produtividade_ton_ha_ano"] * (1.0 - risco_climatico * 0.5)
    preco_manga = CULTURAS_INFO["manga"]["preco_medio_kg"] * 1000  # R$/ton

    prod_uva = CULTURAS_INFO["uva"]["produtividade_ton_ha_ano"] * (1.0 - risco_climatico * 0.5)
    preco_uva = CULTURAS_INFO["uva"]["preco_medio_kg"] * 1000

    prod_melao = CULTURAS_INFO["melao"]["produtividade_ton_ha_ano"] * 2.0  # 2 safras/ano
    preco_melao = CULTURAS_INFO["melao"]["preco_medio_kg"] * 1000

    payback_anos = 0.0
    payback_encontrado = False
    lucro_ano_pleno = 0.0
    ponto_equilibrio_safra = "A partir do 4º ano"

    for ano in range(1, 6):
        # Ano 1: Manga = 0% prod, Uva = 0% prod, Giro Rápido = 100% prod
        # Ano 2: Manga = 25% prod, Uva = 60% prod, Giro Rápido = 100% prod
        # Ano 3: Manga = 70% prod, Uva = 100% prod (2ª safra comercial), Giro = conforme rotação
        # Ano 4+: Manga = 100% prod, Uva = 100% prod
        fator_manga = 0.0 if ano == 1 else (0.25 if ano == 2 else (0.75 if ano == 3 else 1.0))
        fator_uva = 0.0 if ano == 1 else (0.60 if ano == 2 else 1.0)
        fator_giro = 1.0 if ano <= 2 else 0.5

        receita_ano = (
            area_manga * prod_manga * fator_manga * preco_manga +
            area_uva * prod_uva * fator_uva * preco_uva +
            area_giro * prod_melao * fator_giro * preco_melao
        )

        custo_op_ano = (
            area_manga * manut_manga_ha +
            area_uva * manut_uva_ha +
            area_giro * (manut_melao_ha * 2)
        )

        lucro_liquido_ano = receita_ano - custo_op_ano
        saldo_anterior = saldo_acumulado
        saldo_acumulado += lucro_liquido_ano

        if ano == 3:
            lucro_ano_pleno = lucro_liquido_ano

        if not payback_encontrado and saldo_acumulado >= 0:
            # Interpolação linear de meses
            fracao_ano = abs(saldo_anterior) / (lucro_liquido_ano + 1e-5)
            fracao_ano = min(0.95, max(0.05, fracao_ano))
            payback_anos = (ano - 1) + fracao_ano
            payback_encontrado = True
            ponto_equilibrio_safra = f"A partir da 2ª safra comercial (ano {ano})"

        fluxo_anos.append({
            "ano": ano,
            "receita": round(receita_ano, 2),
            "custo": round(custo_op_ano, 2),
            "lucro_liquido": round(lucro_liquido_ano, 2),
            "saldo_acumulado": round(saldo_acumulado, 2)
        })

    if not payback_encontrado:
        payback_anos = 4.5 + max(0.0, (custo_implantacao_total - investimento_inicial) / 50000.0)
        ponto_equilibrio_safra = "A partir da 3ª safra comercial (ano 4 ou superior)"

    # Classificação de Viabilidade
    cobertura_investimento = investimento_inicial / (custo_implantacao_total + 1e-5)
    tem_giro_rapido = area_giro > 0

    if cobertura_investimento < 0.35:
        classe_viabilidade = "Alto Risco"
    elif cobertura_investimento < 0.65 and not tem_giro_rapido:
        classe_viabilidade = "Moderado"
    elif cobertura_investimento >= 0.90 or (cobertura_investimento >= 0.55 and tem_giro_rapido and payback_anos <= 2.8):
        classe_viabilidade = "Alta Rentabilidade"
    else:
        classe_viabilidade = "Equilibrado"

    return {
        "payback_anos": round(payback_anos, 2),
        "lucro_anual_projetado": round(max(35000.0, lucro_ano_pleno), 2),
        "ponto_equilibrio_safra": ponto_equilibrio_safra,
        "classe_viabilidade": classe_viabilidade,
        "custo_implantacao_ha": round(custo_implantacao_ha, 2),
        "custo_implantacao_total": round(custo_implantacao_total, 2),
        "fluxo_anos": fluxo_anos,
        "area_manga": area_manga,
        "area_uva": area_uva,
        "area_giro": area_giro
    }


def gerar_dataset_treinamento(n_amostras: int = 300, n_samples: int = None) -> Tuple[List[List[float]], List[float], List[float], List[str]]:
    """
    Gera dataset sintético calibrado para treinar os modelos de ML:
    Features: [area_total, investimento_inicial, custo_implantacao_ha, cod_cultura, historico_preco_mercado, risco_climatico]
    Targets:
      y_payback: float (anos)
      y_lucro: float (R$)
      y_viabilidade: str ("Alto Risco", "Moderado", "Equilibrado", "Alta Rentabilidade")
    """
    if n_samples is not None:
        n_amostras = n_samples
    random.seed(42)
    X = []
    y_payback = []
    y_lucro = []
    y_viabilidade = []

    culturas_lista = [
        (["manga", "uva"], 5.0, 5.85),
        (["manga"], 1.0, 4.20),
        (["uva"], 2.0, 7.50),
        (["manga", "melao"], 6.0, 3.25),
        (["uva", "melao"], 2.5, 4.90),
    ]

    for _ in range(n_amostras):
        area = round(random.uniform(5.0, 50.0), 1)
        cultura_tuple = random.choice(culturas_lista)
        cults, cod_cult, preco_base = cultura_tuple

        # Variação de investimento
        investimento = round(random.uniform(area * 4000.0, area * 18000.0), -3)
        risco_clim = round(random.uniform(0.10, 0.35), 2)
        preco_mercado = round(preco_base * random.uniform(0.85, 1.20), 2)

        sim = simular_cenario(
            area_total=area,
            investimento_inicial=investimento,
            culturas=cults,
            risco_climatico=risco_clim
        )

        feat_vector = [
            area,
            investimento,
            sim["custo_implantacao_ha"],
            cod_cult,
            preco_mercado,
            risco_clim
        ]

        X.append(feat_vector)
        y_payback.append(sim["payback_anos"])
        y_lucro.append(sim["lucro_anual_projetado"])
        y_viabilidade.append(sim["classe_viabilidade"])

    return X, y_payback, y_lucro, y_viabilidade
