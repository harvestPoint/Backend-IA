"""Esquemas Pydantic (contratos HTTP JSON) alinhados ao backend Ruby on Rails."""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PrevisaoColheitaRequest(BaseModel):
    """Corpo da requisição de previsão mensal de colheita (`POST /api/v1/prever-colheita`).

    Aceita tanto os nomes de campos usados pelo Rails (`data_plantio`, `ciclo_medio_dias`,
    `temperatura`, `umidade`, `lote_id`) quanto sinônimos agronômicos diretos.
    """

    model_config = ConfigDict(extra="allow")

    lote_id: Optional[int] = Field(default=None, description="ID do Lote no backend Rails.")
    recomendacao_id: Optional[int] = Field(
        default=None, description="ID opcional da RecomendacaoColheita no Rails."
    )
    cultura: str = Field(..., min_length=1, description="Nome da cultura (ex.: Manga Palmer, Uva, Melão, Tomate).")
    data_plantio: Optional[date] = Field(
        default=None,
        description="Data do plantio ou poda inicial (YYYY-MM-DD). Se informada, infere mês inicial e janela de 7 dias.",
    )
    mes_evento_inicial: Optional[int] = Field(
        default=None,
        ge=1,
        le=12,
        description="Mês do evento inicial (1 a 12). Opcional quando `data_plantio` é informado.",
    )
    tipo_evento: Optional[str] = Field(
        default=None,
        description="Tipo do manejo inicial (`poda_producao`, `plantio`, `semeadura`).",
    )
    ciclo_medio_dias: Optional[float] = Field(
        default=None,
        gt=0,
        description="Ciclo médio da cultura em dias (campo `Cultura.ciclo_medio_dias` do Rails).",
    )
    dias_ciclo_base: Optional[float] = Field(
        default=None,
        gt=0,
        description="Sinônimo de `ciclo_medio_dias` em dias.",
    )
    tipo_irrigacao: Optional[str] = Field(
        default="Gotejamento",
        description="Sistema de irrigação (`Gotejamento` ou `Microaspersao`).",
    )
    area_ha: Optional[float] = Field(default=None, gt=0, description="Área do lote em hectares.")
    area_hectares: Optional[float] = Field(default=None, gt=0, description="Sinônimo de `area_ha`.")
    risco_climatico: Optional[float] = Field(
        default=None, ge=0.0, le=1.0, description="Índice de risco climático (0.0 a 1.0)."
    )
    temperatura: Optional[float] = Field(
        default=None, description="Temperatura atual/média em °C (campo `LeituraSensor.temperatura`)."
    )
    temperatura_media_c: Optional[float] = Field(
        default=None, description="Sinônimo de `temperatura` em °C."
    )
    umidade: Optional[float] = Field(
        default=None, ge=0.0, le=100.0, description="Umidade relativa do ar/solo em % (`LeituraSensor.umidade`)."
    )
    umidade_relativa: Optional[float] = Field(
        default=None, ge=0.0, le=100.0, description="Sinônimo de `umidade` em %."
    )
    precipitacao_mm: Optional[float] = Field(
        default=None, ge=0.0, description="Precipitação média anual/sazonal em mm."
    )
    horas_sol_ano: Optional[float] = Field(
        default=None, ge=0.0, description="Insolação anual em horas."
    )

    @model_validator(mode="after")
    def validar_referencia_temporal(self) -> "PrevisaoColheitaRequest":
        """Garante que `mes_evento_inicial` ou `data_plantio` seja fornecido."""
        if self.mes_evento_inicial is None:
            if self.data_plantio is not None:
                self.mes_evento_inicial = self.data_plantio.month
            else:
                raise ValueError(
                    "Informe 'mes_evento_inicial' (1 a 12) ou 'data_plantio' (YYYY-MM-DD)."
                )
        return self


