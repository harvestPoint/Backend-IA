"""
Modelos de validação de dados Pydantic para a API REST da HarvestPoint AI.
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class PlanejamentoRequest(BaseModel):
    area_hectares: float = Field(..., gt=0, description="Área total disponível na propriedade em hectares (ex: 15.0)")
    investimento_inicial: float = Field(..., gt=0, description="Capital financeiro inicial disponível em R$ (ex: 120000.0)")
    culturas_desejadas: List[str] = Field(..., min_length=1, description="Lista de culturas pretendidas (ex: ['Uva de Mesa', 'Manga'])")
    tipo_irrigacao: Optional[str] = Field("Gotejamento", description="Tipo de irrigação planejada (ex: Gotejamento, Microaspersão)")
    regiao: Optional[str] = Field("Vale do São Francisco", description="Polo produtor agrícola")

    class Config:
        json_schema_extra = {
            "example": {
                "area_hectares": 15.0,
                "investimento_inicial": 120000.0,
                "culturas_desejadas": ["Uva de Mesa", "Manga"],
                "tipo_irrigacao": "Gotejamento",
                "regiao": "Vale do São Francisco (Petrolina/Juazeiro)"
            }
        }


class LoteZoneamento(BaseModel):
    lote: str
    area_ha: float
    cultura: str
    detalhes: str
    espacamento: str
    sistema: str
    irrigacao: str
    sensores_iot: int
    recomendacao_sensores: str


class PlanejamentoResponse(BaseModel):
    sucesso: bool
    nome_ia: str
    entrada: Dict[str, Any]
    diagnostico_exibicao: str
    camada_1_regressao: Dict[str, Any]
    camada_2_classificacao: Dict[str, Any]
    camada_3_zoneamento: Dict[str, Any]
