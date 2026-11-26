"""Motor de aprendizado contínuo por feedback do agricultor e retreino automático.

Gerencia o registro seguro e concorrente de avaliações (`aceito = True` ou
`aceito = False` com/sem `mes_corrigido`), persistência atômica em CSV/joblib e
disparo automático do retreinamento do Random Forest a cada `10` novos feedbacks
(limiar configurável).
"""

from __future__ import annotations

import json
import os
import random
import tempfile
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from app.dominio.simulador_agronomico import gerar_dataset_inicial_colheita
from app.ml.modelo_colheita_rf import (
    COLUNAS_FEATURES,
    normalizar_entrada_colheita,
    treinar_modelo_colheita,
)

COLUNAS_FEEDBACK: list[str] = [
    "id_feedback",
    "recomendacao_id",
    "data_hora",
    "cultura",
    "mes_evento_inicial",
    "tipo_evento",
    "dias_ciclo_base",
    "tipo_irrigacao",
    "area_ha",
    "risco_climatico",
    "temperatura_media_c",
    "umidade_relativa",
    "precipitacao_mm",
    "horas_sol_ano",
    "mes_previsto",
    "aceito",
    "mes_corrigido",
    "mes_alvo_treino",
    "valido_para_treino",
    "peso_amostra",
]

_FEEDBACK_LOCK = threading.Lock()


def garantir_diretorios(dir_dados: Path | str, dir_modelos: Path | str) -> tuple[Path, Path]:
    """Garante que os diretórios de persistência de dados e modelos existam."""
    p_dados = Path(dir_dados)
    p_modelos = Path(dir_modelos)
    p_dados.mkdir(parents=True, exist_ok=True)
    p_modelos.mkdir(parents=True, exist_ok=True)
    return p_dados, p_modelos


def salvar_joblib_atomico(objeto: Any, caminho_destino: Path | str) -> Path:
    """Serializa artefato com `joblib.dump` em arquivo temporário e realiza troca atômica."""
    destino = Path(caminho_destino)
    destino.parent.mkdir(parents=True, exist_ok=True)

    fd, caminho_temp = tempfile.mkstemp(
        prefix="atomic_", suffix=".joblib", dir=str(destino.parent)
    )
    os.close(fd)
    try:
        joblib.dump(objeto, caminho_temp)
        os.replace(caminho_temp, destino)
    except Exception:
        if os.path.exists(caminho_temp):
            os.remove(caminho_temp)
        raise
    return destino


