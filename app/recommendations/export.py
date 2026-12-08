"""Motor interpretável de recomendação de exportação combinando produção, clima, mercado e logística."""

from __future__ import annotations

from datetime import date

from app.pipeline.cleaning import ResultadoLimpeza
from app.pipeline.ingestion import DadosIngeridos
from app.recommendations.harvest import _resolver_cultura
from app.schemas import (
    ExportacaoComexInput,
    LogisticaComexInput,
    RecomendacaoColheitaResponse,
    RecomendacaoExportacaoResponse,
)

MESES_PT = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]


def _casar_comex_exportacao(cultura_nome: str, lista: list[ExportacaoComexInput]) -> ExportacaoComexInput | None:
    nome = cultura_nome.lower()
    for item in lista:
        if item.erro:
            continue
        if item.produto.lower() in nome or nome in item.produto.lower():
            return item
    return None


def _casar_comex_logistica(cultura_nome: str, lista: list[LogisticaComexInput]) -> LogisticaComexInput | None:
    nome = cultura_nome.lower()
    for item in lista:
        if item.erro:
            continue
        if item.produto.lower() in nome or nome in item.produto.lower():
            return item
    return None


def _meses_janela(data_inicio: str | None, data_fim: str | None) -> list[int]:
    if not data_inicio or not data_fim:
        return []
    try:
        d0 = date.fromisoformat(data_inicio[:10])
        d1 = date.fromisoformat(data_fim[:10])
    except ValueError:
        return []
    meses: list[int] = []
    cur = date(d0.year, d0.month, 1)
    fim_m = date(d1.year, d1.month, 1)
    while cur <= fim_m:
        meses.append(cur.month)
        if cur.month == 12:
            cur = date(cur.year + 1, 1, 1)
        else:
            cur = date(cur.year, cur.month + 1, 1)
    return meses


