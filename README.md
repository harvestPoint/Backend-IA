# 🌾 HarvestPoint AgroBusiness AI (Versão R)
> **Sistema Inteligente de Planejamento Agrícola, Previsão do Mês de Colheita da Safra via Random Forest e Treinamento Contínuo por Feedback do Agricultor**

[![Linguagem](https://img.shields.io/badge/Linguagem-R%20(%3E%3D%204.1)-blue.svg)](https://www.r-project.org/)
[![Machine Learning](https://img.shields.io/badge/ML-Random%20Forest%20(ranger)-darkgreen.svg)](https://cran.r-project.org/package=ranger)
[![API REST](https://img.shields.io/badge/API-Plumber-red.svg)](https://www.rplumber.io/)
[![Testes](https://img.shields.io/badge/Testes-testthat-orange.svg)](https://testthat.r-lib.org/)
[![Licença](https://img.shields.io/badge/Licen%C3%A7a-MIT-lightgrey.svg)](LICENSE)

---

## 📋 Sumário Executivo

O **HarvestPoint R** é a reescrita e evolução arquitetural do ecossistema de Inteligência Artificial para planejamento de propriedades rurais no Semiárido brasileiro (Polo Petrolina-PE / Juazeiro-BA no Vale do São Francisco). O sistema substitui protótipos anteriores por uma arquitetura robusta em **R**, fundamentada no algoritmo **Random Forest** (pacote `ranger`), com modelagem agroeconômica calibrada com dados técnicos da **Embrapa Semiárido** e **Valexport**.

### Inovações Principais da Versão em R:
1. **Previsão Probabilística do Mês de Colheita:** Formulação supervisionada multiclasse que prevê não apenas o mês mais provável (`1` a `12`), mas também a distribuição integral de probabilidades para os 12 meses do ano, mensurando a confiança da inferência.
2. **Ciclo de Feedback Contínuo (Human-in-the-Loop):** Interface para o produtor rural aceitar ou rejeitar a previsão agronômica (com suporte a retificação do mês real).
3. **Gatilho Automático de Retreino a cada 10 Feedbacks:** Retreinamento automático e atômico do Random Forest ao atingir o limiar configurado (padrão = `10`), combinando a base agronômica inicial a dados reais de campo ponderados por importância.
4. **Camadas Financeiras e de Zoneamento:** Regressão de Payback (Curva J de 5 anos), Classificação de Viabilidade de Investimento e dimensionamento automático de nós sensores IoT ESP-32.

---

## 🏛️ Arquitetura do Projeto

Todo o projeto foi padronizado em **Português do Brasil**, utilizando a convenção `snake_case` estritamente sem acentos ou caracteres especiais em nomes de pastas e arquivos para prevenir inconsistências de encoding entre sistemas operacionais (Windows, Linux, macOS).

```
Backend-IA/
├── .gitignore                    # Regras de exclusao de artefatos temporarios e sessoes R
├── DESCRIPTION                   # Metadados formais do pacote e lista de dependencias
├── instalar_dependencias.R        # Script automatizado para verificacao e instalacao de pacotes
├── README.md                     # Documentacao tecnica e academica completa
│
├── R/                            # Modulos de codigo-fonte em R (padrao roxygen2)
│   ├── dados_embrapa.R           # Base de conhecimento agronomico e fenologico do Semiarido
│   ├── simulador_agronomico.R    # Curva J de fluxo de caixa e geradores de datasets calibrados
│   ├── modelo_colheita_rf.R      # Random Forest Multiclasse (ranger) para previsao do mes de colheita
│   ├── motor_feedback.R          # Motor de feedback, persistencia atomica e gatilho de retreino
│   ├── modelo_payback_rf.R       # Random Forest Regressor para Payback (anos) e Lucro Pleno (R$)
│   ├── modelo_viabilidade_rf.R   # Random Forest Classifier para Viabilidade Economica
│   ├── otimizador_zoneamento.R   # Sistema especialista: zoneamento de lotes e alocacao de sensores IoT
│   └── planejador_fazenda.R      # Orquestrador central unificado (diagnostico integrado)
│
├── api/                          # Camada de exposicao RESTful HTTP
│   ├── plumber.R                 # Endpoints Plumber (/prever-colheita, /feedback, /diagnostico, etc.)
│   └── rodar_api.R               # Script de execucao do servidor na porta 8000
│
├── dados/                        # Camada de persistencia de dados
│   ├── .gitkeep                  # Preserva diretorio no Git (dados gerados sao ignorados no .gitignore)
│   ├── historico_feedback.rds    # [Gerado em execucao] Historico binario serializado de feedbacks
│   └── historico_feedback.csv    # [Gerado em execucao] Espelho tabular em formato aberto para auditoria
│
├── modelos/                      # Modelos treinados e catalogo de versoes
│   ├── .gitkeep                  # Preserva diretorio no Git (modelos gerados sao ignorados no .gitignore)
│   ├── modelo_colheita_rf.rds    # [Gerado em execucao] Artefato ativo do Random Forest de colheita
│   ├── modelo_payback_rf.rds     # [Gerado em execucao] Artefato ativo de regressao financeira
│   ├── modelo_viabilidade_rf.rds # [Gerado em execucao] Artefato ativo de viabilidade
│   └── registro_modelos.json     # [Gerado em execucao] Trilhas de auditoria, OOB error e historico de versoes
│
└── testes/                       # Bateria de testes automatizados com testthat
    ├── executar_testes.R         # Runner central de testes
    └── testthat/
        ├── test_modelo_colheita_rf.R   # Testes da predicao mensal e matriz de 12 probabilidades
        ├── test_motor_feedback.R       # Testes de aceite, rejeicao, correcao e gatilho de retreino
        ├── test_modelos_financeiros.R  # Testes de payback e classes de viabilidade
        └── test_planejador_fazenda.R   # Testes de integracao do diagnostico e zoneamento IoT
```

---

## 🔬 Fundamentação Teórica e Algorítmica

### 1. Modelo de Previsão do Mês de Colheita
A determinação da data de colheita em culturas irrigadas no Semiárido depende do manejo fisiológico (podas de produção no caso de videiras e mangueiras) e do ciclo térmico/solar:

- **Espaço Amostral do Alvo:** $Y \in \{1, 2, \dots, 12\}$, modelado como `factor` em R com níveis fixos `levels = as.character(1:12)`.
- **Algoritmo:** Random Forest (`ranger`) com inferência probabilística:
  $$\hat{P}(Y = m \mid X) = \frac{1}{B} \sum_{b=1}^{B} I\big(T_b(X) = m\big), \quad \forall m \in \{1, \dots, 12\}$$
  Onde $B$ é o número de árvores de decisão no ensemble ($B = 100$) e $I(\cdot)$ é a função indicadora da folha terminal da árvore $T_b$.
- **Seleção do Mês:**
  $$\hat{y}_{\text{colheita}} = \arg\max_{m \in \{1,\dots,12\}} \hat{P}(Y = m \mid X)$$
- **Confiança:**
  $$\text{Confiança} = \max_{m} \hat{P}(Y = m \mid X)$$

### 2. Ciclo de Aprendizado Contínuo com Ponderação Amostral
Diferentes respostas do agricultor geram impactos distintos na função de perda empírica do Random Forest:

```mermaid
flowchart TD
    A["Previsão de Colheita Enviada ao Produtor (ex: Mês 11 - Novembro)"] --> B{"Avaliação do Produtor"}
    
    B -->|"Aceitar (aceito = TRUE)"| C["Registra com peso w = 2.0<br/>Alvo = Mês 11"]
    B -->|"Rejeitar com Correção<br/>(aceito = FALSE, mes_corrigido = 12)"| D["Registra com peso w = 3.0<br/>Alvo = Mês 12 (Ground Truth)"]
    B -->|"Rejeitar sem Correção<br/>(aceito = FALSE, mes_corrigido = NULL)"| E["Registra Flag para Auditoria<br/>(valido_para_treino = FALSE)"]
    
    C --> F["Acumulador em dados/historico_feedback.rds"]
    D --> F
    E --> F
    
    F --> G{"Contador %% 10 == 0?"}
    G -->|"Não"| H["Retorna Confirmação ao Usuário"]
    G -->|"Sim (Gatilho Atingido)"| I["Executa Retreino Automático:<br/>Dataset Inicial (peso 1.0) + Feedbacks (pesos 2.0 e 3.0)"]
    I --> J["Persistência Atômica do modelo_colheita_rf.rds"]
    J --> K["Atualização do registro_modelos.json (Nova Versão)"]
    K --> L["Recarga a Quente no Servidor Plumber"]
```

#### Tratamento Técnico de Cada Caso:
1. **Aceite (`aceito = TRUE`):** O exemplo é validado com $w_i = 2.0$. O modelo reforça os caminhos de split nas árvores para aquela combinação de clima e manejo.
2. **Rejeição com Correção (`aceito = FALSE`, `mes_corrigido = k`):** O exemplo é incorporado com $w_i = 3.0$ e target $y = k$. O peso superior assegura que o Random Forest corrija a distorção regional sem precisar descartar todo o histórico anterior.
3. **Rejeição sem Correção (`aceito = FALSE`, `mes_corrigido = NULL`):** 
   > **Nota de Evolução Futura:** Na versão atual, o exemplo é isolado do treino supervisionado tradicional para evitar atribuição aleatória de rótulos. Ele permanece auditável para cálculo da taxa de rejeição por cultura e servirá de base futura para *Direct Preference Optimization* (DPO) ou penalização direta da probabilidade da classe rejeitada.

---

## 🚀 Instalação e Execução

### Pré-requisitos
- **R (>= 4.1.0)** instalado no sistema.
- Pacotes R: `ranger`, `plumber`, `jsonlite`, `testthat`.

### 1. Instalação das Dependências
As dependências do projeto estão formalmente padronizadas no arquivo `DESCRIPTION` e podem ser instaladas automaticamente via CRAN executando o script dedicado:
```bash
Rscript instalar_dependencias.R
```
*Alternativamente, dentro do console R, você pode instalar as dependências declaradas no `DESCRIPTION` através do comando:*
```r
if (!requireNamespace("remotes", quietly = TRUE)) install.packages("remotes")
remotes::install_deps(dependencies = TRUE)
```

### 2. Execução da Bateria de Testes Automatizados (`testthat`)
Para validar todos os modelos, o zoneamento e o motor de feedback:
```bash
Rscript testes/executar_testes.R
```

Saída esperada:
```
==================================================================
  Executando Suite de Testes HarvestPoint R (testthat)
==================================================================
✔ | F W S  OK | Context
✔ |         3 | Modelo Random Forest de Colheita
✔ |         4 | Motor de Feedback e Retreino Continuo
✔ |         2 | Modelos Financeiros Random Forest
✔ |         2 | Planejador Central e Zoneamento IoT

══ Results ═══════════════════════════════════════════════════════
Duration: 2.1 s
[ OK: 11 | SKIPPED: 0 | WARNINGS: 0 | FAILED: 0 ]
```

### 3. Inicialização do Servidor API Plumber
Para iniciar a API RESTful:
```bash
Rscript api/rodar_api.R
```
A API iniciará na porta `8000`:
- **URL Base:** `http://localhost:8000`
- **Swagger UI Interativa:** `http://localhost:8000/__docs__/`

---

## 📡 Documentação da API REST (Endpoints)

### 1. `POST /api/v1/prever-colheita`
Gera a previsão do mês de colheita com distribuição completa de probabilidades para os 12 meses.

**Corpo da Requisição (JSON):**
```json
{
  "cultura": "Manga Palmer",
  "mes_evento_inicial": 8,
  "tipo_evento": "poda_producao",
  "area_ha": 15.0,
  "tipo_irrigacao": "Gotejamento"
}
```

**Resposta de Sucesso (JSON):**
```json
{
  "sucesso": true,
  "cultura": "manga",
  "mes_evento_inicial": 8,
  "tipo_evento": "poda_producao",
  "mes_previsto_num": 11,
  "mes_previsto_nome": "Novembro",
  "confianca": 0.8150,
  "probabilidades_por_mes": {
    "Janeiro": 0.005,
    "Fevereiro": 0.005,
    "Marco": 0.005,
    "Abril": 0.005,
    "Maio": 0.005,
    "Junho": 0.010,
    "Julho": 0.010,
    "Agosto": 0.015,
    "Setembro": 0.030,
    "Outubro": 0.095,
    "Novembro": 0.815,
    "Dezembro": 0.000
  },
  "janela_exportacao_favoravel": true,
  "observacao_agronomica": "Excelente janela: a colheita coincide com a demanda de exportacao do Vale do Sao Francisco."
}
```

---

### 2. `POST /api/v1/feedback-colheita`
Registra a validação ou rejeição do agricultor e dispara automaticamente o retreinamento se o total de feedbacks atingir múltiplos de 10.

#### Exemplo A: Confirmação de Previsão (`aceito = TRUE`)
```json
{
  "mes_previsto": 11,
  "aceito": true,
  "dados_entrada": {
    "cultura": "manga",
    "mes_evento_inicial": 8,
    "area_ha": 15.0
  }
}
```

#### Exemplo B: Rejeição com Retificação de Mês (`aceito = FALSE`, `mes_corrigido = 12`)
```json
{
  "mes_previsto": 11,
  "aceito": false,
  "mes_corrigido": 12,
  "dados_entrada": {
    "cultura": "manga",
    "mes_evento_inicial": 8,
    "area_ha": 15.0
  }
}
```

**Resposta do Retreino Disparado (JSON):**
```json
{
  "sucesso": true,
  "id_feedback": "FB-20261123200500-4821",
  "tipo_resposta": "rejeicao_com_correcao",
  "mensagem": "Feedback registrado: previsao rejeitada e corrigida para mes 12 com peso prioritario 3.0.",
  "total_feedbacks_acumulados": 10,
  "feedbacks_para_proximo_retreino": 10,
  "retreino_executado": true,
  "detalhes_retreino": {
    "versao": "v1.2.0",
    "data_hora": "2026-11-23 20:05:01",
    "total_amostras": 609,
    "feedbacks_totais": 10,
    "feedbacks_incorporados": 9,
    "feedbacks_aceitos": 7,
    "feedbacks_corrigidos": 2,
    "feedbacks_sem_correcao": 1
  }
}
```

---

### 3. `POST /api/v1/diagnostico`
Executa o diagnóstico completo integrando as três camadas de IA e gerando o relatório formatado para o agricultor.

**Corpo da Requisição (JSON):**
```json
{
  "area_hectares": 15.0,
  "investimento_inicial": 120000.0,
  "culturas_desejadas": ["Uva de Mesa", "Manga"],
  "mes_evento_inicial": 8,
  "tipo_irrigacao": "Gotejamento"
}
```

**Diagnóstico Exibido na Resposta:**
```text
🌾 Diagnóstico do seu Modelo de Negócio — HarvestPoint R
• ⏳ Tempo Estimado para o Lucro (Payback): 2 anos e 5 meses.
• 💰 Ponto de Equilíbrio: A partir da 2ª safra comercial (ano 2)
• 📅 Previsão do Mês de Colheita: Novembro (Confiança: 82.0%)

💡 Dicas Inteligentes da IA para Maximizar o Lucro:
1. Fluxo de Caixa Imediato: Plante 3 hectares de Melao no primeiro ano enquanto as parreiras de uva e pomar de manga se desenvolvem. Isso antecipara seu retorno financeiro em 8 meses.
2. Alerta de Clima: Na regiao de Juazeiro/Petrolina, agende a poda de producao para agosto para colher na janela de melhores precos de exportacao (outubro a dezembro).

📐 Organização Recomendada dos Lotes:
• Lote 01 (8 ha): Manga Palmer — espacamento 6m x 4m (instalar 4 sensores IoT).
• Lote 02 (4 ha): Uva de Mesa — sistema latada com irrigacao por gotejamento (instalar 2 sensores).
• Lote 03 (3 ha): Cultura de giro rapido / Melao (instalar 1 sensor).
```

---

### 4. `GET /api/v1/status-modelo`
Retorna as métricas de auditoria do modelo de colheita ativo e o histórico completo de versões geradas após retreinos.

---

### 5. Demais Endpoints Utilitários da API
- `GET /`: Metadados do serviço e catálogo de rotas ativas.
- `GET /health`: Healthcheck do servidor Plumber, confirmando a inicialização em memória dos modelos Random Forest.
- `GET /api/v1/culturas`: Retorna a base de conhecimento de culturas calibradas com a Embrapa Semiárido e parâmetros climáticos regionais do Vale do São Francisco.
- `GET /api/v1/exemplo-real`: Executa e retorna imediatamente o diagnóstico completo para o caso de referência (15 ha, Manga e Uva, R$ 120.000).

---

## 📊 Comparativo: Versão Python vs. Versão R

| Funcionalidade | Versão Anterior (Python) | Nova Versão (R) |
| :--- | :--- | :--- |
| **Algoritmo Base** | Decision Tree / RF artesanal simples | **Random Forest (`ranger`)** otimizado em C++ |
| **Alvo da Colheita** | Meses como estimativa pontual | **Classificação Multiclasse (12 meses)** com vetor integral de probabilidades |
| **Níveis de Saída** | Variáveis conforme amostras | **12 níveis fixos garantidos** (`as.character(1:12)`) |
| **Aprendizado Contínuo** | Não implementado | **Feedback Human-in-the-Loop** (Aceite e Rejeição com correção) |
| **Gatilho de Retreino** | Ausente | **Disparo automático configurável a cada 10 feedbacks** |
| **Ponderação de Amostras** | Peso uniforme | **Pesos diferenciados via `case.weights` (1.0 base, 2.0 aceite, 3.0 correção)** |
| **Persistência de Modelos** | Em memória / Pickle básico | **Gravação Atômica (`.rds`)** e registro em `registro_modelos.json` |
| **Testes Automatizados** | Scripts avulsos | **Bateria de testes formais com `testthat`** |

---

## 👥 Autoria e Licença
Desenvolvido pela Equipe **HarvestPoint AgroBusiness AI**.  
Distribuído sob a licença **MIT**.
