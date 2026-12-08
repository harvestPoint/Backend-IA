"""Módulo de limpeza, validação e auditoria de descartes de leituras climáticas."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
import math
from typing import Any
from zoneinfo import ZoneInfo

from dateutil import parser as date_parser

from app.config import ConfiguracaoIA
from app.pipeline.ingestion import DadosIngeridos
from app.schemas import FiltrosAnalise, LeituraInput, QualidadeDadosResumo, RegistroDescartado


@dataclass
class LeituraLimpa:
    """Leitura validada, padronizada e enriquecida com vínculos de lote/propriedade/cultura."""

    leitura_id: int | None
    sensor_id: int
    sensor_codigo: str
    lote_id: int
    lote_nome: str
    propriedade_id: int
    propriedade_nome: str
    cultura_id: int | None
    cultura_nome: str
    temperatura: float
    umidade: float
    data_hora: datetime
    evento_climatico_extremo: bool = False
    detalhe_extremo: str | None = None


@dataclass
class ResultadoLimpeza:
    leituras_validas: list[LeituraLimpa] = field(default_factory=list)
    leituras_filtradas: list[LeituraLimpa] = field(default_factory=list)
    lotes_filtrados_ids: set[int] = field(default_factory=set)
    resumo: QualidadeDadosResumo | None = None


def _converter_numero(valor: Any) -> float | None:
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        num = float(valor)
    elif isinstance(valor, str):
        texto = valor.strip().replace(",", ".")
        if not texto:
            return None
        try:
            num = float(texto)
        except ValueError:
            return None
    else:
        return None
    if math.isnan(num) or math.isinf(num):
        return None
    return num


def _padronizar_data_hora(valor: Any, fuso: ZoneInfo) -> datetime | None:
    if not isinstance(valor, str) or not valor.strip():
        return None
    texto = valor.strip()
    try:
        # Formato ISO estrito primeiro; fallback com dateutil para formatos legados (ex.: dd/mm/yyyy HH:MM)
        try:
            dt = datetime.fromisoformat(texto.replace("Z", "+00:00"))
        except ValueError:
            dt = date_parser.parse(texto, dayfirst=True)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=fuso)
        return dt.astimezone(fuso)
    except (ValueError, TypeError, OverflowError):
        return None


def _resolver_sensor(leitura: LeituraInput, dados: DadosIngeridos):
    if leitura.sensor_id is not None and leitura.sensor_id in dados.sensores_por_id:
        return dados.sensores_por_id[leitura.sensor_id]
    if leitura.sensor_codigo:
        return dados.sensores_por_codigo.get(leitura.sensor_codigo.strip().upper())
    return None


def _resolver_cultura_lote(lote, dados: DadosIngeridos):
    if lote.cultura_id is not None and lote.cultura_id in dados.culturas_por_id:
        return dados.culturas_por_id[lote.cultura_id]
    if lote.cultura:
        return dados.culturas_por_nome.get(lote.cultura.strip().lower())
    return None


def _filtrar_lotes(dados: DadosIngeridos, filtros: FiltrosAnalise) -> set[int]:
    ids: set[int] = set()
    for lote_id, lote in dados.lotes_por_id.items():
        if filtros.propriedade_id is not None and lote.propriedade_id != filtros.propriedade_id:
            continue
        if filtros.lote_id is not None and lote.id != filtros.lote_id:
            continue
        if filtros.cultura_id is not None:
            cult = _resolver_cultura_lote(lote, dados)
            if cult is None or cult.id != filtros.cultura_id:
                continue
        ids.add(lote_id)
    return ids


def _resolver_janela_datas(filtros: FiltrosAnalise, data_ref: datetime, fuso: ZoneInfo) -> tuple[datetime | None, datetime | None]:
    dt_ini: datetime | None = None
    dt_fim: datetime | None = None

    if filtros.data_inicio:
        d = date.fromisoformat(filtros.data_inicio[:10])
        dt_ini = datetime(d.year, d.month, d.day, 0, 0, 0, tzinfo=fuso)
    elif filtros.dias is not None and filtros.dias > 0:
        inicio_data = (data_ref - timedelta(days=filtros.dias - 1)).date()
        dt_ini = datetime(inicio_data.year, inicio_data.month, inicio_data.day, 0, 0, 0, tzinfo=fuso)

    if filtros.data_fim:
        d = date.fromisoformat(filtros.data_fim[:10])
        dt_fim = datetime(d.year, d.month, d.day, 23, 59, 59, tzinfo=fuso)

    return dt_ini, dt_fim


def limpar_e_validar_leituras(dados: DadosIngeridos, config: ConfiguracaoIA) -> ResultadoLimpeza:
    """Executa limpeza, validação física/agronômica, deduplicação e filtragem com log de descartes."""
    fuso = ZoneInfo(config.fuso_horario)
    lim = config.limites_sensor
    leituras_raw = dados.requisicao.leituras

    descartados: list[RegistroDescartado] = []
    categorias_counter: Counter[str] = Counter()
    alertas_qualidade: list[str] = []

    def registrar_descarte(idx: int, l: LeituraInput, categoria: str, motivo: str) -> None:
        categorias_counter[categoria] += 1
        descartados.append(
            RegistroDescartado(
                indice=idx,
                leitura_id=l.id,
                sensor_id=l.sensor_id,
                categoria=categoria,
                motivo=motivo,
                temperatura_original=l.temperatura,
                umidade_original=l.umidade,
                data_hora_original=l.data_hora,
            )
        )

    candidatas: list[LeituraLimpa] = []
    vistos_chave: set[tuple[int, str]] = set()
    limite_futuro = dados.data_referencia + timedelta(minutes=lim.tolerancia_futuro_minutos)

    for idx, l in enumerate(leituras_raw):
        temp = _converter_numero(l.temperatura)
        umid = _converter_numero(l.umidade)
        if temp is None or umid is None:
            registrar_descarte(idx, l, "valor_nulo_ou_invalido", "Temperatura ou umidade ausente ou não numérica.")
            continue

        dt = _padronizar_data_hora(l.data_hora, fuso)
        if dt is None:
            registrar_descarte(idx, l, "data_invalida", "Data/horário ausente ou em formato irreconhecível.")
            continue

        if dt > limite_futuro:
            registrar_descarte(
                idx,
                l,
                "data_futura",
                f"Leitura com timestamp no futuro ({dt.isoformat()}) além da tolerância de {lim.tolerancia_futuro_minutos} min.",
            )
            continue

        sensor = _resolver_sensor(l, dados)
        if sensor is None:
            registrar_descarte(idx, l, "sensor_nao_cadastrado", "Sensor informado não encontrado no cadastro.")
            continue

        if sensor.lote_id is None or sensor.lote_id not in dados.lotes_por_id:
            registrar_descarte(idx, l, "inconsistencia_sensor_lote", "Sensor sem lote válido vinculado.")
            continue

        if l.lote_id is not None and l.lote_id != sensor.lote_id:
            registrar_descarte(
                idx,
                l,
                "inconsistencia_sensor_lote",
                f"Conflito de vínculo: leitura aponta lote_id={l.lote_id}, mas sensor pertence ao lote_id={sensor.lote_id}.",
            )
            continue

        lote = dados.lotes_por_id[sensor.lote_id]
        prop = dados.propriedades_por_id.get(lote.propriedade_id)
        if prop is None:
            registrar_descarte(
                idx,
                l,
                "inconsistencia_lote_propriedade",
                f"Lote {lote.id} referencia propriedade_id={lote.propriedade_id} inexistente.",
            )
            continue

        # Limites físicos do hardware DHT22 (-40..80 °C, 0..100 %)
        if not (lim.temperatura_min <= temp <= lim.temperatura_max):
            registrar_descarte(
                idx,
                l,
                "fora_faixa_fisica_sensor",
                f"Temperatura {temp}°C fora da faixa física do DHT22 ({lim.temperatura_min} a {lim.temperatura_max}°C).",
            )
            continue

        if not (lim.umidade_min <= umid <= lim.umidade_max):
            registrar_descarte(
                idx,
                l,
                "fora_faixa_fisica_sensor",
                f"Umidade {umid}% fora da faixa física do DHT22 ({lim.umidade_min} a {lim.umidade_max}%).",
            )
            continue

        # Extremos fisicamente possíveis no DHT22, porém implausíveis ao ar livre no semiárido (provável erro de medição)
        if not (lim.temp_plausivel_min <= temp <= lim.temp_plausivel_max):
            registrar_descarte(
                idx,
                l,
                "extremo_implausivel_medicao",
                f"Temperatura {temp}°C fisicamente no range do DHT22, mas implausível para o Vale do São Francisco "
                f"({lim.temp_plausivel_min} a {lim.temp_plausivel_max}°C); tratada como provável erro de medição.",
            )
            continue

        chave_dup = (sensor.id, dt.isoformat(timespec="seconds"))
        if chave_dup in vistos_chave:
            registrar_descarte(
                idx,
                l,
                "duplicidade_timestamp",
                f"Leitura duplicada para sensor_id={sensor.id} em {dt.isoformat(timespec='seconds')}.",
            )
            continue
        vistos_chave.add(chave_dup)

        cult = _resolver_cultura_lote(lote, dados)
        extremo_climatico = False
        detalhe_extremo = None
        if cult is not None:
            fora_t = temp > cult.temperatura_max or temp < cult.temperatura_min
            fora_u = umid > cult.umidade_max or umid < cult.umidade_min
            if fora_t or fora_u:
                extremo_climatico = True
                partes = []
                if fora_t:
                    partes.append(f"temp {temp:.1f}°C fora da faixa ({cult.temperatura_min:.1f}–{cult.temperatura_max:.1f}°C)")
                if fora_u:
                    partes.append(f"umid {umid:.1f}% fora da faixa ({cult.umidade_min:.1f}–{cult.umidade_max:.1f}%)")
                detalhe_extremo = "; ".join(partes)
        elif temp >= 38.0 or temp <= 14.0 or umid <= 25.0 or umid >= 90.0:
            extremo_climatico = True
            detalhe_extremo = f"condição extrema plausível ({temp:.1f}°C, {umid:.1f}%)"

        candidatas.append(
            LeituraLimpa(
                leitura_id=l.id,
                sensor_id=sensor.id,
                sensor_codigo=sensor.codigo,
                lote_id=lote.id,
                lote_nome=lote.nome,
                propriedade_id=prop.id,
                propriedade_nome=prop.nome,
                cultura_id=cult.id if cult else None,
                cultura_nome=cult.nome if cult else (lote.cultura or "Não definida"),
                temperatura=round(temp, 2),
                umidade=round(umid, 2),
                data_hora=dt,
                evento_climatico_extremo=extremo_climatico,
                detalhe_extremo=detalhe_extremo,
            )
        )

    # Verifica saltos abruptos (erro transitório de sensor) e sensor travado por série temporal de cada sensor
    por_sensor: dict[int, list[LeituraLimpa]] = {}
    for item in candidatas:
        por_sensor.setdefault(item.sensor_id, []).append(item)

    validas: list[LeituraLimpa] = []
    for sensor_id, serie in por_sensor.items():
        serie.sort(key=lambda x: x.data_hora)
        aceitas_sensor: list[LeituraLimpa] = []
        iguais_seguidas = 1

        for pos, atual in enumerate(serie):
            if aceitas_sensor:
                ant = aceitas_sensor[-1]
                dt_min = (atual.data_hora - ant.data_hora).total_seconds() / 60.0
                delta_t = abs(atual.temperatura - ant.temperatura)
                delta_u = abs(atual.umidade - ant.umidade)
                if 0 < dt_min <= lim.janela_salto_minutos and (
                    delta_t > lim.salto_max_temp_c or delta_u > lim.salto_max_umid_pct
                ):
                    categorias_counter["salto_abrupto_erro_sensor"] += 1
                    descartados.append(
                        RegistroDescartado(
                            indice=pos,
                            leitura_id=atual.leitura_id,
                            sensor_id=sensor_id,
                            categoria="salto_abrupto_erro_sensor",
                            motivo=(
                                f"Variação abrupta em {dt_min:.1f} min (ΔT={delta_t:.1f}°C, ΔU={delta_u:.1f}%): "
                                "provável falha momentânea de leitura e não evento climático gradual."
                            ),
                            temperatura_original=atual.temperatura,
                            umidade_original=atual.umidade,
                            data_hora_original=atual.data_hora.isoformat(),
                        )
                    )
                    continue

                if atual.temperatura == ant.temperatura and atual.umidade == ant.umidade:
                    iguais_seguidas += 1
                else:
                    iguais_seguidas = 1

            aceitas_sensor.append(atual)

        if iguais_seguidas >= lim.leituras_iguais_travado:
            cod = serie[0].sensor_codigo
            alertas_qualidade.append(
                f"Sensor {cod} apresentou {iguais_seguidas} leituras consecutivas idênticas "
                "(possível sensor travado; leituras mantidas com ressalva)."
            )

        validas.extend(aceitas_sensor)

    validas.sort(key=lambda x: x.data_hora)

    # Aplica filtros de propriedade, cultura, lote e período
    filtros = dados.requisicao.filtros
    lotes_filtrados_ids = _filtrar_lotes(dados, filtros)
    dt_ini, dt_fim = _resolver_janela_datas(filtros, dados.data_referencia, fuso)

    filtradas = [
        item
        for item in validas
        if item.lote_id in lotes_filtrados_ids
        and (dt_ini is None or item.data_hora >= dt_ini)
        and (dt_fim is None or item.data_hora <= dt_fim)
    ]

    total_bruto = len(leituras_raw)
    total_validas = len(validas)
    total_desc = len(descartados)
    taxa = round((total_validas / total_bruto) * 100.0, 2) if total_bruto > 0 else 100.0
    extremos_preservados = sum(1 for item in filtradas if item.evento_climatico_extremo)

    if total_desc > 0:
        alertas_qualidade.append(
            f"{total_desc} leitura(s) descartada(s) na limpeza de qualidade (aproveitamento {taxa:.1f}%)."
        )
    if extremos_preservados > 0:
        alertas_qualidade.append(
            f"{extremos_preservados} leitura(s) com valores extremos plausíveis foram preservadas para análise de risco."
        )

    resumo = QualidadeDadosResumo(
        origem_dados=dados.requisicao.origem_dados,
        dados_sinteticos=dados.requisicao.origem_dados == "sintetico_demonstracao",
        total_leituras_recebidas=total_bruto,
        total_leituras_validas=total_validas,
        total_leituras_filtradas=len(filtradas),
        total_leituras_descartadas=total_desc,
        taxa_aproveitamento_pct=taxa,
        eventos_extremos_preservados=extremos_preservados,
        descartes_por_categoria=dict(categorias_counter),
        alertas_qualidade=alertas_qualidade,
        registros_descartados=descartados[:100],
        limitacoes_estrutura=dados.limitacoes_estrutura,
    )

    return ResultadoLimpeza(
        leituras_validas=validas,
        leituras_filtradas=filtradas,
        lotes_filtrados_ids=lotes_filtrados_ids,
        resumo=resumo,
    )
