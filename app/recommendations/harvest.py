"""Motor interpretável de recomendação climática e fenológica de colheita."""

from __future__ import annotations

from datetime import date, timedelta
import pandas as pd

from app.config import ConfiguracaoIA
from app.pipeline.cleaning import ResultadoLimpeza
from app.pipeline.ingestion import DadosIngeridos
from app.schemas import AnaliseClimaticaResponse, RecomendacaoColheitaResponse


AVISO_MATURACAO_OBRIGATORIO = (
    "Esta é uma recomendação climática e fenológica auxiliar baseada em ciclo médio, temperatura e umidade. "
    "Não determina a maturação fisiológica real dos frutos (que exige medição agronômica de °Brix, firmeza, "
    "coloração ou matéria seca em campo)."
)


def _resolver_cultura(lote, dados: DadosIngeridos):
    if lote.cultura_id is not None and lote.cultura_id in dados.culturas_por_id:
        return dados.culturas_por_id[lote.cultura_id]
    if lote.cultura:
        return dados.culturas_por_nome.get(lote.cultura.strip().lower())
    return None


def gerar_recomendacoes_colheita(
    df: pd.DataFrame,
    dados: DadosIngeridos,
    limpeza: ResultadoLimpeza,
    analise_clima: AnaliseClimaticaResponse,
    config: ConfiguracaoIA,
) -> list[RecomendacaoColheitaResponse]:
    """Gera recomendações interpretáveis de colheita por lote respeitando qualidade dos dados."""
    hoje = dados.data_referencia.date()
    recomendacoes: list[RecomendacaoColheitaResponse] = []

    riscos_por_lote: dict[int, list] = {}
    for risco in analise_clima.riscos_identificados:
        if risco.lote_id is not None:
            riscos_por_lote.setdefault(risco.lote_id, []).append(risco)

    for lote_id in sorted(limpeza.lotes_filtrados_ids):
        lote = dados.lotes_por_id[lote_id]
        prop = dados.propriedades_por_id.get(lote.propriedade_id)
        prop_nome = prop.nome if prop else lote.propriedade
        cult = _resolver_cultura(lote, dados)
        cult_nome = cult.nome if cult else (lote.cultura or "Cultura não definida")
        regra = config.obter_regra_cultura(cult_nome)

        limitacoes: list[str] = []
        if lote.maturacao_brix is None:
            limitacoes.append(AVISO_MATURACAO_OBRIGATORIO)

        grupo = df[df["lote_id"] == lote_id] if not df.empty else pd.DataFrame()
        n_leituras = int(len(grupo))

        # Dados recentes (últimas 72h até data_referencia)
        if not grupo.empty:
            corte_72h = dados.data_referencia - timedelta(hours=72)
            recentes = grupo[grupo["data_hora"] >= corte_72h]
            if recentes.empty:
                recentes = grupo.tail(min(len(grupo), 12))
                limitacoes.append("Sem leituras nas últimas 72 h; condições recentes usam as últimas medições disponíveis.")
        else:
            recentes = pd.DataFrame()

        # Datas de plantio e ciclo
        data_plantio_dt: date | None = None
        if lote.data_plantio:
            try:
                data_plantio_dt = date.fromisoformat(lote.data_plantio[:10])
            except ValueError:
                limitacoes.append(f"Data de plantio '{lote.data_plantio}' inválida.")

        ciclo_dias = int(cult.ciclo_medio_dias) if cult else 120
        dias_decorridos = (hoje - data_plantio_dt).days if data_plantio_dt else None
        progresso_pct = round((dias_decorridos / ciclo_dias) * 100.0, 1) if dias_decorridos is not None and ciclo_dias > 0 else None

        previsao_cad = lote.previsao_colheita_cadastrada or lote.data_fim_ciclo
        if not previsao_cad and data_plantio_dt:
            previsao_calc = data_plantio_dt + timedelta(days=ciclo_dias)
            previsao_cad_texto = None
        elif previsao_cad:
            try:
                previsao_calc = date.fromisoformat(previsao_cad[:10])
                previsao_cad_texto = previsao_calc.isoformat()
            except ValueError:
                previsao_calc = (data_plantio_dt + timedelta(days=ciclo_dias)) if data_plantio_dt else None
                previsao_cad_texto = None
                limitacoes.append(f"Previsão de colheita '{previsao_cad}' em formato inválido.")
        else:
            previsao_calc = None
            previsao_cad_texto = None

        if previsao_cad_texto is None:
            limitacoes.append(
                "Não há data de previsão de colheita cadastrada explicitamente no lote; "
                "estimada via data_plantio + ciclo_medio_dias quando disponível."
            )

        # Verifica suficiência de dados
        dados_suficientes = True
        if cult is None or data_plantio_dt is None:
            dados_suficientes = False
            limitacoes.append("Cultura ou data de plantio ausente para estimar o estágio fenológico do lote.")

        if n_leituras == 0:
            dados_suficientes = False
            limitacoes.append("Lote sem leituras climáticas válidas no período analisado.")
        elif n_leituras < regra.min_leituras_recomendacao:
            dados_suficientes = False
            limitacoes.append(
                f"Amostra climática reduzida ({n_leituras} leitura(s); mínimo recomendado: {regra.min_leituras_recomendacao})."
            )

        riscos_lote = riscos_por_lote.get(lote_id, [])
        riscos_altos = [r for r in riscos_lote if r.severidade == "alto"]
        riscos_medios = [r for r in riscos_lote if r.severidade == "medio"]

        # Previsão de chuva nos próximos dias para a propriedade
        previsoes_prop = dados.clima_por_propriedade.get(lote.propriedade_id, [])
        chuva_prev_mm = sum((p.precipitacao_mm or 0.0) for p in previsoes_prop) if previsoes_prop else None
        if not previsoes_prop:
            limitacoes.append("Sem previsão meteorológica regional cadastrada (clima_regioes) para a propriedade.")

        # Cálculo do período recomendado e classificação
        # Prioriza a janela de recomendação já calculada pelo Rails.
        inicio_recomendacao = None
        fim_recomendacao = None

        if lote.data_inicio_recomendacao or lote.data_fim_recomendacao:
            try:
                if not lote.data_inicio_recomendacao or not lote.data_fim_recomendacao:
                    raise ValueError("Janela incompleta.")

                inicio_recomendacao = date.fromisoformat(
                    lote.data_inicio_recomendacao[:10]
                )
                fim_recomendacao = date.fromisoformat(
                    lote.data_fim_recomendacao[:10]
                )

                if fim_recomendacao < inicio_recomendacao:
                    raise ValueError("Data final anterior à inicial.")

            except ValueError:
                inicio_recomendacao = None
                fim_recomendacao = None
                limitacoes.append(
                    "Janela de recomendação recebida do Rails inválida ou incompleta."
                )

        if inicio_recomendacao and fim_recomendacao:
            # Preserva exatamente as datas enviadas pelo Rails.
            inicio_janela = inicio_recomendacao
            fim_janela = fim_recomendacao

            dias_ate_inicio = (inicio_janela - hoje).days

            situacao_janela = (
                "Em janela próxima/atual"
                if dias_ate_inicio <= 14
                else f"Janela prevista em {dias_ate_inicio} dia(s)"
            )

        elif previsao_calc is not None:
            # Fallback: mantém o cálculo anterior quando não há janela válida.
            inicio_janela = max(
                hoje + timedelta(days=1),
                previsao_calc - timedelta(days=5),
            )
            fim_janela = inicio_janela + timedelta(days=7)

            situacao_janela = (
                "Em janela próxima/atual"
                if (previsao_calc - hoje).days <= 14
                else f"Janela prevista em {max((previsao_calc - hoje).days, 0)} dia(s)"
            )

        else:
            inicio_janela = None
            fim_janela = None
            situacao_janela = "Indeterminada (sem data de plantio/previsão)"
        # Score climático interpretável (0-100)
        score: float | None = None
        if not grupo.empty:
            pct_ok_hist = float(grupo["dentro_faixa_geral"].mean() * 100.0)
            pct_ok_rec = float(recentes["dentro_faixa_geral"].mean() * 100.0) if not recentes.empty else pct_ok_hist
            score_base = 0.5 * pct_ok_hist + 0.5 * pct_ok_rec
            penalidade = len(riscos_altos) * 20.0 + len(riscos_medios) * 8.0
            score = round(max(0.0, min(100.0, score_base - penalidade)), 1)

        # Classificação: favoravel, atencao ou desfavoravel
        if not dados_suficientes:
            classificacao = "desfavoravel" if riscos_altos else "atencao"
        elif riscos_altos or (score is not None and score < 55.0):
            classificacao = "desfavoravel"
        elif (
            progresso_pct is not None
            and progresso_pct >= regra.progresso_inicio_janela_pct
            and (score is None or score >= 75.0)
            and not riscos_altos
        ):
            classificacao = "favoravel"
        else:
            classificacao = "atencao"

        indicadores = {
            "dias_decorridos": dias_decorridos,
            "ciclo_medio_dias": ciclo_dias if cult else None,
            "progresso_ciclo_pct": progresso_pct,
            "leituras_validas": n_leituras,
            "leituras_recentes_72h": int(len(recentes)),
            "temperatura_media_c": round(float(grupo["temperatura"].mean()), 2) if not grupo.empty else None,
            "umidade_media_pct": round(float(grupo["umidade"].mean()), 2) if not grupo.empty else None,
            "temperatura_recente_media_c": round(float(recentes["temperatura"].mean()), 2) if not recentes.empty else None,
            "umidade_recente_media_pct": round(float(recentes["umidade"].mean()), 2) if not recentes.empty else None,
            "pct_conforto_historico": round(float(grupo["dentro_faixa_geral"].mean() * 100.0), 1) if not grupo.empty else None,
            "riscos_ativos": [{"tipo": r.tipo, "severidade": r.severidade} for r in riscos_lote],
            "chuva_prevista_acumulada_mm": round(chuva_prev_mm, 1) if chuva_prev_mm is not None else None,
        }

        justificativa = _montar_justificativa_colheita(
            lote_nome=lote.nome,
            cult_nome=cult_nome,
            classificacao=classificacao,
            dados_suficientes=dados_suficientes,
            progresso_pct=progresso_pct,
            dias_decorridos=dias_decorridos,
            ciclo_dias=ciclo_dias,
            indicadores=indicadores,
            riscos_lote=riscos_lote,
        )

        recomendacoes.append(
            RecomendacaoColheitaResponse(
                lote_id=lote.id,
                lote_nome=lote.nome,
                propriedade_nome=prop_nome,
                cultura=cult_nome,
                data_plantio=data_plantio_dt.isoformat() if data_plantio_dt else None,
                previsao_colheita_cadastrada=previsao_cad_texto,
                periodo_recomendado={
                    "data_inicio": inicio_janela.isoformat() if inicio_janela else None,
                    "data_fim": fim_janela.isoformat() if fim_janela else None,
                    "situacao": situacao_janela,
                },
                classificacao=classificacao,
                score_climatico=score,
                determina_maturacao_real=False,
                indicadores_utilizados=indicadores,
                justificativa=justificativa,
                data_analise=dados.data_referencia.isoformat(),
                dados_suficientes=dados_suficientes,
                limitacoes=limitacoes,
                regra_referencia=regra.fonte_referencia,
            )
        )

    return recomendacoes


