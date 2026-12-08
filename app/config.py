"""Configurações e regras agronômicas configuráveis do HarvestPoint IA."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class LimitesSensorDHT22:
    """Faixas físicas do sensor DHT22 (espelha LeituraSensor do Rails)."""

    temperatura_min: float = -40.0
    temperatura_max: float = 80.0
    umidade_min: float = 0.0
    umidade_max: float = 100.0
    # Faixa plausível ao ar livre no Vale do São Francisco para separar erro de sensor de extremo climático
    temp_plausivel_min: float = 5.0
    temp_plausivel_max: float = 50.0
    # Saltos abruptos em janela curta indicam provável falha elétrica ou ruído de leitura
    salto_max_temp_c: float = 15.0
    salto_max_umid_pct: float = 45.0
    janela_salto_minutos: int = 30
    leituras_iguais_travado: int = 6
    tolerancia_futuro_minutos: int = 10


@dataclass(frozen=True)
class RegraCultura:
    """Regras agronômicas e experimentais configuráveis por espécie."""

    chave: str
    nome_exibicao: str
    temp_otima_min: float
    temp_otima_max: float
    umid_otima_min: float
    umid_otima_max: float
    temp_estresse_critico: float
    temp_frio_critico: float
    umid_risco_fungo_min: float
    umid_fungo_temp_min: float
    umid_fungo_temp_max: float
    umid_estresse_hidrico_max: float
    amplitude_diaria_alerta: float
    chuva_risco_colheita_mm: float
    progresso_inicio_janela_pct: float
    min_leituras_recomendacao: int
    fonte_referencia: str
    carater_experimental: bool = True


REGRAS_CULTURAS_PADRAO: dict[str, dict[str, Any]] = {
    "manga": {
        "nome_exibicao": "Manga (Mangifera indica)",
        "temp_otima_min": 24.0,
        "temp_otima_max": 30.0,
        "umid_otima_min": 40.0,
        "umid_otima_max": 70.0,
        "temp_estresse_critico": 38.0,
        "temp_frio_critico": 15.0,
        "umid_risco_fungo_min": 75.0,
        "umid_fungo_temp_min": 22.0,
        "umid_fungo_temp_max": 32.0,
        "umid_estresse_hidrico_max": 35.0,
        "amplitude_diaria_alerta": 14.0,
        "chuva_risco_colheita_mm": 10.0,
        "progresso_inicio_janela_pct": 75.0,
        "min_leituras_recomendacao": 6,
        "fonte_referencia": (
            "Embrapa Semiárido - Cultivo da Mangueira (2004); guias do sistema (fenologia.ts); "
            "limiares de estresse e janela percentual têm caráter auxiliar/experimental."
        ),
        "carater_experimental": True,
    },
    "uva": {
        "nome_exibicao": "Uva (Vitis vinifera)",
        "temp_otima_min": 20.0,
        "temp_otima_max": 30.0,
        "umid_otima_min": 45.0,
        "umid_otima_max": 65.0,
        "temp_estresse_critico": 35.0,
        "temp_frio_critico": 12.0,
        "umid_risco_fungo_min": 70.0,
        "umid_fungo_temp_min": 18.0,
        "umid_fungo_temp_max": 28.0,
        "umid_estresse_hidrico_max": 38.0,
        "amplitude_diaria_alerta": 13.0,
        "chuva_risco_colheita_mm": 5.0,
        "progresso_inicio_janela_pct": 75.0,
        "min_leituras_recomendacao": 6,
        "fonte_referencia": (
            "Embrapa Semiárido - Cultivo da Videira; Rev. Bras. Frutic. (2003); "
            "limiares de míldio, queima de bagas e janela percentual têm caráter auxiliar/experimental."
        ),
        "carater_experimental": True,
    },
    "generica": {
        "nome_exibicao": "Cultura Genérica (parâmetros cadastrados)",
        "temp_otima_min": 20.0,
        "temp_otima_max": 32.0,
        "umid_otima_min": 40.0,
        "umid_otima_max": 75.0,
        "temp_estresse_critico": 38.0,
        "temp_frio_critico": 12.0,
        "umid_risco_fungo_min": 80.0,
        "umid_fungo_temp_min": 18.0,
        "umid_fungo_temp_max": 32.0,
        "umid_estresse_hidrico_max": 35.0,
        "amplitude_diaria_alerta": 15.0,
        "chuva_risco_colheita_mm": 10.0,
        "progresso_inicio_janela_pct": 75.0,
        "min_leituras_recomendacao": 6,
        "fonte_referencia": (
            "Parâmetros operacionais padrão combinados com limites da tabela culturas; "
            "caráter experimental até calibração específica da espécie."
        ),
        "carater_experimental": True,
    },
}


@dataclass
class ConfiguracaoIA:
    """Configuração central carregada a partir de variáveis de ambiente."""

    fuso_horario: str = field(
        default_factory=lambda: os.getenv("HARVESTPOINT_IA_TIMEZONE", "America/Recife")
    )
    backend_ia_token: str = field(
        default_factory=lambda: os.getenv("BACKEND_IA_TOKEN", "")
    )
    limites_sensor: LimitesSensorDHT22 = field(default_factory=LimitesSensorDHT22)
    regras_culturas: dict[str, RegraCultura] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.regras_culturas:
            self.regras_culturas = self._carregar_regras()

    def _carregar_regras(self) -> dict[str, RegraCultura]:
        dados = {k: dict(v) for k, v in REGRAS_CULTURAS_PADRAO.items()}
        bruto = os.getenv("HARVESTPOINT_IA_REGRAS_JSON", "").strip()
        if bruto:
            override = json.loads(bruto)
            for chave, vals in override.items():
                base = dict(dados.get(chave.lower(), dados["generica"]))
                base.update(vals)
                dados[chave.lower()] = base
        return {
            chave: RegraCultura(chave=chave, **cfg)
            for chave, cfg in dados.items()
        }

    def obter_regra_cultura(self, nome_cultura: str | None) -> RegraCultura:
        """Resolve a regra configurável pela espécie (Manga, Uva ou fallback genérico)."""
        nome = (nome_cultura or "").strip().lower()
        if "manga" in nome:
            return self.regras_culturas["manga"]
        if "uva" in nome:
            return self.regras_culturas["uva"]
        return self.regras_culturas["generica"]
