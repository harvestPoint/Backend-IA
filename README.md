# 🌾 HarvestPoint AgroBusiness AI (`Backend-IA` em Python)

> **Módulo de Machine Learning (Random Forest via `scikit-learn`) e Planejamento Agrícola integrado ao backend Ruby on Rails (`Api::RecomendacoesController`)**

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/)
[![Machine Learning](https://img.shields.io/badge/ML-Random%20Forest%20(scikit--learn)-darkgreen.svg)](https://scikit-learn.org/)
[![API REST](https://img.shields.io/badge/API-FastAPI-009688.svg)](https://fastapi.tiangolo.com/)
[![Testes](https://img.shields.io/badge/Testes-pytest-orange.svg)](https://docs.pytest.org/)
[![Licença](https://img.shields.io/badge/Licen%C3%A7a-MIT-lightgrey.svg)](LICENSE)

---

## 📋 Sumário Executivo

O **HarvestPoint AgroBusiness AI** é o microsserviço oficial em **Python** para inteligência agronômica e financeira do Semiárido brasileiro (Polo Petrolina-PE / Juazeiro-BA no Vale do São Francisco), substituindo integralmente os protótipos anteriores em R e expondo contratos HTTP JSON via **FastAPI** para consumo direto pelo backend principal em **Ruby on Rails** (`Api::RecomendacoesController`, `RecomendacaoColheita`, `Lote`, `Cultura`, `HistoricoCultivo` e `LeituraSensor`).

### Principais Recursos
1. **Random Forest (`scikit-learn`) para Previsão Mensal de Colheita:** `RandomForestClassifier` multiclasse que prevê o mês estimado da colheita (`1` a `12`, `"Janeiro"` a `"Dezembro"`), retorna **todas as 12 probabilidades mensais garantidas** mesmo quando alguma classe não aparece em uma fatia de treino, calcula `grau_confianca` (`0.0..1.0`) e `confianca_percentual` (`0..100`), e sugere `data_inicio` / `data_fim` (janela de 7 dias).
2. **Aprendizado Contínuo com Feedback do Agricultor:** Registra eventos de aceite (`aceito = True`) e rejeição (`aceito = False`, com ou sem `mes_corrigido`) vindos dos fluxos `aceitar` e `rejeitar` do Rails.
3. **Gatilho Automático de Retreino a cada 10 Feedbacks:** A cada **10 novos feedbacks** (configurável), combina a base inicial calibrada Embrapa Semiárido com o histórico validado (com pesos diferenciados `1.0`, `2.0` e `3.0`), retreina o ensemble, grava o artefato `.joblib` de forma atômica, registra métricas e versões em `modelos/registro_modelos.json` e recarrega o modelo em memória (*hot-reload*).
4. **Camadas Financeiras e de Zoneamento IoT:** Regressão Random Forest de Payback/Lucro (`RandomForestRegressor`), Classificação de Viabilidade (`RandomForestClassifier`) e dimensionamento de lotes e sensores IoT ESP-32 (`/api/v1/diagnostico`).

---

## 🏛️ Estrutura do Projeto

```text
Backend-IA/
├── .gitignore                         # Regras para .venv, __pycache__, .joblib, dados/ e modelos/
├── pyproject.toml                     # Metadados do projeto, dependências e configuração do pytest
├── requirements.txt                   # Dependências para instalação direta com pip
├── README.md                          # Documentação completa do projeto em Português-BR
│
├── app/
│   ├── __init__.py                    # Versão do pacote
│   ├── config.py                      # ConfiguracaoServico e leitura de variáveis de ambiente
│   ├── schemas.py                     # Contratos Pydantic alinhados ao Api::RecomendacoesController
│   │
│   ├── dominio/
│   │   ├── __init__.py
│   │   ├── dados_embrapa.py           # Parâmetros técnicos/climáticos Embrapa Semiárido e normalizadores
│   │   └── simulador_agronomico.py    # Simulador Curva J e geradores de datasets calibrados
│   │
│   ├── ml/
│   │   ├── __init__.py
│   │   ├── modelo_colheita_rf.py      # RandomForestClassifier mensal (12 classes) + janela de 7 dias
│   │   ├── motor_feedback.py          # Registro thread-safe/atômico e retreino automático a cada 10 feedbacks
│   │   ├── modelo_payback_rf.py       # RandomForestRegressor para payback (anos) e lucro anual
│   │   └── modelo_viabilidade_rf.py   # RandomForestClassifier de viabilidade econômica
│   │
│   ├── servicos/
│   │   ├── __init__.py
│   │   ├── otimizador_zoneamento.py   # Particionamento de lotes e alocação de sensores IoT ESP-32
│   │   └── planejador_fazenda.py      # Orquestrador stateful (MotorIA) e hot-reload em memória
│   │
│   └── api/
│       ├── __init__.py
│       └── main.py                    # Servidor FastAPI e definição de todas as rotas HTTP REST
│
├── dados/
│   ├── .gitkeep
│   └── historico_feedback.csv         # [Gerado em execução] Histórico acumulado de avaliações
│
├── modelos/
│   ├── .gitkeep
│   ├── modelo_colheita_rf.joblib      # [Gerado em execução] Pipeline Random Forest de colheita
│   ├── modelo_payback_rf.joblib       # [Gerado em execução] Regressores financeiros
│   ├── modelo_viabilidade_rf.joblib   # [Gerado em execução] Classificador de viabilidade
│   └── registro_modelos.json          # [Gerado em execução] Histórico de versões e métricas OOB
│
├── docs/
│   └── integracao_rails.md            # Guia completo e exemplos de código para o Rails
│
└── testes/
    ├── __init__.py
    ├── test_modelo_colheita_rf.py     # Previsão mensal, 12 classes garantidas e janela de 7 dias
    ├── test_motor_feedback.py         # Aceite, rejeição com/sem correção e gatilho de 10 feedbacks
    ├── test_modelos_financeiros.py    # Payback, viabilidade e planejamento completo
    └── test_api_endpoints.py          # Testes HTTP end-to-end com FastAPI TestClient
```

---

## 🔬 Fundamentação de ML e Regras de Negócio

### 1. Previsão Mensal de Colheita (`app/ml/modelo_colheita_rf.py`)
- **Pipeline `scikit-learn`:** `ColumnTransformer` (`OneHotEncoder(handle_unknown="ignore")` para `cultura`, `tipo_evento`, `tipo_irrigacao` + variáveis numéricas `mes_evento_inicial`, `dias_ciclo_base`, `area_ha`, `risco_climatico`, `temperatura_media_c`, `umidade_relativa`, `precipitacao_mm`, `horas_sol_ano`) conectado a `RandomForestClassifier(n_estimators=100, oob_score=True)`.
- **Garantia das 12 classes:** Em `prever_mes_colheita`, o vetor de saída de `predict_proba` é mapeado via `classifier.classes_` sobre todos os meses `1..12`, preenchendo `0.0` para meses ausentes em subconjuntos parciais de treino.
- **Derivação de janela (`calcular_janela_colheita`):** Quando `data_plantio` é enviado pelo Rails, o serviço alinha o mês previsto pelo Random Forest à estimativa fenológica (`data_plantio + ciclo_medio_dias`) e devolve `data_inicio` e `data_fim` (`data_inicio + 6 dias`, janela de 7 dias).

### 2. Ciclo de Feedback Contínuo e Gatilho de 10 (`app/ml/motor_feedback.py`)

```mermaid
flowchart TD
    A["Previsão enviada ao Rails (ex.: Mês 12 - Dezembro)"] --> B{"Ação do Agricultor"}
    B -->|"aceitar (aceito = true)"| C["Alvo = mes_previsto | peso_amostra = 2.0"]
    B -->|"rejeitar com mes_corrigido"| D["Alvo = mes_corrigido | peso_amostra = 3.0"]
    B -->|"rejeitar sem mes_corrigido"| E["valido_para_treino = false | peso = 0.0 (auditoria)"]
    C --> F["Gravação atômica em dados/historico_feedback.csv"]
    D --> F
    E --> F
    F --> G{"total_feedbacks % 10 == 0?"}
    G -->|"Não"| H["Retorna contagem restante para retreino"]
    G -->|"Sim"| I["Combina base Embrapa (peso 1.0) + feedbacks válidos"]
    I --> J["Treina novo RandomForestClassifier com sample_weight"]
    J --> K["Salva modelo_colheita_rf.joblib (atômico) + registro_modelos.json"]
    K --> L["Hot-reload no MotorIA em memória"]
```

- **Regra para `aceito = False` sem `mes_corrigido`:** O sistema **não inventa rótulo arbitrário**. O registro é persistido com `valido_para_treino = False` e `peso_amostra = 0.0` para auditoria e cálculo de taxa de rejeição por cultura. **Evolução futura prevista:** utilizar esses casos negativos para penalização direta da probabilidade da classe rejeitada ou ajuste por preferência (*Direct Preference Optimization*).

---

## 🚀 Instalação, Execução e Testes

### 1. Preparação do Ambiente Virtual (`.venv`)
```powershell
python -m venv .venv --system-site-packages
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```
*(Em Linux/macOS, ative via `source .venv/bin/activate` e execute `pip install -r requirements.txt`.)*

### 2. Executar Bateria de Testes (`pytest`)
```powershell
.\.venv\Scripts\python.exe -m pytest
```

### 3. Iniciar o Microsserviço FastAPI
```powershell
.\.venv\Scripts\python.exe -m uvicorn app.api.main:app --host 0.0.0.0 --port 8000
```
- **API Base:** `http://localhost:8000`
- **Documentação Swagger UI:** `http://localhost:8000/docs`
- **Healthcheck:** `http://localhost:8000/health`

### Variáveis de Ambiente Opcionais (`app/config.py`)
- `HARVESTPOINT_DIR_DADOS` (padrão: `dados`)
- `HARVESTPOINT_DIR_MODELOS` (padrão: `modelos`)
- `HARVESTPOINT_GATILHO_RETREINO` (padrão: `10`)
- `HARVESTPOINT_N_ARVORES_COLHEITA` (padrão: `100`)

---

## 📡 Documentação dos Endpoints HTTP

| Método | Rota | Descrição |
| :--- | :--- | :--- |
| `GET` | `/` | Metadados do serviço e catálogo de endpoints |
| `GET` | `/health` | Healthcheck e versão ativa do modelo Random Forest |
| `GET` | `/api/v1/culturas` | Base técnica Embrapa Semiárido e clima regional |
| `POST` | `/api/v1/prever-colheita` | Previsão mensal (`1..12`), probabilidades, `grau_confianca`, `confianca_percentual` e janela de 7 dias |
| `POST` | `/api/v1/feedback-colheita` | Registro de aceite/rejeição e retreino automático a cada 10 feedbacks |
| `POST` | `/api/v1/diagnostico` | Diagnóstico completo (colheita + payback + viabilidade + zoneamento IoT) |
| `GET` | `/api/v1/exemplo-real` | Caso de referência (15 ha, Uva e Manga, R$ 120.000) |
| `GET` | `/api/v1/status-modelo` | Versão ativa, OOB score, contadores de feedback e histórico de retreinos |

### Exemplo de Chamada e Resposta (`POST /api/v1/prever-colheita`)
```json
// Requisição (compatível com Api::RecomendacoesController#gerar)
{
  "lote_id": 12,
  "cultura": "Manga Palmer",
  "data_plantio": "2026-08-10",
  "ciclo_medio_dias": 115,
  "area_ha": 8.0,
  "temperatura": 27.4,
  "umidade": 58.0
}
```
```json
// Resposta
{
  "sucesso": true,
  "lote_id": 12,
  "cultura": "manga",
  "mes_evento_inicial": 8,
  "tipo_evento": "poda_producao",
  "mes_colheita": 12,
  "nome_mes_colheita": "Dezembro",
  "mes_previsto_num": 12,
  "mes_previsto_nome": "Dezembro",
  "grau_confianca": 0.84,
  "confianca_percentual": 84.0,
  "data_inicio": "2026-12-03",
  "data_fim": "2026-12-09",
  "probabilidades_por_mes": {
    "Janeiro": 0.0,
    "Fevereiro": 0.0,
    "Março": 0.0,
    "Abril": 0.0,
    "Maio": 0.0,
    "Junho": 0.0,
    "Julho": 0.0,
    "Agosto": 0.01,
    "Setembro": 0.02,
    "Outubro": 0.04,
    "Novembro": 0.09,
    "Dezembro": 0.84
  },
  "janela_exportacao_favoravel": true,
  "observacao_agronomica": "Excelente janela: a colheita coincide com a demanda de exportação do Vale do São Francisco.",
  "versao_modelo": "v1.0.0"
}
```

Para os exemplos completos de código em Ruby (`MlColheitaClient` e `Api::RecomendacoesController`) incluindo fallback seguro, consulte [docs/integracao_rails.md](docs/integracao_rails.md).

---

## 👥 Autoria e Licença
Desenvolvido pela Equipe **HarvestPoint AgroBusiness AI**.  
Distribuído sob a licença **MIT**.
