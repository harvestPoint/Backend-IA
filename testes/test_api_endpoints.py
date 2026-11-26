"""Testes de integração da API FastAPI alinhados aos fluxos do Rails."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.api.main import criar_app
from app.config import ConfiguracaoServico


def test_api_fluxo_completo_previsao_feedback_e_retreino(tmp_path: Path) -> None:
    cfg = ConfiguracaoServico(
        dir_dados=tmp_path / "dados",
        dir_modelos=tmp_path / "modelos",
        n_arvores_colheita=30,
        n_arvores_financeiro=20,
        gatilho_retreino=10,
    )
    app = criar_app(config=cfg)

    with TestClient(app) as client:
        resp_health = client.get("/health")
        assert resp_health.status_code == 200
        assert resp_health.json()["status"] == "healthy"

        resp_culturas = client.get("/api/v1/culturas")
        assert resp_culturas.status_code == 200
        assert "manga" in resp_culturas.json()["culturas"]

        # Erro de validação quando nem mes_evento_inicial nem data_plantio são informados
        resp_invalida = client.post("/api/v1/prever-colheita", json={"cultura": "manga"})
        assert resp_invalida.status_code == 422

        # Chamada simulando Api::RecomendacoesController#gerar
        payload_gerar = {
            "lote_id": 7,
            "cultura": "Manga Palmer",
            "data_plantio": "2026-08-10",
            "ciclo_medio_dias": 115,
            "area_ha": 8.0,
            "temperatura": 27.3,
            "umidade": 57.0,
        }
        resp_prev = client.post("/api/v1/prever-colheita", json=payload_gerar)
        assert resp_prev.status_code == 200
        dados_prev = resp_prev.json()
        assert 1 <= dados_prev["mes_colheita"] <= 12
        assert len(dados_prev["probabilidades_por_mes"]) == 12
        assert 0.0 <= dados_prev["grau_confianca"] <= 1.0
        assert dados_prev["data_inicio"] < dados_prev["data_fim"]

        # 10 feedbacks via endpoint HTTP disparando retreino e hot-reload
        for idx in range(1, 11):
            resp_fb = client.post(
                "/api/v1/feedback-colheita",
                json={
                    "recomendacao_id": 100 + idx,
                    "mes_previsto": dados_prev["mes_colheita"],
                    "aceito": idx <= 8,
                    "mes_corrigido": 11 if idx == 9 else None,
                    "dados_entrada": payload_gerar,
                },
            )
            assert resp_fb.status_code == 200
            fb_json = resp_fb.json()
            assert fb_json["retreino_executado"] is (idx == 10)

        # Verifica que o modelo em memória foi recarregado para v1.1.0
        resp_status = client.get("/api/v1/status-modelo")
        assert resp_status.status_code == 200
        status_json = resp_status.json()
        assert status_json["versao_ativa"] == "v1.1.0"
        assert status_json["total_feedbacks_acumulados"] == 10
        assert len(status_json["historico_versoes"]) == 1

        # Verifica endpoints de diagnóstico e exemplo-real preservados
        resp_ex = client.get("/api/v1/exemplo-real")
        assert resp_ex.status_code == 200
        assert resp_ex.json()["versao_ia"] == "v1.1.0"
