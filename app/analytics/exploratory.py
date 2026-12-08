"""Análise exploratória climática: estatísticas, séries temporais, comparações e riscos."""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.config import ConfiguracaoIA
from app.pipeline.cleaning import ResultadoLimpeza
from app.pipeline.ingestion import DadosIngeridos
from app.schemas import (
    AnaliseClimaticaResponse,
    ComparativoEntidade,
    EstatisticaVariavel,
    PontoSerieDiaria,
    RiscoClimatico,
)


def _estatisticas_serie(serie: pd.Series) -> EstatisticaVariavel:
    if serie.empty:
        return EstatisticaVariavel()
    min_v = float(serie.min())
    max_v = float(serie.max())
    std_v = float(serie.std(ddof=1)) if len(serie) > 1 else 0.0
    return EstatisticaVariavel(
        media=round(float(serie.mean()), 2),
        minima=round(min_v, 2),
        maxima=round(max_v, 2),
        mediana=round(float(serie.median()), 2),
        desvio_padrao=round(std_v, 2),
        amplitude=round(max_v - min_v, 2),
    )


def _comparar_entidade(
    df: pd.DataFrame,
    col_id: str,
    col_nome: str,
    contexto_col: str | None = None,
) -> list[ComparativoEntidade]:
    if df.empty:
        return []

    resultado: list[ComparativoEntidade] = []
    for ent_id, grupo in df.groupby(col_id, sort=True):
        nome = str(grupo[col_nome].iloc[0])
        ctx = str(grupo[contexto_col].iloc[0]) if contexto_col and contexto_col in grupo else None
        resultado.append(
            ComparativoEntidade(
                id=int(ent_id),
                nome=nome,
                contexto=ctx,
                total_leituras=int(len(grupo)),
                temperatura_media=round(float(grupo["temperatura"].mean()), 2),
                temperatura_min=round(float(grupo["temperatura"].min()), 2),
                temperatura_max=round(float(grupo["temperatura"].max()), 2),
                umidade_media=round(float(grupo["umidade"].mean()), 2),
                umidade_min=round(float(grupo["umidade"].min()), 2),
                umidade_max=round(float(grupo["umidade"].max()), 2),
                pct_dentro_faixa=round(float(grupo["dentro_faixa_geral"].mean() * 100.0), 1),
                eventos_extremos=int(grupo["evento_climatico_extremo"].sum()),
            )
        )
    return sorted(resultado, key=lambda item: item.nome)


