"""
Aplicação FastAPI - Backend de Inteligência Artificial para HarvestPoint
HarvestPoint AgroBusiness AI (Planejador Inteligente de Fazendas)
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Dict, Any

from app.schemas import PlanejamentoRequest, PlanejamentoResponse
from app.services.farm_planner import HarvestPointAIEngine
from app.data.embrapa_semiarido import CULTURAS_INFO, CLIMA_VALE_SAO_FRANCISCO

app = FastAPI(
    title="HarvestPoint AgroBusiness AI",
    description="API de Machine Learning em Camadas para Diagnóstico Econômico, Payback e Zoneamento Agrícola",
    version="1.0.0"
)

# Habilitar CORS para permitir conexão com frontend Web ou Mobile (React, Vue, Flutter, etc.)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

engine = HarvestPointAIEngine()


@app.on_event("startup")
def startup_event():
    # Pré-carregar e treinar os modelos em memória
    engine.warm_up()


@app.get("/")
def root():
    return {
        "status": "online",
        "servico": "HarvestPoint AgroBusiness AI",
        "versao": "1.0.0",
        "docs": "/docs",
        "exemplo_endpoint": "/api/v1/exemplo-real"
    }


@app.get("/health")
def health():
    return {"status": "healthy", "modelos_carregados": engine._inicializado}


@app.get("/api/v1/culturas")
def listar_culturas():
    """Retorna os dados técnicos e agronômicos das culturas calibradas pela Embrapa Semiárido."""
    return {
        "regiao": CLIMA_VALE_SAO_FRANCISCO,
        "culturas": CULTURAS_INFO
    }


@app.post("/api/v1/diagnostico", response_model=PlanejamentoResponse)
def gerar_diagnostico(req: PlanejamentoRequest):
    """
    Endpoint principal: recebe os dados da fazenda e executa as 3 camadas de Machine Learning:
    1. Regressão de Payback & Lucro
    2. Classificação de Viabilidade Econômica
    3. Heurística de Zoneamento Agronômico e Sensores IoT ESP-32
    """
    try:
        resultado = engine.processar_planejamento(
            area_hectares=req.area_hectares,
            investimento_inicial=req.investimento_inicial,
            culturas_desejadas=req.culturas_desejadas,
            tipo_irrigacao=req.tipo_irrigacao,
            regiao=req.regiao
        )
        return resultado
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro no processamento da IA: {str(e)}")


@app.get("/api/v1/exemplo-real", response_model=PlanejamentoResponse)
def obter_exemplo_real():
    """
    Reproduz exatamente o caso de teste das especificações:
    - Área: 15 hectares
    - Investimento Inicial: R$ 120.000
    - Cultura Desejada: Uva de Mesa e Manga
    """
    return engine.processar_planejamento(
        area_hectares=15.0,
        investimento_inicial=120000.0,
        culturas_desejadas=["Uva de Mesa", "Manga"]
    )
