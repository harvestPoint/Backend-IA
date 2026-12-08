"""Gerador explícito de dados sintéticos APENAS para testes e demonstrações controladas.

Nunca deve ser confundido com dados reais do PostgreSQL; toda resposta produzida
a partir deste gerador carrega origem_dados='sintetico_demonstracao' e dados_sinteticos=True.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.schemas import (
    AnaliseCompletaRequest,
    ClimaRegiaoInput,
    CulturaInput,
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


def gerar_payload_sintetico_demonstracao(
    data_base: datetime | None = None,
    filtros: FiltrosAnalise | None = None,
) -> AnaliseCompletaRequest:
    """Cria um cenário demonstrativo inspirado no seed do Vale do São Francisco."""
    fuso = ZoneInfo("America/Recife")
    agora = (data_base or datetime.now(fuso)).replace(minute=0, second=0, microsecond=0)
    hoje = agora.date()

    propriedades = [
        PropriedadeInput(
            id=1,
            nome="Fazenda Boa Vista (Demo Sintética)",
            municipio="Petrolina - PE",
            latitude=-9.3891,
            longitude=-40.5027,
            area_total=250.0,
        ),
        PropriedadeInput(
            id=2,
            nome="Sítio Mandacaru (Demo Sintética)",
            municipio="Juazeiro - BA",
            latitude=-9.4167,
            longitude=-40.5033,
            area_total=120.0,
        ),
    ]

    culturas = [
        CulturaInput(
            id=1,
            nome="Manga Palmer",
            ciclo_medio_dias=120,
            temperatura_min=22.0,
            temperatura_max=36.0,
            umidade_min=40.0,
            umidade_max=70.0,
        ),
        CulturaInput(
            id=2,
            nome="Uva Thompson",
            ciclo_medio_dias=110,
            temperatura_min=20.0,
            temperatura_max=33.0,
            umidade_min=45.0,
            umidade_max=65.0,
        ),
    ]

    lotes = [
        LoteInput(
            id=1,
            nome="Lote A1 - Manga",
            propriedade_id=1,
            propriedade="Fazenda Boa Vista (Demo Sintética)",
            cultura_id=1,
            cultura="Manga Palmer",
            area=85.0,
            area_ha=85.0,
            data_plantio=(hoje - timedelta(days=98)).isoformat(),
            status="ATIVO",
        ),
        LoteInput(
            id=2,
            nome="Lote B2 - Uva",
            propriedade_id=1,
            propriedade="Fazenda Boa Vista (Demo Sintética)",
            cultura_id=2,
            cultura="Uva Thompson",
            area=65.0,
            area_ha=65.0,
            data_plantio=(hoje - timedelta(days=88)).isoformat(),
            status="ATIVO",
        ),
        LoteInput(
            id=3,
            nome="Lote C3 - Manga",
            propriedade_id=2,
            propriedade="Sítio Mandacaru (Demo Sintética)",
            cultura_id=1,
            cultura="Manga Palmer",
            area=40.0,
            area_ha=40.0,
            data_plantio=(hoje - timedelta(days=60)).isoformat(),
            status="ATIVO",
        ),
    ]

    sensores = [
        SensorInput(id=1, codigo="24:6F:28:AB:CD:01", lote_id=1, status="ATIVO"),
        SensorInput(id=2, codigo="24:6F:28:AB:CD:02", lote_id=2, status="ATIVO"),
        SensorInput(id=3, codigo="24:6F:28:AB:CD:03", lote_id=3, status="ATIVO"),
    ]

    leituras: list[LeituraInput] = []
    idx = 1
    for dia_offset in range(7):
        for hora_step in (6, 12, 18):
            ts = agora - timedelta(days=6 - dia_offset)
            ts = ts.replace(hour=hora_step)
            # Lote 1: Manga dentro da faixa na maior parte, com onda de calor legítima no dia 5
            t1 = 38.8 if (dia_offset == 5 and hora_step == 12) else (26.0 + (hora_step / 6.0) * 2.5)
            u1 = 36.0 if (dia_offset == 5 and hora_step == 12) else (58.0 - (hora_step / 6.0) * 3.0)
            leituras.append(LeituraInput(id=idx, sensor_id=1, temperatura=round(t1, 1), umidade=round(u1, 1), data_hora=ts.isoformat()))
            idx += 1

            # Lote 2: Uva com condições estáveis
            t2 = 24.5 + (hora_step / 6.0) * 1.8
            u2 = 54.0 - (hora_step / 6.0) * 1.5
            leituras.append(LeituraInput(id=idx, sensor_id=2, temperatura=round(t2, 1), umidade=round(u2, 1), data_hora=ts.isoformat()))
            idx += 1

            # Lote 3: Manga em crescimento com umidade alta pontual
            t3 = 27.0 + (hora_step / 6.0) * 1.5
            u3 = 76.0 if (dia_offset == 4 and hora_step == 6) else 56.0
            leituras.append(LeituraInput(id=idx, sensor_id=3, temperatura=round(t3, 1), umidade=round(u3, 1), data_hora=ts.isoformat()))
            idx += 1

    # Injeta 2 leituras com defeito proposital para demonstrar o log de auditoria do pipeline
    leituras.append(LeituraInput(id=9001, sensor_id=1, temperatura=120.0, umidade=50.0, data_hora=(agora - timedelta(hours=2)).isoformat()))
    leituras.append(LeituraInput(id=9002, sensor_id=2, temperatura=25.0, umidade=55.0, data_hora=leituras[1].data_hora))

    clima = [
        ClimaRegiaoInput(
            id=i + 1,
            propriedade_id=1,
            data_previsao=(hoje + timedelta(days=i)).isoformat(),
            temperatura_min=23.0,
            temperatura_max=34.5,
            chance_chuva_percentual=15.0 if i != 3 else 70.0,
            precipitacao_mm=0.0 if i != 3 else 12.4,
        )
        for i in range(5)
    ]

    precos = [
        PrecoMercadoInput(id=1, cultura_id=1, cultura_nome="Manga Palmer", preco_medio=16.8, moeda="BRL", data_cotacao=hoje.isoformat()),
        PrecoMercadoInput(id=2, cultura_id=2, cultura_nome="Uva Thompson", preco_medio=18.5, moeda="BRL", data_cotacao=hoje.isoformat()),
    ]

    exportacao_comex = [
        ExportacaoComexInput(
            produto="Manga",
            ncm="08045020",
            meses_pico=[8, 9, 10, 11],
            top_destinos=[
                DestinoComexInput(pais="Países Baixos (Holanda)", kg=95000000, fob_usd=118000000, participacao=42.5),
                DestinoComexInput(pais="Estados Unidos", kg=54000000, fob_usd=72000000, participacao=24.1),
            ],
            preco_medio_usd_kg=1.28,
            fonte="sintetico_demonstracao",
        ),
        ExportacaoComexInput(
            produto="Uva",
            ncm="08061000",
            meses_pico=[9, 10, 11, 12],
            top_destinos=[
                DestinoComexInput(pais="Estados Unidos", kg=31000000, fob_usd=74000000, participacao=46.0),
                DestinoComexInput(pais="Países Baixos (Holanda)", kg=22000000, fob_usd=48000000, participacao=32.6),
            ],
            preco_medio_usd_kg=2.35,
            fonte="sintetico_demonstracao",
        ),
    ]

    logistica_comex = [
        LogisticaComexInput(
            produto="Manga",
            ncm="08045020",
            modais=[
                FatiaLogisticaInput(nome="MARITIMA", kg=198000000, fob_usd=230000000, participacao=92.4),
                FatiaLogisticaInput(nome="AEREA", kg=15000000, fob_usd=35000000, participacao=7.0),
            ],
            saidas=[
                FatiaLogisticaInput(nome="0317900 - ALF - FORTALEZA", kg=110000000, fob_usd=130000000, participacao=51.3),
                FatiaLogisticaInput(nome="0517800 - ALF - SALVADOR", kg=58000000, fob_usd=68000000, participacao=27.1),
            ],
            fonte="sintetico_demonstracao",
        ),
        LogisticaComexInput(
            produto="Uva",
            ncm="08061000",
            modais=[
                FatiaLogisticaInput(nome="MARITIMA", kg=62000000, fob_usd=142000000, participacao=93.8),
                FatiaLogisticaInput(nome="AEREA", kg=3800000, fob_usd=12000000, participacao=5.8),
            ],
            saidas=[
                FatiaLogisticaInput(nome="0317900 - ALF - FORTALEZA", kg=34000000, fob_usd=76000000, participacao=51.4),
                FatiaLogisticaInput(nome="0417902 - ALF - PORTO DE SUAPE", kg=21000000, fob_usd=48000000, participacao=31.8),
            ],
            fonte="sintetico_demonstracao",
        ),
    ]

    return AnaliseCompletaRequest(
        propriedades=propriedades,
        culturas=culturas,
        lotes=lotes,
        sensores=sensores,
        leituras=leituras,
        clima_regioes=clima,
        precos_mercado=precos,
        exportacao_comex=exportacao_comex,
        logistica_comex=logistica_comex,
        dolar=DolarInput(compra=5.45, venda=5.48, data_hora=agora.isoformat(), fonte="sintetico_demonstracao"),
        filtros=filtros or FiltrosAnalise(),
        data_referencia=agora.isoformat(),
        origem_dados="sintetico_demonstracao",
    )
