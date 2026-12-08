"""Orquestrador do pipeline completo de Data Science e Recomendações."""

from __future__ import annotations

from app.analytics.exploratory import analisar_clima
from app.config import ConfiguracaoIA
from app.pipeline.cleaning import limpar_e_validar_leituras
from app.pipeline.ingestion import ingerir_dados
from app.pipeline.preparation import preparar_dataframe
from app.recommendations.export import gerar_recomendacoes_exportacao
from app.recommendations.harvest import gerar_recomendacoes_colheita
from app.schemas import (
    AnaliseClimaticaResponse,
    AnaliseCompletaRequest,
    AnaliseCompletaResponse,
    QualidadeDadosResumo,
    RecomendacaoColheitaResponse,
    RecomendacaoExportacaoResponse,
)


def executar_analise_completa(
    requisicao: AnaliseCompletaRequest,
    config: ConfiguracaoIA | None = None,
) -> AnaliseCompletaResponse:
    """Executa ingestão, limpeza, preparação, EDA e recomendações de colheita e exportação."""
    cfg = config or ConfiguracaoIA()
    dados = ingerir_dados(requisicao, fuso_nome=cfg.fuso_horario)
    limpeza = limpar_e_validar_leituras(dados, cfg)
    df = preparar_dataframe(limpeza.leituras_filtradas, dados)

    analise_clima = analisar_clima(df, dados, limpeza, cfg)
    recs_colheita = gerar_recomendacoes_colheita(df, dados, limpeza, analise_clima, cfg)
    recs_exportacao = gerar_recomendacoes_exportacao(dados, limpeza, recs_colheita)

    assert limpeza.resumo is not None
    return AnaliseCompletaResponse(
        data_analise=dados.data_referencia.isoformat(),
        origem_dados=requisicao.origem_dados,
        dados_sinteticos=requisicao.origem_dados == "sintetico_demonstracao",
        filtros_aplicados=requisicao.filtros,
        qualidade_dados=limpeza.resumo,
        analise_climatica=analise_clima,
        recomendacoes_colheita=recs_colheita,
        recomendacoes_exportacao=recs_exportacao,
    )


def executar_validacao_pipeline(
    requisicao: AnaliseCompletaRequest,
    config: ConfiguracaoIA | None = None,
) -> QualidadeDadosResumo:
    cfg = config or ConfiguracaoIA()
    dados = ingerir_dados(requisicao, fuso_nome=cfg.fuso_horario)
    limpeza = limpar_e_validar_leituras(dados, cfg)
    assert limpeza.resumo is not None
    return limpeza.resumo


def executar_analise_climatica(
    requisicao: AnaliseCompletaRequest,
    config: ConfiguracaoIA | None = None,
) -> dict:
    cfg = config or ConfiguracaoIA()
    dados = ingerir_dados(requisicao, fuso_nome=cfg.fuso_horario)
    limpeza = limpar_e_validar_leituras(dados, cfg)
    df = preparar_dataframe(limpeza.leituras_filtradas, dados)
    analise: AnaliseClimaticaResponse = analisar_clima(df, dados, limpeza, cfg)
    return {
        "data_analise": dados.data_referencia.isoformat(),
        "origem_dados": requisicao.origem_dados,
        "dados_sinteticos": requisicao.origem_dados == "sintetico_demonstracao",
        "qualidade_dados": limpeza.resumo.model_dump() if limpeza.resumo else {},
        "analise_climatica": analise.model_dump(),
    }


def executar_recomendacoes_colheita(
    requisicao: AnaliseCompletaRequest,
    config: ConfiguracaoIA | None = None,
) -> list[RecomendacaoColheitaResponse]:
    return executar_analise_completa(requisicao, config).recomendacoes_colheita


def executar_recomendacoes_exportacao(
    requisicao: AnaliseCompletaRequest,
    config: ConfiguracaoIA | None = None,
) -> list[RecomendacaoExportacaoResponse]:
    return executar_analise_completa(requisicao, config).recomendacoes_exportacao
