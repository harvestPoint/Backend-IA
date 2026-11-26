"""Modelo Random Forest para previsão mensal de colheita da safra.

Implementa o classificador probabilístico multiclasse (`RandomForestClassifier` do
`scikit-learn`) para prever o mês estimado de colheita (`1` a `12`) e retornar a
distribuição completa de probabilidades para todos os 12 meses do ano, mesmo quando
alguma classe não estiver presente em uma fatia específica de treino/retreino.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Mapping

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from app.dominio.dados_embrapa import (
    CATEGORIAS_CULTURA,
    CATEGORIAS_EVENTO,
    CATEGORIAS_IRRIGACAO,
    normalizar_identificador_cultura,
    normalizar_tipo_evento,
    normalizar_tipo_irrigacao,
    obter_clima_semiarido,
    obter_informacoes_culturas,
    obter_nome_mes,
)
from app.dominio.simulador_agronomico import gerar_dataset_inicial_colheita

COLUNAS_CATEGORICAS: list[str] = ["cultura", "tipo_evento", "tipo_irrigacao"]
COLUNAS_NUMERICAS: list[str] = [
    "mes_evento_inicial",
    "dias_ciclo_base",
    "area_ha",
    "risco_climatico",
    "temperatura_media_c",
    "umidade_relativa",
    "precipitacao_mm",
    "horas_sol_ano",
]
COLUNAS_FEATURES: list[str] = COLUNAS_CATEGORICAS + COLUNAS_NUMERICAS


@dataclass
class ModeloColheitaArtefato:
    """Contêiner serializável do pipeline Random Forest e metadados de auditoria."""

    pipeline: Pipeline
    versao: str
    data_treinamento: str
    num_amostras: int
    oob_score: float | None
    acuracia_treino: float
    n_arvores: int


def _criar_pipeline_colheita(
    n_arvores: int, seed: int, usar_oob: bool
) -> Pipeline:
    """Constrói o pipeline `ColumnTransformer` + `RandomForestClassifier`."""
    preprocessador = ColumnTransformer(
        transformers=[
            (
                "categoricas",
                OneHotEncoder(
                    categories=[
                        list(CATEGORIAS_CULTURA),
                        list(CATEGORIAS_EVENTO),
                        list(CATEGORIAS_IRRIGACAO),
                    ],
                    handle_unknown="ignore",
                    sparse_output=False,
                ),
                COLUNAS_CATEGORICAS,
            ),
            ("numericas", "passthrough", COLUNAS_NUMERICAS),
        ],
        remainder="drop",
    )

    classificador = RandomForestClassifier(
        n_estimators=n_arvores,
        oob_score=usar_oob,
        random_state=seed,
        n_jobs=-1,
    )

    return Pipeline(
        steps=[
            ("preprocessador", preprocessador),
            ("classifier", classificador),
        ]
    )


def treinar_modelo_colheita(
    dados_treino: pd.DataFrame | None = None,
    n_arvores: int = 100,
    seed: int = 42,
    pesos_amostras: np.ndarray | list[float] | None = None,
    versao: str = "v1.0.0",
) -> ModeloColheitaArtefato:
    """Treina o modelo Random Forest multiclasse para previsão do mês de colheita.

    Args:
        dados_treino: DataFrame contendo `COLUNAS_FEATURES` e alvo `mes_colheita` (`1..12`).
            Se `None`, gera automaticamente a base inicial calibrada da Embrapa.
        n_arvores: Quantidade de árvores no ensemble (`n_estimators`, padrão: `100`).
        seed: Semente aleatória para reprodutibilidade.
        pesos_amostras: Vetor opcional de pesos (`sample_weight`) por observação.
        versao: Tag de versão registrada no artefato (ex.: `"v1.0.0"`).

    Returns:
        Instância de `ModeloColheitaArtefato` pronta para inferência e persistência via `joblib`.
    """
    if dados_treino is None:
        dados_treino = gerar_dataset_inicial_colheita(n_amostras=600, seed=seed)

    df = dados_treino.copy()
    x_treino = df[COLUNAS_FEATURES]
    y_treino = df["mes_colheita"].astype(int).to_numpy()

    usar_oob = len(df) >= 30
    pipeline = _criar_pipeline_colheita(n_arvores=n_arvores, seed=seed, usar_oob=usar_oob)

    fit_params: dict[str, Any] = {}
    if pesos_amostras is not None and len(pesos_amostras) == len(df):
        fit_params["classifier__sample_weight"] = np.asarray(pesos_amostras, dtype=float)

    pipeline.fit(x_treino, y_treino, **fit_params)

    clf: RandomForestClassifier = pipeline.named_steps["classifier"]
    oob_val = getattr(clf, "oob_score_", None)
    oob_score = round(float(oob_val), 4) if oob_val is not None else None
    acuracia_treino = round(float(pipeline.score(x_treino, y_treino)), 4)

    return ModeloColheitaArtefato(
        pipeline=pipeline,
        versao=versao,
        data_treinamento=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        num_amostras=len(df),
        oob_score=oob_score,
        acuracia_treino=acuracia_treino,
        n_arvores=n_arvores,
    )


def _extrair_campo(dados: Mapping[str, Any], *chaves: str, padrao: Any = None) -> Any:
    """Retorna o primeiro valor não nulo entre múltiplas chaves sinônimas."""
    for chave in chaves:
        if chave in dados and dados[chave] is not None:
            return dados[chave]
    return padrao


def _parse_data_plantio(valor: Any) -> date | None:
    """Converte string ISO (`YYYY-MM-DD`) ou `date` para `datetime.date`."""
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor).strip()
    if not texto:
        return None
    return date.fromisoformat(texto[:10])


def normalizar_entrada_colheita(dados_entrada: Any) -> dict[str, Any]:
    """Normaliza payload do Rails ou objeto Pydantic para o vetor de features do modelo.

    Realiza o mapeamento automático entre atributos do Rails (`ciclo_medio_dias`,
    `temperatura`, `umidade`, `data_plantio`, `area_ha`) e as features internas,
    preenchendo valores ausentes com padrões da Embrapa Semiárido.
    """
    if hasattr(dados_entrada, "model_dump"):
        bruto: dict[str, Any] = dados_entrada.model_dump()
    elif isinstance(dados_entrada, Mapping):
        bruto = dict(dados_entrada)
    else:
        raise TypeError("dados_entrada deve ser um mapeamento (dict) ou modelo Pydantic.")

    culturas_info = obter_informacoes_culturas()
    clima = obter_clima_semiarido()

    cultura_id = normalizar_identificador_cultura(bruto.get("cultura"))
    info_cultura = culturas_info[cultura_id]

    data_plantio = _parse_data_plantio(bruto.get("data_plantio"))
    mes_evento_raw = bruto.get("mes_evento_inicial")
    if mes_evento_raw is not None:
        mes_evento_inicial = int(mes_evento_raw)
    elif data_plantio is not None:
        mes_evento_inicial = data_plantio.month
    else:
        mes_evento_inicial = date.today().month

    if not 1 <= mes_evento_inicial <= 12:
        raise ValueError("'mes_evento_inicial' deve estar entre 1 e 12.")

    tipo_evento = normalizar_tipo_evento(bruto.get("tipo_evento"), cultura_id)
    tipo_irrigacao = normalizar_tipo_irrigacao(bruto.get("tipo_irrigacao"))

    dias_ciclo_base = float(
        _extrair_campo(
            bruto,
            "ciclo_medio_dias",
            "dias_ciclo_base",
            padrao=info_cultura["dias_ciclo_poda_colheita"],
        )
    )
    area_ha = float(_extrair_campo(bruto, "area_ha", "area_hectares", padrao=15.0))
    risco_climatico = float(
        _extrair_campo(bruto, "risco_climatico", padrao=info_cultura["risco_climatico_base"])
    )
    temperatura_media_c = float(
        _extrair_campo(
            bruto, "temperatura", "temperatura_media_c", padrao=clima["temperatura_media_c"]
        )
    )
    umidade_relativa = float(
        _extrair_campo(
            bruto, "umidade", "umidade_relativa", padrao=clima["umidade_relativa_media"]
        )
    )
    precipitacao_mm = float(
        _extrair_campo(bruto, "precipitacao_mm", padrao=clima["precipitacao_media_anual_mm"])
    )
    horas_sol_ano = float(_extrair_campo(bruto, "horas_sol_ano", padrao=clima["horas_sol_ano"]))

    return {
        "lote_id": bruto.get("lote_id"),
        "data_plantio": data_plantio,
        "cultura": cultura_id,
        "mes_evento_inicial": mes_evento_inicial,
        "tipo_evento": tipo_evento,
        "dias_ciclo_base": dias_ciclo_base,
        "tipo_irrigacao": tipo_irrigacao,
        "area_ha": area_ha,
        "risco_climatico": risco_climatico,
        "temperatura_media_c": temperatura_media_c,
        "umidade_relativa": umidade_relativa,
        "precipitacao_mm": precipitacao_mm,
        "horas_sol_ano": horas_sol_ano,
    }


def calcular_janela_colheita(
    mes_colheita: int,
    mes_evento_inicial: int,
    dias_ciclo_base: float,
    data_plantio: date | None = None,
) -> tuple[str, str]:
    """Deriva uma sugestão de janela de colheita de 7 dias (`data_inicio` e `data_fim`).

    Quando `data_plantio` é informada pelo Rails, alinha o mês previsto pelo Random Forest
    à data estimada por `data_plantio + dias_ciclo_base`, garantindo que `data_inicio`
    pertença ao mês previsto e nunca seja anterior ao plantio.
    """
    if data_plantio is not None:
        data_ciclo = data_plantio + timedelta(days=max(1, round(dias_ciclo_base)))
        candidatos: list[date] = []
        for ano_cand in (data_ciclo.year - 1, data_ciclo.year, data_ciclo.year + 1):
            ultimo_dia = calendar.monthrange(ano_cand, mes_colheita)[1]
            dia = data_ciclo.day if data_ciclo.month == mes_colheita else 15
            cand = date(ano_cand, mes_colheita, min(dia, ultimo_dia))
            if cand >= data_plantio:
                candidatos.append(cand)
        data_inicio = min(candidatos, key=lambda d: abs((d - data_ciclo).days))
    else:
        ano_ref = date.today().year
        if mes_colheita < mes_evento_inicial:
            ano_ref += 1
        data_inicio = date(ano_ref, mes_colheita, 15)

    data_fim = data_inicio + timedelta(days=6)
    return data_inicio.isoformat(), data_fim.isoformat()


def prever_mes_colheita(
    objeto_modelo: ModeloColheitaArtefato, dados_entrada: Any
) -> dict[str, Any]:
    """Prevê o mês estimado de colheita (`1..12`), probabilidades e janela sugerida.

    Garante que `probabilidades_por_mes` contenha sempre os 12 meses (`Janeiro`..`Dezembro`),
    independentemente de quantas classes estavam presentes nos dados de treinamento.
    """
    entrada_norm = normalizar_entrada_colheita(dados_entrada)
    df_pred = pd.DataFrame([{col: entrada_norm[col] for col in COLUNAS_FEATURES}])

    probs_brutas = objeto_modelo.pipeline.predict_proba(df_pred)[0]
    clf: RandomForestClassifier = objeto_modelo.pipeline.named_steps["classifier"]
    classes_presentes = [int(c) for c in clf.classes_]

    prob_por_mes_num: dict[int, float] = {m: 0.0 for m in range(1, 13)}
    for cls_mes, prob in zip(classes_presentes, probs_brutas):
        if 1 <= cls_mes <= 12:
            prob_por_mes_num[cls_mes] = float(prob)

    mes_colheita = max(range(1, 13), key=lambda m: prob_por_mes_num[m])
    grau_confianca = round(prob_por_mes_num[mes_colheita], 4)
    confianca_percentual = round(grau_confianca * 100.0, 2)

    probabilidades_por_mes = {
        obter_nome_mes(m): round(prob_por_mes_num[m], 4) for m in range(1, 13)
    }

    data_inicio, data_fim = calcular_janela_colheita(
        mes_colheita=mes_colheita,
        mes_evento_inicial=entrada_norm["mes_evento_inicial"],
        dias_ciclo_base=entrada_norm["dias_ciclo_base"],
        data_plantio=entrada_norm["data_plantio"],
    )

    nome_mes = obter_nome_mes(mes_colheita)
    janela_ouro = mes_colheita in {10, 11, 12}

    return {
        "sucesso": True,
        "lote_id": entrada_norm["lote_id"],
        "cultura": entrada_norm["cultura"],
        "mes_evento_inicial": entrada_norm["mes_evento_inicial"],
        "tipo_evento": entrada_norm["tipo_evento"],
        "mes_colheita": mes_colheita,
        "nome_mes_colheita": nome_mes,
        "mes_previsto_num": mes_colheita,
        "mes_previsto_nome": nome_mes,
        "grau_confianca": grau_confianca,
        "confianca_percentual": confianca_percentual,
        "data_inicio": data_inicio,
        "data_fim": data_fim,
        "probabilidades_por_mes": probabilidades_por_mes,
        "janela_exportacao_favoravel": janela_ouro,
        "observacao_agronomica": (
            "Excelente janela: a colheita coincide com a demanda de exportação do Vale do São Francisco."
            if janela_ouro
            else "Janela comercial regular: colheita voltada prioritariamente ao mercado regional interno."
        ),
        "versao_modelo": objeto_modelo.versao,
    }
