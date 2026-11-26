"""Testes unitários do modelo Random Forest de previsão mensal de colheita."""

from __future__ import annotations

from datetime import date

import pandas as pd

from app.dominio.dados_embrapa import NOMES_MESES
from app.dominio.simulador_agronomico import gerar_dataset_inicial_colheita
from app.ml.modelo_colheita_rf import prever_mes_colheita, treinar_modelo_colheita


def test_previsao_mensal_retorna_12_probabilidades_e_confianca_valida() -> None:
    modelo = treinar_modelo_colheita(n_arvores=50, seed=42)
    resultado = prever_mes_colheita(
        modelo,
        {
            "cultura": "Manga Palmer",
            "mes_evento_inicial": 8,
            "tipo_evento": "poda_producao",
            "area_ha": 15.0,
            "tipo_irrigacao": "Gotejamento",
        },
    )

    assert resultado["sucesso"] is True
    assert 1 <= resultado["mes_colheita"] <= 12
    assert resultado["nome_mes_colheita"] == NOMES_MESES[resultado["mes_colheita"] - 1]
    assert 0.0 < resultado["grau_confianca"] <= 1.0
    assert abs(resultado["confianca_percentual"] - round(resultado["grau_confianca"] * 100.0, 2)) < 0.05

    probs = resultado["probabilidades_por_mes"]
    assert list(probs.keys()) == list(NOMES_MESES)
    assert abs(sum(probs.values()) - 1.0) < 0.02


def test_garante_12_classes_mesmo_com_meses_ausentes_no_treino() -> None:
    df_completo = gerar_dataset_inicial_colheita(n_amostras=300, seed=7)
    df_parcial = df_completo[df_completo["mes_colheita"].isin([3, 7, 11])].copy()
    assert set(df_parcial["mes_colheita"].unique()).issubset({3, 7, 11})

    modelo = treinar_modelo_colheita(dados_treino=df_parcial, n_arvores=30, seed=7)
    resultado = prever_mes_colheita(
        modelo,
        {
            "cultura": "uva",
            "mes_evento_inicial": 7,
            "area_ha": 4.0,
        },
    )

    probs = resultado["probabilidades_por_mes"]
    assert len(probs) == 12
    assert list(probs.keys()) == list(NOMES_MESES)
    assert probs["Janeiro"] == 0.0
    assert probs["Fevereiro"] == 0.0
    assert resultado["mes_colheita"] in {3, 7, 11}


def test_mapeamento_rails_data_plantio_e_janela_de_7_dias() -> None:
    modelo = treinar_modelo_colheita(n_arvores=50, seed=42)
    resultado = prever_mes_colheita(
        modelo,
        {
            "lote_id": 99,
            "cultura": "Uva de Mesa",
            "data_plantio": "2026-08-10",
            "ciclo_medio_dias": 105,
            "area_ha": 4.5,
            "temperatura": 27.2,
            "umidade": 58.0,
        },
    )

    assert resultado["lote_id"] == 99
    assert resultado["mes_evento_inicial"] == 8

    inicio = date.fromisoformat(resultado["data_inicio"])
    fim = date.fromisoformat(resultado["data_fim"])
    assert (fim - inicio).days == 6
    assert inicio.month == resultado["mes_colheita"]
    assert inicio >= date(2026, 8, 10)