def _montar_justificativa_colheita(
    *,
    lote_nome: str,
    cult_nome: str,
    classificacao: str,
    dados_suficientes: bool,
    progresso_pct: float | None,
    dias_decorridos: int | None,
    ciclo_dias: int,
    indicadores: dict,
    riscos_lote: list,
) -> str:
    partes: list[str] = []
    if not dados_suficientes:
        partes.append(
            f"Análise incompleta para o lote {lote_nome} ({cult_nome}): dados insuficientes para confirmar janela climática com segurança."
        )
    elif classificacao == "favoravel":
        partes.append(
            f"Condições climáticas auxiliares favoráveis para colheita no lote {lote_nome} ({cult_nome})."
        )
    elif classificacao == "desfavoravel":
        partes.append(
            f"Condições climáticas desfavoráveis ou com risco crítico ativo no lote {lote_nome} ({cult_nome})."
        )
    else:
        partes.append(
            f"Lote {lote_nome} ({cult_nome}) em estado de atenção: acompanhar evolução climática e fenológica."
        )

    if progresso_pct is not None and dias_decorridos is not None:
        partes.append(f"Ciclo estimado em {dias_decorridos} de {ciclo_dias} dias ({progresso_pct:.1f}%).")

    if indicadores["temperatura_media_c"] is not None:
        partes.append(
            f"Média observada de {indicadores['temperatura_media_c']:.1f}°C e "
            f"{indicadores['umidade_media_pct']:.1f}% de umidade ({indicadores['pct_conforto_historico']}% dentro da faixa ideal)."
        )

    if riscos_lote:
        nomes_riscos = ", ".join(f"{r.tipo} ({r.severidade})" for r in riscos_lote[:3])
        partes.append(f"Riscos detectados: {nomes_riscos}.")

    partes.append("Validar maturação real dos frutos em campo antes do corte.")
    return " ".join(partes)