def salvar_texto_atomico(conteudo: str, caminho_destino: Path | str) -> Path:
    """Escreve conteúdo textual (CSV/JSON) de forma atômica via `os.replace`."""
    destino = Path(caminho_destino)
    destino.parent.mkdir(parents=True, exist_ok=True)

    fd, caminho_temp = tempfile.mkstemp(
        prefix="atomic_", suffix=".tmp", dir=str(destino.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(conteudo)
        os.replace(caminho_temp, destino)
    except Exception:
        if os.path.exists(caminho_temp):
            os.remove(caminho_temp)
        raise
    return destino


def obter_caminho_feedback_csv(dir_dados: Path | str = "dados") -> Path:
    """Retorna o caminho do CSV de histórico acumulado de feedbacks."""
    return Path(dir_dados) / "historico_feedback.csv"


def carregar_historico_feedback(dir_dados: Path | str = "dados") -> pd.DataFrame:
    """Carrega o histórico de feedbacks ou retorna DataFrame estruturado vazio."""
    caminho_csv = obter_caminho_feedback_csv(dir_dados)
    if caminho_csv.exists():
        df = pd.read_csv(caminho_csv)
        if not df.empty:
            return df
    return pd.DataFrame(columns=COLUNAS_FEEDBACK)


def carregar_registro_modelos(dir_modelos: Path | str = "modelos") -> list[dict[str, Any]]:
    """Lê o arquivo `registro_modelos.json` contendo o histórico de versões."""
    caminho_reg = Path(dir_modelos) / "registro_modelos.json"
    if not caminho_reg.exists():
        return []
    try:
        conteudo = json.loads(caminho_reg.read_text(encoding="utf-8"))
        return conteudo if isinstance(conteudo, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def registrar_feedback_agricultor(
    dados_entrada: dict[str, Any],
    mes_previsto: int,
    aceito: bool,
    mes_corrigido: int | None = None,
    recomendacao_id: int | None = None,
    id_feedback: str | None = None,
    gatilho_retreino: int = 10,
    dir_dados: Path | str = "dados",
    dir_modelos: Path | str = "modelos",
    n_arvores: int = 100,
) -> dict[str, Any]:
    """Registra a resposta do agricultor e dispara retreinamento a cada `gatilho_retreino` registros.

    Regras de negócio aplicadas:
        1. `aceito = True`: confirma `mes_previsto` como alvo supervisionado com peso `2.0`.
        2. `aceito = False` e `mes_corrigido` informado (`1..12`): usa `mes_corrigido` como
           alvo supervisionado com peso prioritário `3.0`.
        3. `aceito = False` sem `mes_corrigido`: registra o caso negativo com
           `valido_para_treino = False` e `peso_amostra = 0.0`, sem inventar rótulo arbitrário.
           Fica armazenado para auditoria e evolução futura (ex.: penalização negativa/DPO).
    """
    if gatilho_retreino < 1:
        raise ValueError("'gatilho_retreino' deve ser maior ou igual a 1.")

    mes_prev = int(mes_previsto)
    if not 1 <= mes_prev <= 12:
        raise ValueError("'mes_previsto' deve estar entre 1 e 12.")

    aceito_bool = bool(aceito)
    mes_corr_val: int | None = None
    if mes_corrigido is not None and str(mes_corrigido).strip() != "":
        mes_corr_val = int(mes_corrigido)
        if not 1 <= mes_corr_val <= 12:
            raise ValueError("'mes_corrigido' deve estar entre 1 e 12.")

    entrada_norm = normalizar_entrada_colheita(dados_entrada)
    id_fb = id_feedback or (
        f"FB-{datetime.now().strftime('%Y%m%d%H%M%S')}-{random.randint(1000, 9999)}"
    )

    if aceito_bool:
        mes_alvo_treino: int | None = mes_prev
        valido_para_treino = True
        peso_amostra = 2.0
        tipo_resposta = "aceite_confirmado"
        mensagem = "Feedback registrado: previsão aceita e incorporada à base com peso 2.0."
    elif mes_corr_val is not None:
        mes_alvo_treino = mes_corr_val
        valido_para_treino = True
        peso_amostra = 3.0
        tipo_resposta = "rejeicao_com_correcao"
        mensagem = (
            f"Feedback registrado: previsão rejeitada e corrigida para o mês {mes_corr_val} "
            "com peso prioritário 3.0."
        )
    else:
        mes_alvo_treino = None
        valido_para_treino = False
        peso_amostra = 0.0
        tipo_resposta = "rejeicao_sem_correcao"
        mensagem = (
            "Feedback registrado: rejeição sem indicação de mês correto gravada para auditoria "
            "(não usada no treino supervisionado para evitar alvo arbitrário)."
        )

    novo_registro = {
        "id_feedback": id_fb,
        "recomendacao_id": recomendacao_id,
        "data_hora": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "cultura": entrada_norm["cultura"],
        "mes_evento_inicial": int(entrada_norm["mes_evento_inicial"]),
        "tipo_evento": entrada_norm["tipo_evento"],
        "dias_ciclo_base": float(entrada_norm["dias_ciclo_base"]),
        "tipo_irrigacao": entrada_norm["tipo_irrigacao"],
        "area_ha": float(entrada_norm["area_ha"]),
        "risco_climatico": float(entrada_norm["risco_climatico"]),
        "temperatura_media_c": float(entrada_norm["temperatura_media_c"]),
        "umidade_relativa": float(entrada_norm["umidade_relativa"]),
        "precipitacao_mm": float(entrada_norm["precipitacao_mm"]),
        "horas_sol_ano": float(entrada_norm["horas_sol_ano"]),
        "mes_previsto": mes_prev,
        "aceito": aceito_bool,
        "mes_corrigido": mes_corr_val,
        "mes_alvo_treino": mes_alvo_treino,
        "valido_para_treino": valido_para_treino,
        "peso_amostra": peso_amostra,
    }

    with _FEEDBACK_LOCK:
        p_dados, p_modelos = garantir_diretorios(dir_dados, dir_modelos)
        historico = carregar_historico_feedback(p_dados)
        df_novo = pd.DataFrame([novo_registro], columns=COLUNAS_FEEDBACK)
        historico_atualizado = (
            df_novo if historico.empty else pd.concat([historico, df_novo], ignore_index=True)
        )

        caminho_csv = obter_caminho_feedback_csv(p_dados)
        salvar_texto_atomico(historico_atualizado.to_csv(index=False), caminho_csv)

        total_feedbacks = int(len(historico_atualizado))
        disparar_retreino = (total_feedbacks % gatilho_retreino) == 0

        detalhes_retreino: dict[str, Any] | None = None
        if disparar_retreino:
            detalhes_retreino = _executar_retreinamento_interno(
                historico=historico_atualizado,
                dir_modelos=p_modelos,
                n_arvores=n_arvores,
            )

    resto = total_feedbacks % gatilho_retreino
    feedbacks_para_proximo = gatilho_retreino if resto == 0 else gatilho_retreino - resto

    return {
        "sucesso": True,
        "id_feedback": id_fb,
        "recomendacao_id": recomendacao_id,
        "tipo_resposta": tipo_resposta,
        "mensagem": mensagem,
        "total_feedbacks_acumulados": total_feedbacks,
        "feedbacks_para_proximo_retreino": feedbacks_para_proximo,
        "retreino_executado": disparar_retreino,
        "detalhes_retreino": detalhes_retreino,
    }


def _executar_retreinamento_interno(
    historico: pd.DataFrame,
    dir_modelos: Path,
    n_arvores: int = 100,
    seed_base: int = 42,
) -> dict[str, Any]:
    """Combina a base inicial com feedbacks válidos e salva o novo Random Forest."""
    df_base = gerar_dataset_inicial_colheita(n_amostras=600, seed=seed_base)
    df_base["peso_amostra"] = 1.0

    mask_validos = historico["valido_para_treino"].astype(str).str.lower().isin({"true", "1"})
    feedbacks_validos = historico[mask_validos].copy()

    if not feedbacks_validos.empty:
        df_fb = feedbacks_validos[COLUNAS_FEATURES].copy()
        df_fb["mes_colheita"] = feedbacks_validos["mes_alvo_treino"].astype(int)
        df_fb["peso_amostra"] = feedbacks_validos["peso_amostra"].astype(float)
        df_consolidado = pd.concat([df_base, df_fb], ignore_index=True)
    else:
        df_consolidado = df_base

    registro_anterior = carregar_registro_modelos(dir_modelos)
    proximo_num = len(registro_anterior) + 1
    tag_versao = f"v1.{proximo_num}.0"

    novo_modelo = treinar_modelo_colheita(
        dados_treino=df_consolidado,
        n_arvores=n_arvores,
        seed=seed_base + proximo_num,
        pesos_amostras=df_consolidado["peso_amostra"].to_numpy(),
        versao=tag_versao,
    )

    caminho_modelo = dir_modelos / "modelo_colheita_rf.joblib"
    salvar_joblib_atomico(novo_modelo, caminho_modelo)

    aceitos_mask = historico["aceito"].astype(str).str.lower().isin({"true", "1"})
    corrigidos_mask = historico["mes_corrigido"].notna()

    nova_entrada = {
        "versao": tag_versao,
        "data_hora": novo_modelo.data_treinamento,
        "total_amostras": int(len(df_consolidado)),
        "oob_score": novo_modelo.oob_score,
        "acuracia_treino": novo_modelo.acuracia_treino,
        "feedbacks_totais": int(len(historico)),
        "feedbacks_incorporados": int(len(feedbacks_validos)),
        "feedbacks_aceitos": int(aceitos_mask.sum()),
        "feedbacks_corrigidos": int(corrigidos_mask.sum()),
        "feedbacks_sem_correcao": int((~aceitos_mask & ~corrigidos_mask).sum()),
    }

    registro_atualizado = [*registro_anterior, nova_entrada]
    salvar_texto_atomico(
        json.dumps(registro_atualizado, ensure_ascii=False, indent=2),
        dir_modelos / "registro_modelos.json",
    )
    return nova_entrada


def executar_retreinamento_colheita(
    dir_dados: Path | str = "dados",
    dir_modelos: Path | str = "modelos",
    n_arvores: int = 100,
) -> dict[str, Any]:
    """Executa manualmente o retreinamento completo combinando base inicial + feedbacks."""
    with _FEEDBACK_LOCK:
        p_dados, p_modelos = garantir_diretorios(dir_dados, dir_modelos)
        historico = carregar_historico_feedback(p_dados)
        return _executar_retreinamento_interno(
            historico=historico,
            dir_modelos=p_modelos,
            n_arvores=n_arvores,
        )
