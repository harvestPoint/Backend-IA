"""
Serviço Orquestrador: HarvestPoint AgroBusiness AI (Planejador Inteligente de Fazendas)
Integra as três camadas de IA:
- Camada 1: Regressão de Payback & Lucro (Random Forest Regressor)
- Camada 2: Classificação de Viabilidade (Random Forest / Decision Tree Classifier)
- Camada 3: Heurística de Zoneamento & Sistema Especialista (Embrapa Semiárido)
"""

from typing import List, Dict, Any, Optional
from app.ml.payback_regressor import PaybackProfitRegressor
from app.ml.viability_classifier import ViabilityClassifier
from app.ml.zoning_optimizer import ZoningOptimizer


class HarvestPointAIEngine:
    def __init__(self):
        self.regressor = PaybackProfitRegressor()
        self.classifier = ViabilityClassifier()
        self.zoning = ZoningOptimizer()
        self._inicializado = False

    def warm_up(self):
        if not self._inicializado:
            self.regressor.train(n_samples=300)
            self.classifier.train(n_samples=300)
            self._inicializado = True

    def processar_planejamento(
        self,
        area_hectares: float,
        investimento_inicial: float,
        culturas_desejadas: List[str],
        tipo_irrigacao: Optional[str] = "Gotejamento",
        regiao: Optional[str] = "Vale do São Francisco"
    ) -> Dict[str, Any]:
        """
        Executa as três camadas e gera o diagnóstico completo.
        """
        self.warm_up()

        # Camada 1: Regressão
        res_financeiro = self.regressor.predict_financeiro(
            area_total=area_hectares,
            investimento_inicial=investimento_inicial,
            culturas=culturas_desejadas
        )

        # Camada 2: Classificação
        res_viabilidade = self.classifier.classify_viability(
            area_total=area_hectares,
            investimento_inicial=investimento_inicial,
            culturas=culturas_desejadas
        )

        # Camada 3: Zoneamento Heurístico Agronômico
        res_zoneamento = self.zoning.optimize_zoning(
            area_total=area_hectares,
            culturas=culturas_desejadas,
            tipo_irrigacao_usuario=tipo_irrigacao
        )

        # Formatação textual para exibição na tela do agricultor (conforme Imagem 1)
        linhas_lotes = []
        for l in res_zoneamento["lotes"]:
            sensores_str = f"instalar {l['sensores_iot']} sensores" if l['sensores_iot'] > 1 else f"instalar {l['sensores_iot']} sensor"
            if l['lote'] == "Lote 01":
                sensores_str += " IoT"
            texto_lote = f"• {l['lote']} ({l['area_ha']:.0f} ha): {l['detalhes']} ({sensores_str})."
            linhas_lotes.append(texto_lote)

        dicas_formatadas = []
        for i, dica in enumerate(res_zoneamento["dicas_inteligentes"][:2], 1):
            dicas_formatadas.append(f"{i}. {dica}")

        relatorio_agricultor = (
            f"🌾 Diagnóstico do seu Modelo de Negócio — HarvestPoint AI\n"
            f"• ⏳ Tempo Estimado para o Lucro (Payback): {res_financeiro['tempo_estimado_payback']}.\n"
            f"• 💰 Ponto de Equilíbrio: {res_financeiro['ponto_equilibrio']}\n\n"
            f"💡 Dicas Inteligentes da IA para Maximizar o Lucro:\n"
            + "\n".join(dicas_formatadas) + "\n\n"
            f"📐 Organização Recomendada dos Lotes:\n"
            + "\n".join(linhas_lotes)
        )

        return {
            "sucesso": True,
            "nome_ia": "HarvestPoint AgroBusiness AI (Planejador Inteligente de Fazendas)",
            "entrada": {
                "area_hectares": area_hectares,
                "investimento_inicial": investimento_inicial,
                "culturas_desejadas": culturas_desejadas,
                "tipo_irrigacao": tipo_irrigacao,
                "regiao": regiao
            },
            "diagnostico_exibicao": relatorio_agricultor,
            "camada_1_regressao": {
                "tempo_payback": res_financeiro["tempo_estimado_payback"],
                "payback_anos_decimal": res_financeiro["payback_anos_decimal"],
                "ponto_equilibrio": res_financeiro["ponto_equilibrio"],
                "lucro_anual_projetado": res_financeiro["lucro_anual_projetado"],
                "break_even_toneladas": res_financeiro["break_even_toneladas"],
                "curva_j_fluxo_caixa": res_financeiro["projecao_fluxo_caixa_curva_j"]
            },
            "camada_2_classificacao": {
                "viabilidade": res_viabilidade["classe_viabilidade"],
                "probabilidades": res_viabilidade["probabilidades"],
                "fatores_diagnostico": res_viabilidade["fatores_diagnostico"]
            },
            "camada_3_zoneamento": {
                "lotes": res_zoneamento["lotes"],
                "total_sensores_esp32": res_zoneamento["total_sensores_iot"],
                "diretriz_sensores": res_zoneamento["diretriz_sensores_geral"],
                "taxa_irrigacao_recomendada": res_zoneamento["taxa_irrigacao_recomendada"],
                "dicas_inteligentes": res_zoneamento["dicas_inteligentes"]
            }
        }
