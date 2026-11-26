"""API HTTP FastAPI do microsserviço HarvestPoint AgroBusiness AI.

Fornece os endpoints consumidos pelo backend Ruby on Rails (`Api::RecomendacoesController`)
para previsão mensal de colheita, registro de feedback contínuo com retreinamento
automático a cada 10 feedbacks, diagnóstico completo e auditoria do modelo.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import ConfiguracaoServico, carregar_configuracao
from app.dominio.dados_embrapa import obter_clima_semiarido, obter_informacoes_culturas
from app.schemas import (
    DiagnosticoRequest,
    FeedbackColheitaRequest,
    FeedbackColheitaResponse,
    PrevisaoColheitaRequest,
    PrevisaoColheitaResponse,
    StatusModeloResponse,
)
from app.servicos.planejador_fazenda import MotorIA


def criar_app(config: ConfiguracaoServico | None = None) -> FastAPI:
    """Fábrica da aplicação FastAPI com ciclo de vida inicializado."""
    cfg = config or carregar_configuracao()
    motor_ia = MotorIA(config=cfg)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        motor_ia.inicializar()
        yield

    aplicacao = FastAPI(
        title="HarvestPoint AgroBusiness AI (Python / FastAPI)",
        description=(
            "Microsserviço de Machine Learning (Random Forest via scikit-learn) para previsão "
            "mensal de colheita, aprendizado contínuo por feedback do agricultor e planejamento "
            "agrícola integrado ao backend Ruby on Rails."
        ),
        version=cfg.versao_api,
        lifespan=lifespan,
    )

    aplicacao.state.motor_ia = motor_ia

    aplicacao.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @aplicacao.get("/", tags=["Sistema"])
    def raiz() -> dict[str, Any]:
        """Retorna metadados do microsserviço e catálogo das rotas ativas."""
        return {
            "status": "online",
            "servico": "HarvestPoint AgroBusiness AI (FastAPI + scikit-learn)",
            "versao": cfg.versao_api,
            "docs": "/docs",
            "endpoints_principais": {
                "previsao_colheita": "/api/v1/prever-colheita",
                "feedback_agricultor": "/api/v1/feedback-colheita",
                "diagnostico_completo": "/api/v1/diagnostico",
                "exemplo_real": "/api/v1/exemplo-real",
                "culturas": "/api/v1/culturas",
                "status_modelo": "/api/v1/status-modelo",
            },
        }

    @aplicacao.get("/health", tags=["Sistema"])
    def healthcheck() -> dict[str, Any]:
        """Verifica saúde do servidor e inicialização dos modelos Random Forest."""
        modelo = motor_ia.obter_modelo_colheita()
        return {
            "status": "healthy",
            "motor_inicializado": motor_ia.inicializado,
            "algoritmo": "Random Forest (scikit-learn)",
            "versao_modelo": modelo.versao,
            "data_hora": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    @aplicacao.get("/api/v1/culturas", tags=["Domínio Agronômico"])
    def listar_culturas() -> dict[str, Any]:
        """Retorna a base de conhecimento Embrapa Semiárido e parâmetros climáticos."""
        return {
            "clima_regional": obter_clima_semiarido(),
            "culturas": obter_informacoes_culturas(),
        }

    @aplicacao.post(
        "/api/v1/prever-colheita",
        response_model=PrevisaoColheitaResponse,
        tags=["Colheita ML"],
    )
    def prever_colheita(payload: PrevisaoColheitaRequest) -> dict[str, Any]:
        """Prevê o mês de colheita (1..12), probabilidades por mês, confiança e janela de 7 dias."""
        return motor_ia.prever_colheita(payload)

    @aplicacao.post(
        "/api/v1/feedback-colheita",
        response_model=FeedbackColheitaResponse,
        tags=["Colheita ML"],
    )
    def registrar_feedback(payload: FeedbackColheitaRequest) -> dict[str, Any]:
        """Registra aceite/rejeição do produtor e dispara retreinamento a cada 10 feedbacks."""
        dados_entrada = payload.dados_entrada
        if not dados_entrada:
            dados_entrada = {
                k: v
                for k, v in payload.model_dump().items()
                if k
                not in {
                    "recomendacao_id",
                    "id_feedback",
                    "mes_previsto",
                    "aceito",
                    "mes_corrigido",
                    "gatilho_retreino",
                    "dados_entrada",
                }
                and v is not None
            }

        return motor_ia.registrar_feedback(
            dados_entrada=dados_entrada,
            mes_previsto=payload.mes_previsto,
            aceito=payload.aceito,
            mes_corrigido=payload.mes_corrigido,
            recomendacao_id=payload.recomendacao_id,
            id_feedback=payload.id_feedback,
            gatilho_retreino=payload.gatilho_retreino,
        )

    @aplicacao.post("/api/v1/diagnostico", tags=["Planejamento Completo"])
    def diagnostico_completo(payload: DiagnosticoRequest) -> dict[str, Any]:
        """Executa o diagnóstico completo integrando colheita, payback, viabilidade e IoT."""
        return motor_ia.processar_planejamento(
            area_hectares=payload.area_hectares,
            investimento_inicial=payload.investimento_inicial,
            culturas_desejadas=payload.culturas_desejadas,
            mes_evento_inicial=payload.mes_evento_inicial,
            tipo_irrigacao=payload.tipo_irrigacao,
            regiao=payload.regiao,
            risco_climatico=payload.risco_climatico,
        )

    @aplicacao.get("/api/v1/exemplo-real", tags=["Planejamento Completo"])
    def exemplo_real() -> dict[str, Any]:
        """Executa caso de referência do Semiárido (15 ha, Uva e Manga, R$ 120.000)."""
        return motor_ia.processar_planejamento(
            area_hectares=15.0,
            investimento_inicial=120000.0,
            culturas_desejadas=["Uva de Mesa", "Manga"],
            mes_evento_inicial=8,
        )

    @aplicacao.get(
        "/api/v1/status-modelo",
        response_model=StatusModeloResponse,
        tags=["Auditoria ML"],
    )
    def status_modelo() -> dict[str, Any]:
        """Retorna versão ativa, métricas OOB, contadores de feedback e histórico de retreinos."""
        return motor_ia.obter_status_modelo()

    return aplicacao


app = criar_app()