def _identificar_riscos_lote(
    df: pd.DataFrame,
    dados: DadosIngeridos,
    limpeza: ResultadoLimpeza,
    config: ConfiguracaoIA,
) -> list[RiscoClimatico]:
    riscos: list[RiscoClimatico] = []

    for lote_id in sorted(limpeza.lotes_filtrados_ids):
        lote = dados.lotes_por_id[lote_id]
        prop = dados.propriedades_por_id.get(lote.propriedade_id)
        prop_nome = prop.nome if prop else lote.propriedade
        cult = (
            dados.culturas_por_id.get(lote.cultura_id)
            if lote.cultura_id is not None
            else (dados.culturas_por_nome.get(lote.cultura.strip().lower()) if lote.cultura else None)
        )
        cult_nome = cult.nome if cult else (lote.cultura or "Não definida")
        regra = config.obter_regra_cultura(cult_nome)

        grupo = df[df["lote_id"] == lote_id] if not df.empty else pd.DataFrame()

        if not grupo.empty:
            t_max = float(grupo["temperatura"].max())
            t_min = float(grupo["temperatura"].min())
            u_max = float(grupo["umidade"].max())
            u_min = float(grupo["umidade"].min())

            lim_t_max = float(cult.temperatura_max) if cult else regra.temp_otima_max
            lim_t_min = float(cult.temperatura_min) if cult else regra.temp_otima_min
            lim_u_max = float(cult.umidade_max) if cult else regra.umid_otima_max
            lim_u_min = float(cult.umidade_min) if cult else regra.umid_otima_min

            # 1. Estresse térmico por calor
            if t_max >= regra.temp_estresse_critico or t_max > lim_t_max:
                sev = "alto" if t_max >= regra.temp_estresse_critico else "medio"
                riscos.append(
                    RiscoClimatico(
                        lote_id=lote_id,
                        lote_nome=lote.nome,
                        propriedade_nome=prop_nome,
                        cultura=cult_nome,
                        tipo="ESTRESSE_TERMICO_CALOR",
                        severidade=sev,
                        indicador_observado=f"Máxima registrada de {t_max:.1f}°C (ideal <= {lim_t_max:.1f}°C)",
                        descricao=(
                            f"Temperatura elevada no lote {lote.nome} ({t_max:.1f}°C). "
                            "Pode causar queima solar ou queda de qualidade pós-colheita."
                        ),
                        fonte_regra=regra.fonte_referencia,
                    )
                )

            # 2. Frio atípico / abaixo da faixa
            if t_min <= regra.temp_frio_critico or t_min < lim_t_min:
                sev = "alto" if t_min <= regra.temp_frio_critico else "baixo"
                riscos.append(
                    RiscoClimatico(
                        lote_id=lote_id,
                        lote_nome=lote.nome,
                        propriedade_nome=prop_nome,
                        cultura=cult_nome,
                        tipo="TEMPERATURA_ABAIXO_IDEAL",
                        severidade=sev,
                        indicador_observado=f"Mínima registrada de {t_min:.1f}°C (ideal >= {lim_t_min:.1f}°C)",
                        descricao=f"Temperatura abaixo da faixa recomendada no lote {lote.nome}.",
                        fonte_regra=regra.fonte_referencia,
                    )
                )

            # 3. Estresse hídrico / baixa umidade do ar
            if u_min <= regra.umid_estresse_hidrico_max or u_min < lim_u_min:
                sev = "alto" if u_min <= regra.umid_estresse_hidrico_max else "medio"
                riscos.append(
                    RiscoClimatico(
                        lote_id=lote_id,
                        lote_nome=lote.nome,
                        propriedade_nome=prop_nome,
                        cultura=cult_nome,
                        tipo="ESTRESSE_HIDRICO",
                        severidade=sev,
                        indicador_observado=f"Umidade mínima de {u_min:.1f}% (ideal >= {lim_u_min:.1f}%)",
                        descricao=(
                            f"Umidade relativa baixa no lote {lote.nome} ({u_min:.1f}%). "
                            "Atenção ao manejo de irrigação e risco de oídio em período seco."
                        ),
                        fonte_regra=regra.fonte_referencia,
                    )
                )

            # 4. Risco fúngico (antracnose em manga / míldio em uva)
            fungo_cond = grupo[
                (grupo["umidade"] >= regra.umid_risco_fungo_min)
                & (grupo["temperatura"] >= regra.umid_fungo_temp_min)
                & (grupo["temperatura"] <= regra.umid_fungo_temp_max)
            ]
            if not fungo_cond.empty or u_max > lim_u_max:
                sev = "alto" if len(fungo_cond) >= 2 else "medio"
                doenca = "Antracnose" if regra.chave == "manga" else ("Míldio" if regra.chave == "uva" else "Doenças fúngicas")
                riscos.append(
                    RiscoClimatico(
                        lote_id=lote_id,
                        lote_nome=lote.nome,
                        propriedade_nome=prop_nome,
                        cultura=cult_nome,
                        tipo="RISCO_FUNGICO",
                        severidade=sev,
                        indicador_observado=(
                            f"Umidade máxima de {u_max:.1f}% com {len(fungo_cond)} leitura(s) "
                            f"na janela favorável a fungos ({regra.umid_fungo_temp_min:.0f}–{regra.umid_fungo_temp_max:.0f}°C)"
                        ),
                        descricao=f"Condição propícia para {doenca} no lote {lote.nome}; recomenda-se inspeção fitossanitária.",
                        fonte_regra=regra.fonte_referencia,
                    )
                )

            # 5. Amplitude térmica diária brusca
            diario = grupo.groupby("dia_local")["temperatura"].agg(["min", "max"])
            if not diario.empty:
                amp_max = float((diario["max"] - diario["min"]).max())
                if amp_max >= regra.amplitude_diaria_alerta:
                    riscos.append(
                        RiscoClimatico(
                            lote_id=lote_id,
                            lote_nome=lote.nome,
                            propriedade_nome=prop_nome,
                            cultura=cult_nome,
                            tipo="AMPLITUDE_TERMICA_ELEVADA",
                            severidade="medio",
                            indicador_observado=f"Amplitude diária máxima de {amp_max:.1f}°C (limiar {regra.amplitude_diaria_alerta:.1f}°C)",
                            descricao=f"Oscilação térmica acentuada no mesmo dia no lote {lote.nome}.",
                            fonte_regra=regra.fonte_referencia,
                        )
                    )

        # 6. Risco de chuva prevista na região (tabela clima_regioes)
        previsoes = dados.clima_por_propriedade.get(lote.propriedade_id, [])
        chuvas_altas = [
            p
            for p in previsoes
            if (p.precipitacao_mm is not None and p.precipitacao_mm >= regra.chuva_risco_colheita_mm)
            or p.chance_chuva_percentual >= 65.0
        ]
        if chuvas_altas:
            maior_chuva = max((p.precipitacao_mm or 0.0) for p in chuvas_altas)
            maior_chance = max(p.chance_chuva_percentual for p in chuvas_altas)
            riscos.append(
                RiscoClimatico(
                    lote_id=lote_id,
                    lote_nome=lote.nome,
                    propriedade_nome=prop_nome,
                    cultura=cult_nome,
                    tipo="CHUVA_PREVISTA_REGIAO",
                    severidade="medio" if maior_chuva < regra.chuva_risco_colheita_mm * 2 else "alto",
                    indicador_observado=f"Previsão com até {maior_chance:.0f}% de chance e {maior_chuva:.1f} mm",
                    descricao=(
                        f"Previsão regional indica chuva para {prop_nome}; pode afetar janela de colheita "
                        "e aumentar umidade superficial dos frutos."
                    ),
                    fonte_regra=regra.fonte_referencia,
                )
            )

    return riscos


