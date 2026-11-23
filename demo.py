"""
Script de Demonstração Interativa - HarvestPoint AgroBusiness AI
Executa a simulação completa para o caso real da especificação.
"""

import sys
from app.services.farm_planner import HarvestPointAIEngine

def main():
    print("=" * 70)
    print("🌾 HARVESTPOINT AGROBUSINESS AI - PLANEJADOR INTELIGENTE DE FAZENDAS")
    print("=" * 70)
    print("\nInicializando e treinando modelos de Machine Learning...")

    engine = HarvestPointAIEngine()
    engine.warm_up()
    print("✓ Camada 1: Random Forest Regressor treinado com sucesso.")
    print("✓ Camada 2: Random Forest / Decision Tree Classifier treinado com sucesso.")
    print("✓ Camada 3: Sistema Especialista Embrapa Semiárido calibrado.")

    print("\n" + "-" * 70)
    print("DADOS INFORMADOS PELO PRODUTOR:")
    print("• Área: 15 hectares")
    print("• Investimento Inicial: R$ 120.000")
    print("• Cultura Desejada: Uva de Mesa e Manga")
    print("-" * 70)
    print("\nA IA do HarvestPoint responde automaticamente:\n")

    resultado = engine.processar_planejamento(
        area_hectares=15.0,
        investimento_inicial=120000.0,
        culturas_desejadas=["Uva de Mesa", "Manga"]
    )

    print(resultado["diagnostico_exibicao"])
    print("\n" + "=" * 70)
    print("DETALHES TÉCNICOS ADICIONAIS DAS CAMADAS DE ML:")
    print("=" * 70)
    print(f"• Classificação de Viabilidade: {resultado['camada_2_classificacao']['viabilidade']}")
    print(f"• Break-even operacional em produção: {resultado['camada_1_regressao']['break_even_toneladas']} toneladas")
    print(f"• Total de Sensores IoT ESP-32 alocados: {resultado['camada_3_zoneamento']['total_sensores_esp32']} unidades")
    print(f"• Taxa de irrigação recomendada: {resultado['camada_3_zoneamento']['taxa_irrigacao_recomendada']}")
    print("\nProjeção Curva J de Fluxo de Caixa (Anos 1 a 5):")
    for f in resultado['camada_1_regressao']['curva_j_fluxo_caixa']:
        print(f"  - Ano {f['ano']}: Receita R$ {f['receita']:>10,.2f} | Custo R$ {f['custo']:>10,.2f} | Lucro Líquido R$ {f['lucro_liquido']:>10,.2f} | Saldo Acumulado: R$ {f['saldo_acumulado']:>10,.2f}")
    print("=" * 70)

if __name__ == "__main__":
    main()
