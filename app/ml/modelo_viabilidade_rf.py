"""Modelo Random Forest para classificação probabilística de viabilidade econômica."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Sequence

import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from app.dominio.simulador_agronomico import (
    codificar_cultura,
    gerar_dataset_financeiro,
    simular_cenario_economico,
)
from app.ml.modelo_payback_rf import FEATURES_FINANCEIRAS

CLASSES_VIABILIDADE: tuple[str, ...] = (
    "Alto Risco",
    "Moderado",
    "Equilibrado",
    "Alta Rentabilidade",
)


@dataclass
class ModeloViabilidadeArtefato:
    """Contêiner serializável do classificador Random Forest de viabilidade econômica."""

    rf_viabilidade: RandomForestClassifier
    classes: tuple[str, ...]
    data_treino: str


def treinar_modelo_viabilidade(
    dados_treino: pd.DataFrame | None = None,
    n_arvores: int = 80,
    seed: int = 42,
) -> ModeloViabilidadeArtefato:
    """Treina o classificador Random Forest para faixas de risco/retorno econômico."""
    if dados_treino is None:
        dados_treino = gerar_dataset_financeiro(n_amostras=350, seed=seed)

    rf_viabilidade = RandomForestClassifier(n_estimators=n_arvores, random_state=seed, n_jobs=-1)
    rf_viabilidade.fit(dados_treino[FEATURES_FINANCEIRAS], dados_treino["classe_viabilidade"])

    return ModeloViabilidadeArtefato(
        rf_viabilidade=rf_viabilidade,
        classes=CLASSES_VIABILIDADE,
        data_treino=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )


def classificar_viabilidade(
    objeto_modelo: ModeloViabilidadeArtefato,
    area_total: float,
    investimento_inicial: float,
    culturas: Sequence[str] | str,
    risco_climatico: float = 0.20,
) -> dict:
    """Estima a classe de viabilidade do investimento e probabilidades por classe."""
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

    probs_raw = objeto_modelo.rf_viabilidade.predict_proba(df_entrada)[0]
    classes_modelo = list(objeto_modelo.rf_viabilidade.classes_)

    probs_dict: dict[str, float] = {cls: 0.0 for cls in CLASSES_VIABILIDADE}
    for cls, prob in zip(classes_modelo, probs_raw):
        if cls in probs_dict:
            probs_dict[cls] = round(float(prob), 4)

    classe_vencedora = max(CLASSES_VIABILIDADE, key=lambda cls: probs_dict[cls])

    fatores = {
        "cobertura_capital_proprio": round(
            (investimento_inicial / (sim["custo_implantacao_total"] + 1e-5)) * 100.0, 1
        ),
        "estrategia_giro_rapido": (
            "Consórcio com cultura de giro rápido (liquidez inicial)"
            if sim["area_giro"] > 0
            else "Sem cultura temporária de giro rápido"
        ),
        "sensibilidade_climatica": f"{round(risco_climatico * 100):.0f}% de risco parametrizado",
    }

    return {
        "classe_viabilidade": classe_vencedora,
        "probabilidades": probs_dict,
        "fatores_diagnostico": fatores,
    }
