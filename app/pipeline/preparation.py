"""Módulo de preparação e engenharia de atributos em pandas."""

from __future__ import annotations

import pandas as pd

from app.pipeline.ingestion import DadosIngeridos
from app.pipeline.cleaning import LeituraLimpa


COLUNAS_DF = [
    "leitura_id",
    "sensor_id",
    "sensor_codigo",
    "lote_id",
    "lote_nome",
    "propriedade_id",
    "propriedade_nome",
    "cultura_id",
    "cultura_nome",
    "temperatura",
    "umidade",
    "data_hora",
    "dia_local",
    "hora_local",
    "evento_climatico_extremo",
    "temp_min_ideal",
    "temp_max_ideal",
    "umid_min_ideal",
    "umid_max_ideal",
    "dentro_faixa_temp",
    "dentro_faixa_umid",
    "dentro_faixa_geral",
]


def preparar_dataframe(leituras: list[LeituraLimpa], dados: DadosIngeridos) -> pd.DataFrame:
    """Converte leituras limpas em DataFrame enriquecido com faixas ideais e colunas temporais."""
    if not leituras:
        return pd.DataFrame(columns=COLUNAS_DF)

    registros = []
    for l in leituras:
        cult = dados.culturas_por_id.get(l.cultura_id) if l.cultura_id is not None else None
        t_min = float(cult.temperatura_min) if cult else 20.0
        t_max = float(cult.temperatura_max) if cult else 32.0
        u_min = float(cult.umidade_min) if cult else 40.0
        u_max = float(cult.umidade_max) if cult else 75.0

        ok_t = t_min <= l.temperatura <= t_max
        ok_u = u_min <= l.umidade <= u_max

        registros.append(
            {
                "leitura_id": l.leitura_id,
                "sensor_id": l.sensor_id,
                "sensor_codigo": l.sensor_codigo,
                "lote_id": l.lote_id,
                "lote_nome": l.lote_nome,
                "propriedade_id": l.propriedade_id,
                "propriedade_nome": l.propriedade_nome,
                "cultura_id": l.cultura_id,
                "cultura_nome": l.cultura_nome,
                "temperatura": float(l.temperatura),
                "umidade": float(l.umidade),
                "data_hora": l.data_hora,
                "dia_local": l.data_hora.strftime("%Y-%m-%d"),
                "hora_local": l.data_hora.hour,
                "evento_climatico_extremo": bool(l.evento_climatico_extremo),
                "temp_min_ideal": t_min,
                "temp_max_ideal": t_max,
                "umid_min_ideal": u_min,
                "umid_max_ideal": u_max,
                "dentro_faixa_temp": ok_t,
                "dentro_faixa_umid": ok_u,
                "dentro_faixa_geral": ok_t and ok_u,
            }
        )

    df = pd.DataFrame(registros)
    df = df.sort_values("data_hora").reset_index(drop=True)
    return df
