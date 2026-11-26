"""Testes dos modelos financeiros Random Forest e do planejador integrado."""

from __future__ import annotations

from pathlib import Path

from app.config import ConfiguracaoServico
from app.ml.modelo_payback_rf import prever_payback_financeiro, treinar_modelo_payback
from app.ml.modelo_viabilidade_rf import (
    CLASSES_VIABILIDADE,
    classificar_viabilidade,
    treinar_modelo_viabilidade,
)
from app.servicos.planejador_fazenda import MotorIA


def test_payback_e_viabilidade_random_forest() -> None:
    modelo_payback = treinar_modelo_payback(n_arvores=30, seed=42)
    res_fin = prever_payback_financeiro(
        modelo_payback,
        area_total=15.0,
        investimento_inicial=120000.0,
        culturas=["Uva de Mesa", "Manga"],
    )
    assert res_fin["payback_anos_decimal"] > 0
    assert res_fin["lucro_anual_projetado"] > 0
    assert len(res_fin["projecao_fluxo_caixa_curva_j"]) == 5

    modelo_viab = treinar_modelo_viabilidade(n_arvores=30, seed=42)
    res_viab = classificar_viabilidade(
        modelo_viab,
        area_total=15.0,
        investimento_inicial=120000.0,
        culturas=["Uva de Mesa", "Manga"],
    )
    assert res_viab["classe_viabilidade"] in CLASSES_VIABILIDADE
    assert abs(sum(res_viab["probabilidades"].values()) - 1.0) < 0.02


def test_motor_ia_processar_planejamento_completo(tmp_path: Path) -> None:
    cfg = ConfiguracaoServico(
        dir_dados=tmp_path / "dados",
        dir_modelos=tmp_path / "modelos",
        n_arvores_colheita=30,
        n_arvores_financeiro=25,
    )
    motor = MotorIA(config=cfg)
    motor.inicializar()

    diag = motor.processar_planejamento(
        area_hectares=15.0,
        investimento_inicial=120000.0,
        culturas_desejadas=["Uva de Mesa", "Manga"],
        mes_evento_inicial=8,
    )

    assert diag["sucesso"] is True
    assert "previsao_colheita" in diag
    assert "camada_1_regressao" in diag
    assert "camada_2_classificacao" in diag
    assert "camada_3_zoneamento" in diag
    assert diag["camada_3_zoneamento"]["total_sensores_iot"] > 0