def analisar_clima(
    df: pd.DataFrame,
    dados: DadosIngeridos,
    limpeza: ResultadoLimpeza,
    config: ConfiguracaoIA,
) -> AnaliseClimaticaResponse:
    """Calcula estatísticas exploratórias, série temporal, comparações e períodos atípicos."""
    if df.empty:
        periodo = {
            "inicio": dados.requisicao.filtros.data_inicio,
            "fim": dados.requisicao.filtros.data_fim,
            "dias_com_leitura": 0,
            "total_leituras": 0,
            "fuso_horario": config.fuso_horario,
        }
        return AnaliseClimaticaResponse(
            periodo_analisado=periodo,
            temperatura=EstatisticaVariavel(),
            umidade=EstatisticaVariavel(),
            serie_diaria=[],
            comparativo_propriedades=[],
            comparativo_lotes=[],
            periodos_atipicos=[],
            riscos_identificados=_identificar_riscos_lote(df, dados, limpeza, config),
        )

    temp_stats = _estatisticas_serie(df["temperatura"])
    umid_stats = _estatisticas_serie(df["umidade"])

    # Série diária
    agrupado = (
        df.groupby("dia_local", sort=True)
        .agg(
            temperatura_media=("temperatura", "mean"),
            temperatura_min=("temperatura", "min"),
            temperatura_max=("temperatura", "max"),
            umidade_media=("umidade", "mean"),
            umidade_min=("umidade", "min"),
            umidade_max=("umidade", "max"),
            leituras=("temperatura", "count"),
        )
        .reset_index()
    )
    agrupado["amplitude_termica"] = agrupado["temperatura_max"] - agrupado["temperatura_min"]

    # Detecção estatística de dias atípicos (IQR / z-score quando há amostra >= 4 dias + extremos absolutos)
    t_medias = agrupado["temperatura_media"].to_numpy(dtype=float)
    u_medias = agrupado["umidade_media"].to_numpy(dtype=float)
    t_std = float(np.std(t_medias, ddof=1)) if len(t_medias) >= 4 else 0.0
    u_std = float(np.std(u_medias, ddof=1)) if len(u_medias) >= 4 else 0.0
    t_mean_global = float(np.mean(t_medias))
    u_mean_global = float(np.mean(u_medias))

    q1_t, q3_t = np.percentile(t_medias, [25, 75]) if len(t_medias) >= 4 else (0.0, 0.0)
    iqr_t = q3_t - q1_t

    serie_diaria: list[PontoSerieDiaria] = []
    periodos_atipicos: list[PontoSerieDiaria] = []

    for _, row in agrupado.iterrows():
        motivos: list[str] = []
        t_med = float(row["temperatura_media"])
        u_med = float(row["umidade_media"])
        amp = float(row["amplitude_termica"])

        if t_std > 0.1 and abs(t_med - t_mean_global) / t_std >= 1.8:
            motivos.append(f"Desvio estatístico na temperatura média ({t_med:.1f}°C vs média global {t_mean_global:.1f}°C)")
        if iqr_t > 0 and (t_med < q1_t - 1.5 * iqr_t or t_med > q3_t + 1.5 * iqr_t):
            motivos.append("Outlier térmico pelo critério IQR (1,5×AIQ)")
        if u_std > 0.5 and abs(u_med - u_mean_global) / u_std >= 1.8:
            motivos.append(f"Desvio estatístico na umidade média ({u_med:.1f}% vs média global {u_mean_global:.1f}%)")
        if amp >= 14.0:
            motivos.append(f"Amplitude térmica diária elevada ({amp:.1f}°C)")
        if float(row["temperatura_max"]) >= 38.0 or float(row["umidade_min"]) <= 25.0:
            motivos.append("Pico climático extremo registrado no dia")

        # Remove duplicatas mantendo ordem
        motivos_unicos = list(dict.fromkeys(motivos))
        ponto = PontoSerieDiaria(
            dia=str(row["dia_local"]),
            temperatura_media=round(t_med, 2),
            temperatura_min=round(float(row["temperatura_min"]), 2),
            temperatura_max=round(float(row["temperatura_max"]), 2),
            umidade_media=round(u_med, 2),
            umidade_min=round(float(row["umidade_min"]), 2),
            umidade_max=round(float(row["umidade_max"]), 2),
            amplitude_termica=round(amp, 2),
            leituras=int(row["leituras"]),
            atipico=bool(motivos_unicos),
            motivos_atipicos=motivos_unicos,
        )
        serie_diaria.append(ponto)
        if ponto.atipico:
            periodos_atipicos.append(ponto)

    periodo_info = {
        "inicio": str(df["data_hora"].min().isoformat()),
        "fim": str(df["data_hora"].max().isoformat()),
        "dias_com_leitura": int(df["dia_local"].nunique()),
        "total_leituras": int(len(df)),
        "fuso_horario": config.fuso_horario,
    }

    return AnaliseClimaticaResponse(
        periodo_analisado=periodo_info,
        temperatura=temp_stats,
        umidade=umid_stats,
        pct_dentro_faixa_temp=round(float(df["dentro_faixa_temp"].mean() * 100.0), 1),
        pct_dentro_faixa_umid=round(float(df["dentro_faixa_umid"].mean() * 100.0), 1),
        pct_conforto_geral=round(float(df["dentro_faixa_geral"].mean() * 100.0), 1),
        serie_diaria=serie_diaria,
        comparativo_propriedades=_comparar_entidade(df, "propriedade_id", "propriedade_nome"),
        comparativo_lotes=_comparar_entidade(df, "lote_id", "lote_nome", contexto_col="cultura_nome"),
        periodos_atipicos=periodos_atipicos,
        riscos_identificados=_identificar_riscos_lote(df, dados, limpeza, config),
    )
