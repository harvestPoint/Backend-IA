# 🌾 HarvestPoint AgroBusiness AI (Planejador Inteligente de Fazendas)

> **Módulo de Inteligência Artificial e Machine Learning em Camadas para Diagnóstico Econômico, Retorno de Investimento (Payback), Zoneamento Agrícola e Alocação de Sensores IoT ESP-32.**  
> Focado no agronegócio de fruticultura irrigada no **Vale do São Francisco (Petrolina-PE / Juazeiro-BA)** com culturas de Manga Palmer, Uva de Mesa (Crimson/BRS Vitória) e culturas de rotação/giro rápido (Melão, Tomate).

---

## 📌 Visão Geral do Sistema

O maior gargalo do produtor rural no momento de planejar sua fazenda é a defasagem temporal entre o investimento inicial e a colheita plena:
- **Manga Palmer:** ciclo longo (3 a 4 anos para atingir maturação plena).
- **Uva de Mesa:** ciclo médio (1,5 a 2 anos para colheita comercial regular).
- **Melão / Tomate:** ciclo curto (70 a 90 dias) para fluxo de caixa e giro rápido imediato.

A **HarvestPoint AI** resolve esse desafio através de um motor inteligente em 3 camadas que calcula viabilidade, fluxo de caixa em curva J, zoneamento agronômico com espaçamento oficial da **Embrapa Semiárido**, janela de exportação e densidade ideal de sensores IoT.

---

## 🧠 Arquitetura em 3 Camadas de Machine Learning

```
                            [ Entrada do Produtor ]
        (Área em Hectares, Investimento Inicial R$, Culturas de Interesse)
                                      │
                                      ▼
    ┌─────────────────────────────────┴─────────────────────────────────┐
    │                                                                   │
    ▼                                 ▼                                 ▼
┌──────────────────────┐   ┌──────────────────────┐   ┌──────────────────────┐
│  Camada 1:           │   │  Camada 2:           │   │  Camada 3:           │
│  Regressão de        │   │  Classificação de    │   │  Sistema Especialista│
│  Payback & Lucro     │   │  Viabilidade         │   │  & Zoneamento        │
│                      │   │                      │   │                      │
│ • Random Forest      │   │ • Decision Tree /    │   │ • Heurística         │
│   Regressor          │   │   Random Forest Clf  │   │   Agronômica Embrapa │
│ • Prevê anos até o   │   │ • Classifica em:     │   │ • Divide hectares    │
│   ponto de equilíbrio│   │   - Alto Risco       │   │   em lotes ótimos    │
│ • Curva J de fluxo   │   │   - Moderado         │   │ • Aloca sensores     │
│   de caixa           │   │   - Equilibrado      │   │   ESP-32 por lote    │
│ • Break-even (ton)   │   │   - Alta Renda       │   │ • Calendário poda    │
└──────────────────────┘   └──────────────────────┘   └──────────────────────┘
    │                                 │                                 │
    └─────────────────────────────────┬─────────────────────────────────┘
                                      │
                                      ▼
                        [ Diagnóstico Unificado ]
```

### 📊 Pilar 1: Previsão Financeira & Payback
- **Cálculo de Payback:** Estima quando o investimento se paga (ex: *"2 anos e 3 meses"*).
- **Ponto de Equilíbrio (Break-Even):** Ano da safra de equilíbrio e volume mínimo em toneladas.
- **Projeção de Fluxo de Caixa (Curva J):** Simulação dos anos 1 a 5 considerando custos de implantação (mudas enxertadas, espaldeiras/latada, gotejamento) versus evolução da safra.

### 🌱 Pilar 2: Dicas Agronômicas Inteligentes de Plantio
- **Estratégia de Consórcio e Caixa Rápido:** Recomendação de plantio de melão/tomate nos primeiros 18 meses para cobrir despesas de energia e adubação enquanto o pomar perene se desenvolve.
- **Calendário Ideal de Plantio e Poda:** Cruzamento com dados climáticos do Vale do São Francisco para agendar poda de produção em agosto e colher no pico de preços da janela de exportação (outubro a dezembro).
- **Manejo Hídrico:** Indicação da taxa hídrica ideal (5.5 a 6.0 mm/dia) para o solo e clima local.

