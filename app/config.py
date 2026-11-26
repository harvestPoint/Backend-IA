"""Configurações centrais do microsserviço HarvestPoint AgroBusiness AI.

Centraliza diretórios de persistência (`dados/` e `modelos/`), hiperparâmetros
padrão dos modelos Random Forest e o limiar do gatilho de retreinamento contínuo.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ConfiguracaoServico:
    """Parâmetros operacionais do serviço de Machine Learning.

    Attributes:
        dir_dados: Diretório onde o histórico de feedbacks é armazenado.
        dir_modelos: Diretório onde modelos `.joblib` e registro de versões são salvos.
        gatilho_retreino: Quantidade de novos feedbacks necessária para disparar o retreino automático.
        n_arvores_colheita: Número de árvores (`n_estimators`) do RandomForestClassifier de colheita.
        n_arvores_financeiro: Número de árvores dos modelos financeiros (payback e viabilidade).
        n_amostras_base_colheita: Tamanho da base sintética inicial calibrada com dados Embrapa.
        n_amostras_base_financeiro: Tamanho da base sintética financeira (Curva J).
        seed_padrao: Semente aleatória padrão para reprodutibilidade dos experimentos.
        versao_api: Versão semântica exposta na API FastAPI.
    """

    dir_dados: Path = Path("dados")
    dir_modelos: Path = Path("modelos")
    gatilho_retreino: int = 10
    n_arvores_colheita: int = 100
    n_arvores_financeiro: int = 80
    n_amostras_base_colheita: int = 600
    n_amostras_base_financeiro: int = 350
    seed_padrao: int = 42
    versao_api: str = "2.0.0"


def carregar_configuracao() -> ConfiguracaoServico:
    """Carrega a configuração a partir de variáveis de ambiente com fallback seguro.

    Variáveis suportadas:
        - `HARVESTPOINT_DIR_DADOS` (padrão: `dados`)
        - `HARVESTPOINT_DIR_MODELOS` (padrão: `modelos`)
        - `HARVESTPOINT_GATILHO_RETREINO` (padrão: `10`)
        - `HARVESTPOINT_N_ARVORES_COLHEITA` (padrão: `100`)

    Returns:
        Instância imutável de `ConfiguracaoServico`.
    """
    return ConfiguracaoServico(
        dir_dados=Path(os.getenv("HARVESTPOINT_DIR_DADOS", "dados")),
        dir_modelos=Path(os.getenv("HARVESTPOINT_DIR_MODELOS", "modelos")),
        gatilho_retreino=max(1, int(os.getenv("HARVESTPOINT_GATILHO_RETREINO", "10"))),
        n_arvores_colheita=max(10, int(os.getenv("HARVESTPOINT_N_ARVORES_COLHEITA", "100"))),
    )