def gerar_recomendacoes_exportacao(
    dados: DadosIngeridos,
    limpeza: ResultadoLimpeza,
    recs_colheita: list[RecomendacaoColheitaResponse],
) -> list[RecomendacaoExportacaoResponse]:
    """Combina dados produtivos, climáticos, comerciais e logísticos sem inventar dados ausentes."""
    colheita_por_lote = {r.lote_id: r for r in recs_colheita}
    dolar = dados.requisicao.dolar
    taxa_dolar = dolar.venda if (dolar and dolar.venda and not dolar.erro) else None
    custos_cadastrados = dados.requisicao.custos_logisticos

    recomendacoes: list[RecomendacaoExportacaoResponse] = []

    for lote_id in sorted(limpeza.lotes_filtrados_ids):
        lote = dados.lotes_por_id[lote_id]
        prop = dados.propriedades_por_id.get(lote.propriedade_id)
        prop_nome = prop.nome if prop else lote.propriedade
        cult = _resolver_cultura(lote, dados)
        cult_nome = cult.nome if cult else (lote.cultura or "Cultura não definida")
        area_ha = lote.area_ha if lote.area_ha is not None else lote.area

        rec_colheita = colheita_por_lote.get(lote_id)
        janela_ini = rec_colheita.periodo_recomendado.get("data_inicio") if rec_colheita else None
        janela_fim = rec_colheita.periodo_recomendado.get("data_fim") if rec_colheita else None
        previsao_colheita = (
            rec_colheita.previsao_colheita_cadastrada
            or janela_ini
            or lote.data_fim_ciclo
        )

        informacoes_ausentes: list[str] = []
        limitacoes: list[str] = [
            "Estimativas comerciais e logísticas têm caráter analítico auxiliar e não constituem garantia de preço, demanda ou prazo."
        ]

        # 1. Produção disponível
        producao_kg = lote.producao_estimada_kg
        if producao_kg is None:
            informacoes_ausentes.append(
                "Produção estimada disponível (kg/t) não informada no lote (apenas área em hectares)."
            )

        # 2. Preço de referência local (preco_mercados)
        preco_local_dict = None
        if cult is not None:
            precos_cult = dados.precos_por_cultura.get(cult.id, [])
            if precos_cult:
                p = precos_cult[0]
                preco_local_dict = {
                    "preco_medio": p.preco_medio,
                    "moeda": p.moeda,
                    "data_cotacao": p.data_cotacao,
                    "fonte": "preco_mercados (HarvestPoint)",
                }
        if preco_local_dict is None:
            informacoes_ausentes.append("Cotação local na tabela preco_mercados ausente para esta cultura.")

        # 3. Exportação Comex Stat (destinos, preço FOB, meses de pico)
        comex_exp = _casar_comex_exportacao(cult_nome, dados.requisicao.exportacao_comex)
        comex_log = _casar_comex_logistica(cult_nome, dados.requisicao.logistica_comex)

        mercado_destino = None
        destinos_alt: list[dict] = []
        preco_exp_dict = None
        meses_colheita = _meses_janela(janela_ini, janela_fim)
        em_pico = None

        if comex_exp is not None:
            if comex_exp.top_destinos:
                top = comex_exp.top_destinos[0]
                mercado_destino = f"{top.pais} ({top.participacao:.1f}% do volume)"
                destinos_alt = [
                    {
                        "pais": d.pais,
                        "participacao_pct": d.participacao,
                        "kg_12m": d.kg,
                        "fob_usd_12m": d.fob_usd,
                    }
                    for d in comex_exp.top_destinos[:5]
                ]
            else:
                informacoes_ausentes.append("Mercados de destino não retornados pelo Comex Stat.")

            if comex_exp.preco_medio_usd_kg is not None:
                preco_brl = (
                    round(comex_exp.preco_medio_usd_kg * taxa_dolar, 2)
                    if taxa_dolar is not None
                    else None
                )
                preco_exp_dict = {
                    "preco_usd_kg": comex_exp.preco_medio_usd_kg,
                    "preco_brl_kg": preco_brl,
                    "taxa_ptax_venda": taxa_dolar,
                    "fonte": f"Comex Stat ({comex_exp.fonte or 'api'})",
                }
            else:
                informacoes_ausentes.append("Preço médio FOB de exportação (US$/kg) indisponível.")

            if comex_exp.meses_pico and meses_colheita:
                em_pico = any(m in comex_exp.meses_pico for m in meses_colheita)
        else:
            informacoes_ausentes.append(
                f"Dados históricos de exportação (destinos, sazonalidade e FOB) indisponíveis para '{cult_nome}'."
            )

        if preco_local_dict is None and preco_exp_dict is None:
            informacoes_ausentes.append("Nenhum preço de referência (local ou FOB) disponível.")

        # 4. Logística (modal e pontos de saída)
        modal_sugerido = None
        saidas_principais: list[dict] = []
        if comex_log is not None and comex_log.modais:
            # Avalia se há risco climático/pós-colheita que desfavoreça modal longo se houver alternativa aérea
            modal_principal = comex_log.modais[0]
            modal_sugerido = f"{modal_principal.nome} ({modal_principal.participacao:.1f}% dos embarques)"
            saidas_principais = [
                {
                    "local": s.nome,
                    "participacao_pct": s.participacao,
                    "kg": s.kg,
                }
                for s in comex_log.saidas[:4]
            ]
        else:
            informacoes_ausentes.append(
                f"Modalidade de transporte e saídas logísticas indisponíveis para '{cult_nome}'."
            )

        # 5. Custos e prazos (somente se informados; nunca inventados)
        custo_obj = None
        prazo_dias = None
        if custos_cadastrados:
            alvo = next(
                (
                    c
                    for c in custos_cadastrados
                    if c.produto.lower() in cult_nome.lower() or cult_nome.lower() in c.produto.lower()
                ),
                None,
            )
            if alvo:
                if alvo.custo_estimado_brl_kg is not None or alvo.custo_total_estimado_brl is not None:
                    custo_obj = {
                        "custo_brl_kg": alvo.custo_estimado_brl_kg,
                        "custo_total_brl": alvo.custo_total_estimado_brl,
                        "modal": alvo.modal,
                    }
                prazo_dias = alvo.prazo_estimado_dias

        if custo_obj is None:
            informacoes_ausentes.append("Custo logístico estimado (frete/porto/aduana) não cadastrado no sistema.")
        if prazo_dias is None:
            informacoes_ausentes.append("Prazo logístico estimado de trânsito até o destino não cadastrado no sistema.")

        # 6. Compatibilidade entre produção, clima, mercado e logística
        incompleta = len(informacoes_ausentes) > 0
        class_col = rec_colheita.classificacao if rec_colheita else None
        producao_insuficiente = producao_kg is not None and producao_kg < 500.0

        if producao_insuficiente:
            compatibilidade = "desfavoravel"
            limitacoes.append(
                f"Volume estimado baixo ({producao_kg:.0f} kg) pode inviabilizar consolidação de carga para exportação direta."
            )
        elif class_col == "desfavoravel":
            compatibilidade = "desfavoravel"
        elif preco_local_dict is None and preco_exp_dict is None:
            compatibilidade = "incompleta"
        elif mercado_destino is None or modal_sugerido is None:
            compatibilidade = "incompleta"
        elif custo_obj is None or prazo_dias is None or producao_kg is None:
            compatibilidade = "incompleta"
        elif em_pico is True and class_col == "favoravel":
            compatibilidade = "favoravel"
        else:
            compatibilidade = "atencao"

        indicadores_influentes = {
            "classificacao_colheita": class_col,
            "dados_climaticos_suficientes": rec_colheita.dados_suficientes if rec_colheita else False,
            "score_climatico": rec_colheita.score_climatico if rec_colheita else None,
            "meses_colheita": [MESES_PT[m - 1] for m in meses_colheita if 1 <= m <= 12],
            "meses_pico_exportacao": [MESES_PT[m - 1] for m in (comex_exp.meses_pico if comex_exp else []) if 1 <= m <= 12],
            "colheita_coincide_com_pico": em_pico,
            "area_ha": area_ha,
            "producao_estimada_kg": producao_kg,
            "taxa_dolar_venda": taxa_dolar,
        }

        justificativa = _montar_justificativa_exportacao(
            cult_nome=cult_nome,
            lote_nome=lote.nome,
            compatibilidade=compatibilidade,
            incompleta=incompleta,
            mercado_destino=mercado_destino,
            modal_sugerido=modal_sugerido,
            em_pico=em_pico,
            class_col=class_col,
            producao_insuficiente=producao_insuficiente,
            informacoes_ausentes=informacoes_ausentes,
        )

        recomendacoes.append(
            RecomendacaoExportacaoResponse(
                produto_analisado=cult_nome,
                lote_id=lote.id,
                lote_nome=lote.nome,
                propriedade_nome=prop_nome,
                area_ha=area_ha,
                producao_estimada_kg=producao_kg,
                previsao_colheita=previsao_colheita,
                classificacao_colheita=class_col,
                mercado_destino_considerado=mercado_destino,
                destinos_alternativos=destinos_alt,
                preco_referencia_local=preco_local_dict,
                preco_referencia_exportacao=preco_exp_dict,
                modalidade_logistica=modal_sugerido,
                saidas_logisticas_principais=saidas_principais,
                custo_estimado=custo_obj,
                prazo_estimado_dias=prazo_dias,
                compatibilidade=compatibilidade,
                recomendacao_incompleta=incompleta,
                indicadores_influentes=indicadores_influentes,
                justificativa=justificativa,
                data_analise=dados.data_referencia.isoformat(),
                informacoes_ausentes=informacoes_ausentes,
                limitacoes=limitacoes,
            )
        )

    return recomendacoes