### 🗺️ Pilar 3: Organização e Zoneamento Ótimo dos Lotes
- **Partição Espacial:** Distribuição da área em Lote 01 (Perene Principal), Lote 02 (Alta Rentabilidade) e Lote 03 (Ciclo Curto / Giro Rápido).
- **Alocação de Sensores IoT ESP-32:** Dimensionamento da densidade de sensores (ex: 1 sensor a cada 2 hectares em pontos críticos de aeração e umidade do solo).

---

## 🖥️ Exemplo Real de Saída da IA

Quando o produtor preencher:
- **Área:** 15 hectares
- **Investimento Inicial:** R$ 120.000
- **Cultura Desejada:** Uva de Mesa e Manga

A IA do HarvestPoint responde automaticamente:

```text
🌾 Diagnóstico do seu Modelo de Negócio — HarvestPoint AI
• ⏳ Tempo Estimado para o Lucro (Payback): 2 anos e 3 meses.
• 💰 Ponto de Equilíbrio: A partir da 2ª safra comercial (ano 3), com lucro anual projetado de R$ 85.000 / safra.

💡 Dicas Inteligentes da IA para Maximizar o Lucro:
1. Fluxo de Caixa Imediato: Plante 3 hectares de Melão no primeiro ano enquanto as parreiras de uva se desenvolvem. Isso antecipará seu retorno financeiro em 8 meses.
2. Alerta de Clima: Na região de Juazeiro/Petrolina, agende a poda de produção para agosto para colher na janela de melhores preços de exportação (outubro a dezembro).

📐 Organização Recomendada dos Lotes:
• Lote 01 (8 ha): Manga Palmer — espaçamento 6m x 4m (instalar 4 sensores IoT).
• Lote 02 (4 ha): Uva de Mesa — sistema latada com irrigação por gotejamento (instalar 2 sensores).
• Lote 03 (3 ha): Cultura de giro rápido / Melão (instalar 1 sensor).
```

---

## 🚀 Como Executar

### 1. Pré-requisitos
- Python instalado (`py` launcher no Windows)
- Pacotes instalados:
  ```powershell
  py -m pip install fastapi uvicorn pydantic
  ```

### 2. Executar a Demonstração no Terminal (CLI)
Para reproduzir o teste das especificações com todos os cálculos detalhados:
```powershell
py demo.py
```

### 3. Executar o Servidor FastAPI
Inicie a API REST em tempo real:
```powershell
py -m uvicorn app.main:app --reload --port 8000
```
- Acesse a documentação interativa Swagger UI: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- Endpoint principal: `POST http://127.0.0.1:8000/api/v1/diagnostico`
- Endpoint do caso real de exemplo: `GET http://127.0.0.1:8000/api/v1/exemplo-real`

### 4. Executar os Testes Automatizados
```powershell
py -m unittest tests/test_planner.py
```

---

## 📁 Estrutura do Projeto

```text
Backend-IA/
├── app/
│   ├── __init__.py
│   ├── main.py                     # API FastAPI e endpoints REST
│   ├── schemas.py                  # Schemas de validação Pydantic
│   ├── data/
│   │   ├── __init__.py
│   │   └── embrapa_semiarido.py    # Parâmetros técnicos Embrapa Semiárido
│   ├── ml/
│   │   ├── __init__.py
│   │   ├── tree_models.py          # Decision Tree e Random Forest (Regressor/Classifier)
│   │   ├── dataset.py              # Gerador de datasets sintéticos de simulação Curva J
│   │   ├── payback_regressor.py    # Camada 1: Regressão de Payback & Lucro
│   │   ├── viability_classifier.py # Camada 2: Classificação de Viabilidade
│   │   └── zoning_optimizer.py     # Camada 3: Sistema Especialista de Zoneamento
│   └── services/
│       ├── __init__.py
│       └── farm_planner.py         # Orquestrador central da IA
├── tests/
│   ├── __init__.py
│   └── test_planner.py             # Testes unitários das 3 camadas
├── demo.py                         # Demonstração interativa via terminal
├── requirements.txt                # Dependências do projeto
└── README.md                       # Documentação técnica do sistema
```
