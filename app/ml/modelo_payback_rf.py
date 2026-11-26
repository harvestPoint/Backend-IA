"""Modelos Random Forest de regressão financeira (Payback e Lucro Anual Pleno)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Sequence

import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from app.dominio.simulador_agronomico import (
    codificar_cultura,
    gerar_dataset_financeiro,
    simular_cenario_economico,
)

FEATURES_FINANCEIRAS: list[str] = [
    "area_total",
    "investimento_inicial",
    "custo_implantacao_ha",
    "codigo_cultura",
    "historico_preco_mercado",
    "risco_climatico",
]


@dataclass
class ModeloPaybackArtefato:
    """Contêiner serializável com os dois regressores Random Forest financeiros."""

    rf_payback: RandomForestRegressor
    rf_lucro: RandomForestRegressor
    data_treino: str


def treinar_modelo_payback(
    dados_treino: pd.DataFrame | None = None,
    n_arvores: int = 80,
    seed: int = 42,
) -> ModeloPaybackArtefato:
    """Treina os regressores Random Forest de payback (anos) e lucro anual projetado."""
    if dados_treino is None:
        dados_treino = gerar_dataset_financeiro(n_amostras=350, seed=seed)

    x_treino = dados_treino[FEATURES_FINANCEIRAS]
    rf_payback = RandomForestRegressor(n_estimators=n_arvores, random_state=seed, n_jobs=-1)
    rf_payback.fit(x_treino, dados_treino["payback_anos"])

    rf_lucro = RandomForestRegressor(n_estimators=n_arvores, random_state=seed, n_jobs=-1)
    rf_lucro.fit(x_treino, dados_treino["lucro_anual_projetado"])

    return ModeloPaybackArtefato(
        rf_payback=rf_payback,
        rf_lucro=rf_lucro,
        data_treino=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )


def _formatar_tempo_payback(payback_anos: float) -> str:
    """Converte anos decimais para formato legível (`X anos e Y meses`)."""
    anos_int = int(payback_anos // 1)
    meses_restantes = round((payback_anos - anos_int) * 12)
    if meses_restantes == 12:
        anos_int += 1
        meses_restantes = 0

    if anos_int == 0:
        return f"{meses_restantes} meses"
    if meses_restantes == 0:
        return f"{anos_int} anos"
    return f"{anos_int} anos e {meses_restantes} meses"


def prever_payback_financeiro(
    objeto_modelo: ModeloPaybackArtefato,
    area_total: float,
    investimento_inicial: float,
    culturas: Sequence[str] | str,
    risco_climatico: float = 0.20,
) -> dict:
    """Estima o tempo de retorno (payback), lucro pleno anual e projeção da Curva J."""
    sim = simular_cenario_economico(
        area_total=area_total,
        investimento_inicial=investimento_inicial,
        culturas=culturas,
        risco_climatico=risco_climatico,
    )

    df_entrada = pd.DataFrame(
        [
            {
                "area_total": float(area_total),
                "investimento_inicial": float(investimento_inicial),
                "custo_implantacao_ha": float(sim["custo_implantacao_ha"]),
                "codigo_cultura": codificar_cultura(culturas),
                "historico_preco_mercado": 5.0,
                "risco_climatico": float(risco_climatico),
            }
        ]
    )

    pred_payback = float(objeto_modelo.rf_payback.predict(df_entrada)[0])
    pred_lucro = float(objeto_modelo.rf_lucro.predict(df_entrada)[0])

    return {
        "tempo_estimado_payback": _formatar_tempo_payback(pred_payback),
        "payback_anos_decimal": round(pred_payback, 2),
        "ponto_equilibrio": sim["ponto_equilibrio_safra"],
        "lucro_anual_projetado": round(pred_lucro, 2),
        "projecao_fluxo_caixa_curva_j": sim["fluxo_anos"],
    }