class PrevisaoColheitaResponse(BaseModel):
    """Resposta da previsão mensal de colheita compatível com `RecomendacaoColheita`."""

    sucesso: bool = True
    lote_id: Optional[int] = None
    cultura: str
    mes_evento_inicial: int
    tipo_evento: str
    mes_colheita: int = Field(..., ge=1, le=12, description="Mês previsto para colheita (1 a 12).")
    nome_mes_colheita: str = Field(..., description="Nome do mês previsto em Português-BR.")
    mes_previsto_num: int = Field(..., ge=1, le=12, description="Alias numérico do mês previsto.")
    mes_previsto_nome: str = Field(..., description="Alias nominal do mês previsto.")
    grau_confianca: float = Field(..., ge=0.0, le=1.0, description="Probabilidade da classe vencedora (0.0 a 1.0).")
    confianca_percentual: float = Field(..., ge=0.0, le=100.0, description="Grau de confiança em percentual (0 a 100).")
    data_inicio: str = Field(..., description="Data inicial sugerida da janela de colheita (YYYY-MM-DD).")
    data_fim: str = Field(..., description="Data final sugerida da janela de 7 dias (YYYY-MM-DD).")
    probabilidades_por_mes: dict[str, float] = Field(
        ..., description="Distribuição completa das probabilidades para os 12 meses."
    )
    janela_exportacao_favoravel: bool
    observacao_agronomica: str
    versao_modelo: str


class FeedbackColheitaRequest(BaseModel):
    """Corpo da requisição de feedback do agricultor (`POST /api/v1/feedback-colheita`)."""

    model_config = ConfigDict(extra="allow")

    recomendacao_id: Optional[int] = Field(
        default=None, description="ID da recomendação no backend Rails."
    )
    id_feedback: Optional[str] = Field(default=None, description="Identificador externo opcional.")
    mes_previsto: int = Field(..., ge=1, le=12, description="Mês que o modelo previu originalmente (1 a 12).")
    aceito: bool = Field(..., description="True se o agricultor aceitou; False se rejeitou.")
    mes_corrigido: Optional[int] = Field(
        default=None,
        ge=1,
        le=12,
        description="Mês real informado pelo produtor quando `aceito=False` (opcional).",
    )
    gatilho_retreino: int = Field(
        default=10,
        ge=1,
        le=1000,
        description="Frequência de feedbacks para disparo automático do retreinamento (padrão: 10).",
    )
    dados_entrada: Optional[dict[str, Any]] = Field(
        default=None,
        description="Features da lavoura usadas na previsão original (cultura, mes_evento_inicial, sensores, etc.).",
    )


class DetalhesRetreino(BaseModel):
    """Metadados gerados após a execução do retreinamento automático do Random Forest."""

    versao: str
    data_hora: str
    total_amostras: int
    oob_score: Optional[float] = None
    acuracia_treino: Optional[float] = None
    feedbacks_totais: int
    feedbacks_incorporados: int
    feedbacks_aceitos: int
    feedbacks_corrigidos: int
    feedbacks_sem_correcao: int


class FeedbackColheitaResponse(BaseModel):
    """Resposta do registro de feedback contínuo."""

    sucesso: bool = True
    id_feedback: str
    recomendacao_id: Optional[int] = None
    tipo_resposta: str
    mensagem: str
    total_feedbacks_acumulados: int
    feedbacks_para_proximo_retreino: int
    retreino_executado: bool
    detalhes_retreino: Optional[DetalhesRetreino] = None


class DiagnosticoRequest(BaseModel):
    """Corpo da requisição para diagnóstico completo da propriedade rural."""

    area_hectares: float = Field(..., gt=0, description="Área produtiva total em hectares.")
    investimento_inicial: float = Field(..., gt=0, description="Capital inicial disponível em R$.")
    culturas_desejadas: list[str] = Field(..., min_length=1, description="Lista de culturas desejadas.")
    mes_evento_inicial: int = Field(default=8, ge=1, le=12, description="Mês do evento inicial (1 a 12).")
    tipo_irrigacao: str = Field(default="Gotejamento", description="Sistema de irrigação.")
    regiao: str = Field(default="Vale do São Francisco", description="Região produtiva.")
    risco_climatico: float = Field(default=0.20, ge=0.0, le=1.0, description="Índice de risco climático.")


class StatusModeloResponse(BaseModel):
    """Auditoria do modelo ativo de colheita e contadores de feedback."""

    versao_ativa: str
    algoritmo: str
    data_treinamento: Optional[str] = None
    oob_score: Optional[float] = None
    num_amostras_treino: Optional[int] = None
    total_feedbacks_acumulados: int
    feedbacks_aceitos: int
    feedbacks_corrigidos: int
    feedbacks_rejeitados_sem_correcao: int
    historico_versoes: list[dict[str, Any]]
