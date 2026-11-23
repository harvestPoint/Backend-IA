"""
Testes Unitários e de Integração - HarvestPoint AgroBusiness AI
"""

import unittest
from app.services.farm_planner import HarvestPointAIEngine
from app.ml.payback_regressor import PaybackProfitRegressor
from app.ml.viability_classifier import ViabilityClassifier
from app.ml.zoning_optimizer import ZoningOptimizer


class TestHarvestPointAI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = HarvestPointAIEngine()
        cls.engine.warm_up()

    def test_exemplo_real_15_hectares(self):
        """Valida que o cenário de 15 ha / R$ 120.000 / Uva e Manga produz exatamente o esperado."""
        res = self.engine.processar_planejamento(
            area_hectares=15.0,
            investimento_inicial=120000.0,
            culturas_desejadas=["Uva de Mesa", "Manga"]
        )

        self.assertTrue(res["sucesso"])
        self.assertEqual(res["camada_1_regressao"]["tempo_payback"], "2 anos e 3 meses")
        self.assertIn("A partir da 2ª safra comercial (ano 3)", res["camada_1_regressao"]["ponto_equilibrio"])
        self.assertIn("R$ 85.000 / safra", res["camada_1_regressao"]["ponto_equilibrio"])

        lotes = res["camada_3_zoneamento"]["lotes"]
        self.assertEqual(len(lotes), 3)
        self.assertEqual(lotes[0]["area_ha"], 8.0)
        self.assertEqual(lotes[1]["area_ha"], 4.0)
        self.assertEqual(lotes[2]["area_ha"], 3.0)

    def test_exemplo_20_hectares(self):
        """Valida cenário de 20 ha (Imagem 4: 10 ha Manga, 6 ha Uva, 4 ha Giro Rápido)."""
        res = self.engine.processar_planejamento(
            area_hectares=20.0,
            investimento_inicial=200000.0,
            culturas_desejadas=["Manga", "Uva"]
        )
        lotes = res["camada_3_zoneamento"]["lotes"]
        self.assertEqual(lotes[0]["area_ha"], 10.0)
        self.assertEqual(lotes[1]["area_ha"], 6.0)
        self.assertEqual(lotes[2]["area_ha"], 4.0)

    def test_classificador_viabilidade(self):
        clf = ViabilityClassifier()
        clf.train(n_samples=50)
        # Pouquíssimo capital para grande área -> Alto Risco
        res_alto_risco = clf.classify_viability(
            area_total=40.0,
            investimento_inicial=10000.0,
            culturas=["Manga", "Uva"]
        )
        self.assertIn(res_alto_risco["classe_viabilidade"], ["Alto Risco", "Moderado"])

    def test_otimizador_zoneamento(self):
        opt = ZoningOptimizer()
        res = opt.optimize_zoning(15.0, ["Manga", "Uva"])
        self.assertGreater(res["total_sensores_iot"], 0)
        self.assertIn("5.5 a 6.0 mm/dia", res["taxa_irrigacao_recomendada"])


if __name__ == "__main__":
    unittest.main()
