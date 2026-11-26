"""Testes do motor de feedback contínuo e disparo de retreinamento a cada 10 registros."""

from __future__ import annotations

import json
from pathlib import Path

import joblib

from app.ml.motor_feedback import (
    carregar_historico_feedback,
    registrar_feedback_agricultor,
)


def _entrada_padrao() -> dict:
    return {
        "cultura": "Manga Palmer",
        "mes_evento_inicial": 8,
        "tipo_evento": "poda_producao",
        "area_ha": 12.0,
        "tipo_irrigacao": "Gotejamento",
        "temperatura": 27.0,
        "umidade": 58.0,
    }


def test_aceite_e_rejeicao_com_e_sem_mes_corrigido(tmp_path: Path) -> None:
    dir_dados = tmp_path / "dados"
    dir_modelos = tmp_path / "modelos"

    res_aceite = registrar_feedback_agricultor(
        dados_entrada=_entrada_padrao(),
        mes_previsto=12,
        aceito=True,
        recomendacao_id=10,
        dir_dados=dir_dados,
        dir_modelos=dir_modelos,
    )
    assert res_aceite["tipo_resposta"] == "aceite_confirmado"
    assert res_aceite["retreino_executado"] is False

    res_corr = registrar_feedback_agricultor(
        dados_entrada=_entrada_padrao(),
        mes_previsto=12,
        aceito=False,
        mes_corrigido=11,
        recomendacao_id=11,
        dir_dados=dir_dados,
        dir_modelos=dir_modelos,
    )
    assert res_corr["tipo_resposta"] == "rejeicao_com_correcao"

    res_sem = registrar_feedback_agricultor(
        dados_entrada=_entrada_padrao(),
        mes_previsto=12,
        aceito=False,
        mes_corrigido=None,
        recomendacao_id=12,
        dir_dados=dir_dados,
        dir_modelos=dir_modelos,
    )
    assert res_sem["tipo_resposta"] == "rejeicao_sem_correcao"
    assert res_sem["total_feedbacks_acumulados"] == 3
    assert res_sem["feedbacks_para_proximo_retreino"] == 7

    df = carregar_historico_feedback(dir_dados)
    assert len(df) == 3

    assert bool(df.loc[0, "valido_para_treino"]) is True
    assert float(df.loc[0, "peso_amostra"]) == 2.0
    assert int(df.loc[0, "mes_alvo_treino"]) == 12

    assert bool(df.loc[1, "valido_para_treino"]) is True
    assert float(df.loc[1, "peso_amostra"]) == 3.0
    assert int(df.loc[1, "mes_alvo_treino"]) == 11

    assert bool(df.loc[2, "valido_para_treino"]) is False
    assert float(df.loc[2, "peso_amostra"]) == 0.0
    assert df["mes_alvo_treino"].isna().iloc[2]


def test_gatilho_automatico_de_retreino_a_cada_10_feedbacks(tmp_path: Path) -> None:
    dir_dados = tmp_path / "dados"
    dir_modelos = tmp_path / "modelos"

    for i in range(1, 10):
        res = registrar_feedback_agricultor(
            dados_entrada=_entrada_padrao(),
            mes_previsto=12,
            aceito=(i != 5),
            mes_corrigido=11 if i == 5 else None,
            dir_dados=dir_dados,
            dir_modelos=dir_modelos,
            n_arvores=30,
        )
        assert res["retreino_executado"] is False
        assert res["feedbacks_para_proximo_retreino"] == 10 - i

    # 10º feedback: rejeição sem correção também conta para o gatilho, sem inventar rótulo
    res_10 = registrar_feedback_agricultor(
        dados_entrada=_entrada_padrao(),
        mes_previsto=12,
        aceito=False,
        mes_corrigido=None,
        dir_dados=dir_dados,
        dir_modelos=dir_modelos,
        n_arvores=30,
    )
    assert res_10["retreino_executado"] is True
    assert res_10["total_feedbacks_acumulados"] == 10
    assert res_10["feedbacks_para_proximo_retreino"] == 10

    detalhes = res_10["detalhes_retreino"]
    assert detalhes is not None
    assert detalhes["versao"] == "v1.1.0"
    assert detalhes["feedbacks_totais"] == 10
    assert detalhes["feedbacks_aceitos"] == 8
    assert detalhes["feedbacks_corrigidos"] == 1
    assert detalhes["feedbacks_sem_correcao"] == 1
    assert detalhes["feedbacks_incorporados"] == 9
    assert detalhes["total_amostras"] == 609

    caminho_modelo = dir_modelos / "modelo_colheita_rf.joblib"
    assert caminho_modelo.exists()
    artefato = joblib.load(caminho_modelo)
    assert artefato.versao == "v1.1.0"

    registro = json.loads((dir_modelos / "registro_modelos.json").read_text(encoding="utf-8"))
    assert len(registro) == 1
    assert registro[0]["versao"] == "v1.1.0"
