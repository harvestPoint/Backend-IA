"""Módulo de ingestão e indexação dos dados recebidos do HarvestPoint."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.schemas import (
    AnaliseCompletaRequest,
    ClimaRegiaoInput,
    CulturaInput,
    LoteInput,
    PrecoMercadoInput,
    PropriedadeInput,
    SensorInput,
)


@dataclass
class DadosIngeridos:
    """Estrutura intermediária padronizada após a ingestão."""

    requisicao: AnaliseCompletaRequest
    data_referencia: datetime
    propriedades_por_id: dict[int, PropriedadeInput] = field(default_factory=dict)
    culturas_por_id: dict[int, CulturaInput] = field(default_factory=dict)
    culturas_por_nome: dict[str, CulturaInput] = field(default_factory=dict)
    lotes_por_id: dict[int, LoteInput] = field(default_factory=dict)
    sensores_por_id: dict[int, SensorInput] = field(default_factory=dict)
    sensores_por_codigo: dict[str, SensorInput] = field(default_factory=dict)
    clima_por_propriedade: dict[int, list[ClimaRegiaoInput]] = field(default_factory=dict)
    precos_por_cultura: dict[int, list[PrecoMercadoInput]] = field(default_factory=dict)
    limitacoes_estrutura: list[str] = field(default_factory=list)


def _resolver_data_referencia(valor: str | None, fuso: ZoneInfo) -> datetime:
    if not valor:
        return datetime.now(fuso)
    texto = valor.strip()
    if len(texto) == 10:
        d = date.fromisoformat(texto)
        return datetime(d.year, d.month, d.day, 23, 59, 59, tzinfo=fuso)
    dt = datetime.fromisoformat(texto.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.replace(tzinfo=fuso)
    return dt.astimezone(fuso)


def ingerir_dados(requisicao: AnaliseCompletaRequest, fuso_nome: str = "America/Recife") -> DadosIngeridos:
    """Organiza os registros em dicionários de consulta rápida e identifica lacunas estruturais."""
    fuso = ZoneInfo(fuso_nome)
    data_ref = _resolver_data_referencia(requisicao.data_referencia, fuso)

    props = {p.id: p for p in requisicao.propriedades}
    culturas = {c.id: c for c in requisicao.culturas}
    culturas_nome = {c.nome.strip().lower(): c for c in requisicao.culturas}
    lotes = {l.id: l for l in requisicao.lotes}
    sensores = {s.id: s for s in requisicao.sensores}
    sensores_cod = {s.codigo.strip().upper(): s for s in requisicao.sensores}

    clima_prop: dict[int, list[ClimaRegiaoInput]] = {}
    for c in requisicao.clima_regioes:
        clima_prop.setdefault(c.propriedade_id, []).append(c)

    precos_cult: dict[int, list[PrecoMercadoInput]] = {}
    for pm in requisicao.precos_mercado:
        precos_cult.setdefault(pm.cultura_id, []).append(pm)
    for lista in precos_cult.values():
        lista.sort(key=lambda item: item.data_cotacao, reverse=True)

    limitacoes: list[str] = []
    if requisicao.origem_dados == "sintetico_demonstracao":
        limitacoes.append(
            "Conjunto marcado como SINTÉTICO/DEMONSTRAÇÃO: não representa medições reais de campo."
        )
    if lotes and all(l.producao_estimada_kg is None for l in lotes.values()):
        limitacoes.append(
            "Schema atual de lotes não possui volume/produtividade estimada (kg/t); apenas área (ha) está disponível."
        )
    if lotes and all(l.maturacao_brix is None for l in lotes.values()):
        limitacoes.append(
            "Não há leituras agronômicas de maturação dos frutos (ex.: °Brix, firmeza, matéria seca); "
            "a recomendação de colheita utiliza apenas ciclo fenológico e microclima."
        )
    if not requisicao.custos_logisticos:
        limitacoes.append(
            "Não há tabela de custos de frete ou prazos de trânsito por rota no banco; "
            "a análise de exportação utiliza apenas modais e saídas do Comex Stat."
        )

    return DadosIngeridos(
        requisicao=requisicao,
        data_referencia=data_ref,
        propriedades_por_id=props,
        culturas_por_id=culturas,
        culturas_por_nome=culturas_nome,
        lotes_por_id=lotes,
        sensores_por_id=sensores,
        sensores_por_codigo=sensores_cod,
        clima_por_propriedade=clima_prop,
        precos_por_cultura=precos_cult,
        limitacoes_estrutura=limitacoes,
    )
