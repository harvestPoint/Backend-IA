"""
Camada 2: Classificação de Viabilidade (HarvestPoint AI)
Modelo: Decision Tree / Random Forest Classifier
O que calcula:
- Classifica o modelo de negócio em:
  - Alto Risco
  - Moderado
  - Equilibrado
  - Alta Rentabilidade
- Gera score de confiança e análise dos fatores de risco.
"""

from typing import List, Dict, Any, Tuple
from app.ml.tree_models import RandomForestClassifier, DecisionTreeClassifier
from app.ml.dataset import gerar_dataset_treinamento, encode_cultura, simular_cenario


class ViabilityClassifier:
    def __init__(self, use_forest: bool = True):
        self.use_forest = use_forest
        if use_forest:
            self.model = RandomForestClassifier(n_estimators=20, max_depth=5, min_samples_split=4, seed=42)
        else:
            self.model = DecisionTreeClassifier(max_depth=5, min_samples_split=4)
        self.is_trained = False

    def train(self, n_samples: int = 350) -> "ViabilityClassifier":
        X, _, _, y_viabilidade = gerar_dataset_treinamento(n_samples=n_samples)
        self.model.fit(X, y_viabilidade)
        self.is_trained = True
        return self

    def classify_viability(
        self,
        area_total: float,
        investimento_inicial: float,
        culturas: List[str],
        historico_preco_mercado: float = 5.85,
        risco_climatico: float = 0.20
    ) -> Dict[str, Any]:
        if not self.is_trained:
            self.train()

        sim_base = simular_cenario(
            area_total=area_total,
            investimento_inicial=investimento_inicial,
            culturas=culturas,
            risco_climatico=risco_climatico
        )

        cod_cultura = 5.0 if len(culturas) > 1 else encode_cultura(culturas[0] if culturas else "manga")
        custo_imp_ha = sim_base["custo_implantacao_ha"]

        feature_vector = [
            area_total,
            investimento_inicial,
            custo_imp_ha,
            cod_cultura,
            historico_preco_mercado,
            risco_climatico
        ]

        classe_predita, probabilidades = self.model.predict_one(feature_vector)

        # Fatores explicativos para o produtor
        razao_capital = investimento_inicial / (sim_base["custo_implantacao_total"] + 1e-5)
        explicacao = []
        if razao_capital >= 0.8:
            explicacao.append("Capital próprio cobre a maior parte dos custos de implantação.")
        elif razao_capital >= 0.4:
            explicacao.append("Capital suficiente para início escalonado e alavancagem com culturas de giro rápido.")
        else:
            explicacao.append("Necessário suporte de crédito agrícola (Pronaf/FCO) para cobrir implantação completa.")

        if any("manga" in c.lower() for c in culturas) and any("uva" in c.lower() for c in culturas):
            explicacao.append("Diversificação entre Manga e Uva equilibra a safra e maximiza a rentabilidade anual.")

        return {
            "classe_viabilidade": classe_predita or sim_base["classe_viabilidade"],
            "probabilidades": probabilidades,
            "razao_cobertura_capital": round(razao_capital * 100, 1),
            "fatores_diagnostico": explicacao
        }
