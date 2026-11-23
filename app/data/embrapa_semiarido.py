"""
Base de Conhecimento Agronômico - Vale do São Francisco (Petrolina-PE / Juazeiro-BA)
Fontes de referência: Embrapa Semiárido, Valexport e dados médios de mercado CEAGESP/Ceasa.
"""

from typing import Dict, Any

CULTURAS_INFO: Dict[str, Dict[str, Any]] = {
    "manga": {
        "nome_exibicao": "Manga Palmer",
        "tipo": "perene",
        "categoria": "ciclo_longo",
        "espacamento_recomendado": "6m x 4m (416 plantas/ha)",
        "sistema_conducao": "Pomar irrigado com podas de formação e produção",
        "irrigacao_padrao": "Gotejamento ou microaspersão",
        "consumo_hidrico_mm_dia": 5.5,
        "meses_primeira_safra": 24,
        "anos_maturidade": 3.5,
        "custo_implantacao_ha": 28000.0,   # mudas clonadas, tubulações, terraplenagem, adubação de fundação
        "custo_manutencao_anual_ha": 14000.0,
        "produtividade_ton_ha_ano": 25.0,  # no ápice comercial
        "preco_medio_kg": 4.20,             # média mercado interno/exportação
        "calendario_poda": "Poda de produção em Julho/Agosto para colheita em Outubro a Dezembro (janela de exportação premium)",
        "risco_climatico_base": 0.20,
        "sensores_iot_por_ha": 0.5          # 1 sensor a cada 2 hectares
    },
    "uva": {
        "nome_exibicao": "Uva de Mesa (BRS Vitória / Crimson)",
        "tipo": "perene",
        "categoria": "alta_rentabilidade",
        "espacamento_recomendado": "Sistema Latada com espaçamento 3m x 2m (1.666 plantas/ha)",
        "sistema_conducao": "Pérgula/Latada com arames galvanizados",
        "irrigacao_padrao": "Gotejamento duplo pressurizado",
        "consumo_hidrico_mm_dia": 6.0,
        "meses_primeira_safra": 18,
        "anos_maturidade": 2.0,
        "custo_implantacao_ha": 45000.0,   # estrutura metálica/madeira da latada, gotejo, mudas enxertadas
        "custo_manutencao_anual_ha": 22000.0,
        "produtividade_ton_ha_ano": 22.0,  # 2 safras/ano no Vale do São Francisco
        "preco_medio_kg": 7.50,             # uva sem semente de alto valor agregado
        "calendario_poda": "Duas podas anuais: Janeiro/Fevereiro e Julho/Agosto para colheita em Maio/Junho e Outubro/Novembro",
        "risco_climatico_base": 0.25,
        "sensores_iot_por_ha": 0.5          # 1 sensor a cada 2 hectares
    },
    "melao": {
        "nome_exibicao": "Melão Amarelo / Cantaloupe",
        "tipo": "temporaria",
        "categoria": "ciclo_curto",
        "espacamento_recomendado": "2.0m x 0.3m com mulching plástico",
        "sistema_conducao": "Rasteiro ou tutorado",
        "irrigacao_padrao": "Gotejamento sob mulching plástico",
        "consumo_hidrico_mm_dia": 4.2,
        "meses_primeira_safra": 2.5,        # 75 dias
        "anos_maturidade": 0.3,
        "custo_implantacao_ha": 11000.0,   # sementes híbridas, mulching, adubo solúvel
        "custo_manutencao_anual_ha": 8000.0,
        "produtividade_ton_ha_ano": 28.0,  # por ciclo (possível 2 a 3 ciclos/ano)
        "preco_medio_kg": 2.30,
        "calendario_poda": "Semeadura escalonada. Evitar meses de chuva intensa (janeiro/fevereiro)",
        "risco_climatico_base": 0.15,
        "sensores_iot_por_ha": 0.33         # 1 sensor a cada 3 hectares
    },
    "tomate": {
        "nome_exibicao": "Tomate de Mesa / Rasteiro",
        "tipo": "temporaria",
        "categoria": "ciclo_curto",
        "espacamento_recomendado": "1.2m x 0.4m",
        "sistema_conducao": "Tutorado ou cultivo protegido",
        "irrigacao_padrao": "Gotejamento",
        "consumo_hidrico_mm_dia": 4.8,
        "meses_primeira_safra": 3.0,        # 90 dias
        "anos_maturidade": 0.3,
        "custo_implantacao_ha": 13500.0,
        "custo_manutencao_anual_ha": 9500.0,
        "produtividade_ton_ha_ano": 35.0,
        "preco_medio_kg": 2.80,
        "calendario_poda": "Desbrota semanal e condução em haste única ou dupla",
        "risco_climatico_base": 0.30,
        "sensores_iot_por_ha": 0.33
    }
}

CLIMA_VALE_SAO_FRANCISCO = {
    "regiao": "Polo Juazeiro-BA / Petrolina-PE",
    "horas_sol_ano": 3000,
    "precipitacao_media_anual_mm": 450,
    "temperatura_media_c": 26.5,
    "umidade_relativa_media": 60,
    "janela_exportacao_ouro": "Outubro a Dezembro (inverno europeu/americano, preços de pico para uva e manga)"
}