def _montar_justificativa_exportacao(
    *,
    cult_nome: str,
    lote_nome: str,
    compatibilidade: str,
    incompleta: bool,
    mercado_destino: str | None,
    modal_sugerido: str | None,
    em_pico: bool | None,
    class_col: str | None,
    producao_insuficiente: bool,
    informacoes_ausentes: list[str],
) -> str:
    partes: list[str] = []
    if producao_insuficiente:
        partes.append(
            f"Exportação desfavorável para {cult_nome} ({lote_nome}) devido ao baixo volume produtivo informado."
        )
    elif compatibilidade == "favoravel":
        partes.append(
            f"Cenário favorável para exportação de {cult_nome} ({lote_nome}), alinhando janela climática favorável e pico de demanda."
        )
    elif compatibilidade == "desfavoravel":
        partes.append(
            f"Cenário desfavorável no momento para {cult_nome} ({lote_nome}) devido às condições climáticas da colheita."
        )
    elif compatibilidade == "incompleta":
        partes.append(
            f"Recomendação de exportação INCOMPLETA para {cult_nome} ({lote_nome}) por ausência de dados produtivos, comerciais ou logísticos."
        )
    else:
        partes.append(
            f"Cenário de atenção para {cult_nome} ({lote_nome}): acompanhar encaixe comercial e janela climática."
        )

    if mercado_destino:
        partes.append(f"Principal destino histórico (Comex Stat): {mercado_destino}.")
    if modal_sugerido:
        partes.append(f"Modal predominante: {modal_sugerido}.")
    if em_pico is True:
        partes.append("A janela prevista coincide com meses de pico de exportação brasileira.")
    elif em_pico is False:
        partes.append("A janela prevista ocorre fora dos meses de maior volume exportado.")
    if class_col:
        partes.append(f"Classificação climática de colheita: {class_col}.")
    if incompleta and informacoes_ausentes:
        partes.append(f"Lacunas registradas ({len(informacoes_ausentes)}): {informacoes_ausentes[0]}")

    return " ".join(partes)
