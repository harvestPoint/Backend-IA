"""Esquemas Pydantic de entrada e saída do módulo HarvestPoint Backend-IA."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


# =====================================================================
# Modelos de Entrada (espelham exatamente os modelos/serializers Rails)
# =====================================================================

class PropriedadeInput(BaseModel):
    id: int
    nome: str
    municipio: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    area_total: float | None = None


class CulturaInput(BaseModel):
    id: int
    nome: str
    ciclo_medio_dias: int = 120
    temperatura_min: float = 20.0
    temperatura_max: float = 35.0
    umidade_min: float = 40.0
    umidade_max: float = 70.0


class LoteInput(BaseModel):
    id: int
    nome: str
    propriedade_id: int
    propriedade: str | None = None
    cultura_id: int | None = None
    cultura: str | None = None
    area: float | None = None
    area_ha: float | None = None
    data_plantio: str | None = None
    data_fim_ciclo: str | None = None
    previsao_colheita_cadastrada: str | None = None
    data_inicio_recomendacao: str | None = None
    data_fim_recomendacao: str | None = None
    status: str | None = "ATIVO"
    # Campo opcional: inexistente no schema atual do PostgreSQL; quando ausente, não inventamos.
    producao_estimada_kg: float | None = None
    maturacao_brix: float | None = None


class SensorInput(BaseModel):
    id: int
    codigo: str
    lote_id: int | None = None
    status: str | None = "ATIVO"


class LeituraInput(BaseModel):
    id: int | None = None
    sensor_id: int | None = None
    sensor_codigo: str | None = None
    lote_id: int | None = None
    temperatura: float | str | None = None
    umidade: float | str | None = None
    data_hora: str | None = None


class ClimaRegiaoInput(BaseModel):
    id: int | None = None
    propriedade_id: int
    data_previsao: str
    temperatura_min: float
    temperatura_max: float
    chance_chuva_percentual: float = 0.0
    precipitacao_mm: float | None = None


class PrecoMercadoInput(BaseModel):
    id: int | None = None
    cultura_id: int
    cultura_nome: str | None = None
    preco_medio: float
    moeda: str = "BRL"
    data_cotacao: str


class DestinoComexInput(BaseModel):
    pais: str
    kg: float = 0.0
    fob_usd: float = 0.0
    participacao: float = 0.0


class ExportacaoComexInput(BaseModel):
    produto: str
    ncm: str | None = None
    meses_pico: list[int] = Field(default_factory=list)
    top_destinos: list[DestinoComexInput] = Field(default_factory=list)
    total_kg_12m: float | None = None
    total_fob_usd_12m: float | None = None
    preco_medio_usd_kg: float | None = None
    fonte: str | None = None
    atualizado_em: str | None = None
    erro: str | None = None


class FatiaLogisticaInput(BaseModel):
    nome: str
    kg: float = 0.0
    fob_usd: float = 0.0
    participacao: float = 0.0


class LogisticaComexInput(BaseModel):
    produto: str
    ncm: str | None = None
    total_kg: float | None = None
    modais: list[FatiaLogisticaInput] = Field(default_factory=list)
    saidas: list[FatiaLogisticaInput] = Field(default_factory=list)
    fonte: str | None = None
    atualizado_em: str | None = None
    erro: str | None = None


class DolarInput(BaseModel):
    compra: float | None = None
    venda: float | None = None
    data_hora: str | None = None
    fonte: str | None = None
    erro: str | None = None


class CustoLogisticoInput(BaseModel):
    """Estrutura opcional caso custos e prazos logísticos sejam fornecidos."""

    produto: str
    mercado_destino: str | None = None
    modal: str | None = None
    custo_estimado_brl_kg: float | None = None
    custo_total_estimado_brl: float | None = None
    prazo_estimado_dias: int | None = None


class FiltrosAnalise(BaseModel):
    propriedade_id: int | None = None
    cultura_id: int | None = None
    lote_id: int | None = None
    data_inicio: str | None = None
    data_fim: str | None = None
    dias: int | None = None


class AnaliseCompletaRequest(BaseModel):
    propriedades: list[PropriedadeInput] = Field(default_factory=list)
    culturas: list[CulturaInput] = Field(default_factory=list)
    lotes: list[LoteInput] = Field(default_factory=list)
    sensores: list[SensorInput] = Field(default_factory=list)
    leituras: list[LeituraInput] = Field(default_factory=list)
    clima_regioes: list[ClimaRegiaoInput] = Field(default_factory=list)
    precos_mercado: list[PrecoMercadoInput] = Field(default_factory=list)
    exportacao_comex: list[ExportacaoComexInput] = Field(default_factory=list)
    logistica_comex: list[LogisticaComexInput] = Field(default_factory=list)
    dolar: DolarInput | None = None
    custos_logisticos: list[CustoLogisticoInput] = Field(default_factory=list)
    filtros: FiltrosAnalise = Field(default_factory=FiltrosAnalise)
    data_referencia: str | None = None
    origem_dados: Literal["banco_rails", "sintetico_demonstracao"] = "banco_rails"


# =====================================================================
# Modelos de Saída (estruturados e interpretáveis)
# =====================================================================

class RegistroDescartado(BaseModel):
    indice: int
    leitura_id: int | None = None
    sensor_id: int | None = None
    categoria: str
    motivo: str
    temperatura_original: Any = None
    umidade_original: Any = None
    data_hora_original: Any = None


class QualidadeDadosResumo(BaseModel):
    origem_dados: str
    dados_sinteticos: bool
    total_leituras_recebidas: int
    total_leituras_validas: int
    total_leituras_filtradas: int
    total_leituras_descartadas: int
    taxa_aproveitamento_pct: float
    eventos_extremos_preservados: int
    descartes_por_categoria: dict[str, int]
    alertas_qualidade: list[str]
    registros_descartados: list[RegistroDescartado]
    limitacoes_estrutura: list[str]


class EstatisticaVariavel(BaseModel):
    media: float | None = None
    minima: float | None = None
    maxima: float | None = None
    mediana: float | None = None
    desvio_padrao: float | None = None
    amplitude: float | None = None


class PontoSerieDiaria(BaseModel):
    dia: str
    temperatura_media: float
    temperatura_min: float
    temperatura_max: float
    umidade_media: float
    umidade_min: float
    umidade_max: float
    amplitude_termica: float
    leituras: int
    atipico: bool = False
    motivos_atipicos: list[str] = Field(default_factory=list)


class ComparativoEntidade(BaseModel):
    id: int
    nome: str
    contexto: str | None = None
    total_leituras: int
    temperatura_media: float | None = None
    temperatura_min: float | None = None
    temperatura_max: float | None = None
    umidade_media: float | None = None
    umidade_min: float | None = None
    umidade_max: float | None = None
    pct_dentro_faixa: float | None = None
    eventos_extremos: int = 0


class RiscoClimatico(BaseModel):
    lote_id: int | None = None
    lote_nome: str | None = None
    propriedade_nome: str | None = None
    cultura: str | None = None
    tipo: str
    severidade: Literal["baixo", "medio", "alto"]
    indicador_observado: str
    descricao: str
    fonte_regra: str


class AnaliseClimaticaResponse(BaseModel):
    periodo_analisado: dict[str, Any]
    temperatura: EstatisticaVariavel
    umidade: EstatisticaVariavel
    pct_dentro_faixa_temp: float | None = None
    pct_dentro_faixa_umid: float | None = None
    pct_conforto_geral: float | None = None
    serie_diaria: list[PontoSerieDiaria]
    comparativo_propriedades: list[ComparativoEntidade]
    comparativo_lotes: list[ComparativoEntidade]
    periodos_atipicos: list[PontoSerieDiaria]
    riscos_identificados: list[RiscoClimatico]


class RecomendacaoColheitaResponse(BaseModel):
    lote_id: int
    lote_nome: str
    propriedade_nome: str | None = None
    cultura: str
    data_plantio: str | None = None
    previsao_colheita_cadastrada: str | None = None
    periodo_recomendado: dict[str, Any]
    classificacao: Literal["favoravel", "atencao", "desfavoravel"]
    score_climatico: float | None = None
    determina_maturacao_real: bool = False
    indicadores_utilizados: dict[str, Any]
    justificativa: str
    data_analise: str
    dados_suficientes: bool
    limitacoes: list[str]
    regra_referencia: str


class RecomendacaoExportacaoResponse(BaseModel):
    produto_analisado: str
    lote_id: int
    lote_nome: str
    propriedade_nome: str | None = None
    area_ha: float | None = None
    producao_estimada_kg: float | None = None
    previsao_colheita: str | None = None
    classificacao_colheita: str | None = None
    mercado_destino_considerado: str | None = None
    destinos_alternativos: list[dict[str, Any]] = Field(default_factory=list)
    preco_referencia_local: dict[str, Any] | None = None
    preco_referencia_exportacao: dict[str, Any] | None = None
    modalidade_logistica: str | None = None
    saidas_logisticas_principais: list[dict[str, Any]] = Field(default_factory=list)
    custo_estimado: dict[str, Any] | None = None
    prazo_estimado_dias: int | None = None
    compatibilidade: Literal["favoravel", "atencao", "desfavoravel", "incompleta"]
    recomendacao_incompleta: bool
    indicadores_influentes: dict[str, Any]
    justificativa: str
    data_analise: str
    informacoes_ausentes: list[str]
    limitacoes: list[str]


class AnaliseCompletaResponse(BaseModel):
    data_analise: str
    origem_dados: str
    dados_sinteticos: bool
    filtros_aplicados: FiltrosAnalise
    qualidade_dados: QualidadeDadosResumo
    analise_climatica: AnaliseClimaticaResponse
    recomendacoes_colheita: list[RecomendacaoColheitaResponse]
    recomendacoes_exportacao: list[RecomendacaoExportacaoResponse]
