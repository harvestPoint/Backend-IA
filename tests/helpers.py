"""Helpers compartilhados pelos testes do Backend-IA."""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.schemas import (
    AnaliseCompletaRequest,
    ClimaRegiaoInput,
    CulturaInput,
    CustoLogisticoInput,
    DestinoComexInput,
    DolarInput,
    ExportacaoComexInput,
    FatiaLogisticaInput,
    FiltrosAnalise,
    LeituraInput,
    LogisticaComexInput,
    LoteInput,
    PrecoMercadoInput,
    PropriedadeInput,
    SensorInput,
)

FUSO = ZoneInfo("America/Recife")


def construir_base_request(
    *,
    leituras: list[LeituraInput] | None = None,
    dias_plantio: int = 98,
    producao_kg: float | None = None,
    incluir_precos: bool = True,
    incluir_comex: bool = True,
    incluir_custos: bool = False,
    clima_regioes: list[ClimaRegiaoInput] | None = None,
    filtros: FiltrosAnalise | None = None,
) -> AnaliseCompletaRequest:
    agora = datetime(2026, 12, 8, 12, 0, 0, tzinfo=FUSO)
    hoje = agora.date()

    props = [
        PropriedadeInput(id=1, nome="Fazenda Boa Vista", municipio="Petrolina - PE", latitude=-9.3891, longitude=-40.5027, area_total=250.0),
        PropriedadeInput(id=2, nome="Sítio Mandacaru", municipio="Juazeiro - BA", latitude=-9.4167, longitude=-40.5033, area_total=120.0),
    ]
    culturas = [
        CulturaInput(id=1, nome="Manga Palmer", ciclo_medio_dias=120, temperatura_min=22.0, temperatura_max=36.0, umidade_min=40.0, umidade_max=70.0),
        CulturaInput(id=2, nome="Uva Thompson", ciclo_medio_dias=110, temperatura_min=20.0, temperatura_max=33.0, umidade_min=45.0, umidade_max=65.0),
    ]
    lotes = [
        LoteInput(
            id=10,
            nome="Lote A1 - Manga",
            propriedade_id=1,
            propriedade="Fazenda Boa Vista",
            cultura_id=1,
            cultura="Manga Palmer",
            area=85.0,
            data_plantio=(hoje - timedelta(days=dias_plantio)).isoformat(),
            producao_estimada_kg=producao_kg,
            status="ATIVO",
        ),
        LoteInput(
            id=20,
            nome="Lote B2 - Uva",
            propriedade_id=2,
            propriedade="Sítio Mandacaru",
            cultura_id=2,
            cultura="Uva Thompson",
            area=40.0,
            data_plantio=(hoje - timedelta(days=90)).isoformat(),
            producao_estimada_kg=producao_kg,
            status="ATIVO",
        ),
    ]
    sensores = [
        SensorInput(id=100, codigo="AA:BB:CC:00:01", lote_id=10, status="ATIVO"),
        SensorInput(id=200, codigo="AA:BB:CC:00:02", lote_id=20, status="ATIVO"),
    ]

    if leituras is None:
        leituras = [
            LeituraInput(
                id=i + 1,
                sensor_id=100,
                temperatura=27.0 + (i % 3) * 0.5,
                umidade=55.0 + (i % 2) * 2.0,
                data_hora=(agora - timedelta(hours=8 - i)).isoformat(),
            )
            for i in range(8)
        ]

    precos = (
        [
            PrecoMercadoInput(id=1, cultura_id=1, cultura_nome="Manga Palmer", preco_medio=16.8, moeda="BRL", data_cotacao=hoje.isoformat()),
            PrecoMercadoInput(id=2, cultura_id=2, cultura_nome="Uva Thompson", preco_medio=18.5, moeda="BRL", data_cotacao=hoje.isoformat()),
        ]
        if incluir_precos
        else []
    )

    exp_comex = (
        [
            ExportacaoComexInput(
                produto="Manga",
                ncm="08045020",
                meses_pico=[11, 12, 1],
                top_destinos=[DestinoComexInput(pais="Países Baixos", kg=1000000, fob_usd=1300000, participacao=45.0)],
                preco_medio_usd_kg=1.30,
                fonte="api",
            )
        ]
        if incluir_comex
        else []
    )
    log_comex = (
        [
            LogisticaComexInput(
                produto="Manga",
                ncm="08045020",
                modais=[FatiaLogisticaInput(nome="MARITIMA", kg=900000, fob_usd=1100000, participacao=90.0)],
                saidas=[FatiaLogisticaInput(nome="0317900 - ALF - FORTALEZA", kg=500000, fob_usd=600000, participacao=50.0)],
                fonte="api",
            )
        ]
        if incluir_comex
        else []
    )
    custos = (
        [
            CustoLogisticoInput(
                produto="Manga",
                mercado_destino="Países Baixos",
                modal="MARITIMA",
                custo_estimado_brl_kg=2.45,
                custo_total_estimado_brl=24500.0,
                prazo_estimado_dias=18,
            )
        ]
        if incluir_custos
        else []
    )

    return AnaliseCompletaRequest(
        propriedades=props,
        culturas=culturas,
        lotes=lotes,
        sensores=sensores,
        leituras=leituras,
        clima_regioes=clima_regioes or [],
        precos_mercado=precos,
        exportacao_comex=exp_comex,
        logistica_comex=log_comex,
        dolar=DolarInput(compra=5.40, venda=5.50, data_hora=agora.isoformat(), fonte="api") if incluir_precos else None,
        custos_logisticos=custos,
        filtros=filtros or FiltrosAnalise(),
        data_referencia=agora.isoformat(),
        origem_dados="banco_rails",
    )
