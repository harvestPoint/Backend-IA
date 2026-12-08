"""API REST FastAPI do serviço HarvestPoint Backend-IA."""

from __future__ import annotations

import hmac
from fastapi import Depends, FastAPI, Header, HTTPException, status

from app.config import ConfiguracaoIA
from app.schemas import (
    AnaliseCompletaRequest,
    AnaliseCompletaResponse,
    FiltrosAnalise,
    QualidadeDadosResumo,
    RecomendacaoColheitaResponse,
    RecomendacaoExportacaoResponse,
)
from app.service import (
    executar_analise_climatica,
    executar_analise_completa,
    executar_recomendacoes_colheita,
    executar_recomendacoes_exportacao,
    executar_validacao_pipeline,
)
from app.synthetic import gerar_payload_sintetico_demonstracao

config_global = ConfiguracaoIA()

app = FastAPI(
    title="HarvestPoint Backend-IA",
    description=(
        "Módulo de Data Science, análise climática exploratória e recomendações interpretáveis "
        "de colheita e exportação para o HarvestPoint."
    ),
    version="1.0.0",
)


async def verificar_token_servico(x_service_token: str | None = Header(default=None)) -> None:
    """Valida token opcional de serviço entre Rails e Backend-IA sem expor segredos."""
    esperado = config_global.backend_ia_token
    if not esperado:
        return
    if not x_service_token or not hmac.compare_digest(x_service_token, esperado):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de serviço inválido ou ausente.",
        )


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "servico": "harvestpoint-backend-ia",
        "versao": "1.0.0",
        "fuso_horario": config_global.fuso_horario,
        "autenticacao_servico_ativa": bool(config_global.backend_ia_token),
    }


@app.post(
    "/api/v1/pipeline/validar",
    response_model=QualidadeDadosResumo,
    dependencies=[Depends(verificar_token_servico)],
)
async def validar_pipeline(payload: AnaliseCompletaRequest):
    return executar_validacao_pipeline(payload, config_global)


@app.post(
    "/api/v1/analise/clima",
    dependencies=[Depends(verificar_token_servico)],
)
async def analisar_clima_endpoint(payload: AnaliseCompletaRequest):
    return executar_analise_climatica(payload, config_global)


@app.post(
    "/api/v1/recomendacoes/colheita",
    response_model=list[RecomendacaoColheitaResponse],
    dependencies=[Depends(verificar_token_servico)],
)
async def recomendar_colheita_endpoint(payload: AnaliseCompletaRequest):
    return executar_recomendacoes_colheita(payload, config_global)


@app.post(
    "/api/v1/recomendacoes/exportacao",
    response_model=list[RecomendacaoExportacaoResponse],
    dependencies=[Depends(verificar_token_servico)],
)
async def recomendar_exportacao_endpoint(payload: AnaliseCompletaRequest):
    return executar_recomendacoes_exportacao(payload, config_global)


@app.post(
    "/api/v1/analise/completa",
    response_model=AnaliseCompletaResponse,
    dependencies=[Depends(verificar_token_servico)],
)
async def analisar_completo_endpoint(payload: AnaliseCompletaRequest):
    return executar_analise_completa(payload, config_global)


@app.get(
    "/api/v1/demo/sintetico",
    response_model=AnaliseCompletaResponse,
    dependencies=[Depends(verificar_token_servico)],
)
async def demo_sintetico_endpoint(
    propriedade_id: int | None = None,
    cultura_id: int | None = None,
    lote_id: int | None = None,
    dias: int | None = None,
):
    filtros = FiltrosAnalise(
        propriedade_id=propriedade_id,
        cultura_id=cultura_id,
        lote_id=lote_id,
        dias=dias,
    )
    payload = gerar_payload_sintetico_demonstracao(filtros=filtros)
    return executar_analise_completa(payload, config_global)
