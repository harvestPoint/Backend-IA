# HarvestPoint — Backend-IA (Módulo de Data Science e Recomendações)

Microsserviço Python responsável pelo pipeline de ingestão, limpeza e validação de dados climáticos, análise exploratória (EDA) e geração de recomendações interpretáveis de **colheita** e **exportação** para o HarvestPoint (foco inicial em manga e uva no Vale do São Francisco).

---

## 1. Arquitetura do Módulo

```text
Backend-IA/
├── app/
│   ├── __init__.py
│   ├── config.py              # Regras agronômicas configuráveis e limites DHT22
│   ├── schemas.py             # Modelos Pydantic de entrada e saída
│   ├── service.py             # Orquestrador do fluxo completo
│   ├── synthetic.py           # Gerador explícito para demonstração/testes (dados_sinteticos=True)
│   ├── main.py                # API REST FastAPI
│   ├── pipeline/
│   │   ├── ingestion.py       # Indexação e identificação de lacunas estruturais
│   │   ├── cleaning.py        # Limpeza, padronização, deduplicação e log de descartes
│   │   └── preparation.py     # Construção de DataFrame pandas e variáveis derivadas
│   ├── analytics/
│   │   └── exploratory.py     # Estatísticas, séries diárias, comparações e riscos
│   └── recommendations/
│       ├── harvest.py         # Recomendação climática e fenológica auxiliar de colheita
│       └── export.py          # Recomendação integrada de exportação (produção, clima, mercado e logística)
├── tests/
│   ├── helpers.py
│   ├── test_pipeline.py
│   └── test_analise_e_api.py
├── .env.example
├── requirements.txt
└── README.md
```

---

## 2. Bibliotecas Utilizadas

- **FastAPI** e **Uvicorn**: exposição dos endpoints REST e servidor ASGI.
- **Pydantic v2**: validação rigorosa dos contratos de entrada e saída.
- **pandas** e **NumPy**: manipulação tabular, séries temporais diárias, agrupamentos e estatísticas descritivas (média, mediana, desvio padrão, quartis/IQR, amplitude).
- **python-dateutil**: padronização de datas/horários para o fuso `America/Recife`.
- **httpx**: cliente HTTP para testes e integração.

---

## 3. Origem dos Dados

O serviço consome prioritariamente **dados reais** enviados pelo backend Ruby on Rails a partir do PostgreSQL e das APIs públicas já integradas:

- **PostgreSQL (via Rails `AnalisePayloadBuilder`)**: `propriedades`, `culturas`, `lotes`, `historico_cultivos`, `sensores`, `leitura_sensores`, `clima_regioes`, `recomendacao_colheitas` e `preco_mercados`.
- **APIs públicas (via serviços existentes do Rails)**:
  - **Comex Stat (MDIC)**: sazonalidade mensal, meses de pico, principais destinos, preço médio FOB (`US$/kg`), modais de transporte e unidades de saída (`urf`).
  - **Banco Central (PTAX)**: taxa de câmbio para conversão de referência FOB (`US$/kg` -> `R$/kg`).
- **Dados sintéticos (`GET /api/v1/demo/sintetico`)**: utilizados **exclusivamente** para testes e demonstrações quando solicitado, sempre identificados com `origem_dados: "sintetico_demonstracao"` e `dados_sinteticos: true`.

---

## 4. Pipeline de Processamento

1. **Ingestão (`pipeline/ingestion.py`)**: indexa entidades por ID/código, ordena cotações e registra limitações estruturais do schema atual (ausência de `producao_estimada_kg`, `maturacao_brix` e `custos_logisticos`).
2. **Limpeza e Validação (`pipeline/cleaning.py`)**:
   - Descarta valores nulos ou não numéricos em temperatura/umidade (`valor_nulo_ou_invalido`).
   - Padroniza timestamps para `America/Recife` e descarta datas inválidas (`data_invalida`) ou futuras além de 10 minutos (`data_futura`).
   - Valida vínculo `sensor -> lote -> propriedade` (`sensor_nao_cadastrado`, `inconsistencia_sensor_lote`, `inconsistencia_lote_propriedade`).
   - Aplica limites físicos do DHT22 (`-40 a 80 °C`, `0 a 100 %` -> `fora_faixa_fisica_sensor`).
   - Remove duplicidades por `(sensor_id, data_hora)` (`duplicidade_timestamp`).
   - **Diferenciação de extremos vs. erros de medição**:
     - Saltos abruptos (`|ΔT| > 15 °C` ou `|ΔU| > 45 %` em `<= 30 min`) são descartados como falha transitória (`salto_abrupto_erro_sensor`).
     - Valores fora da faixa plausível ao ar livre do Vale do São Francisco (`< 5 °C` ou `> 50 °C`) são descartados como erro de leitura em campo (`extremo_implausivel_medicao`).
     - Extremos climáticos plausíveis (ex.: onda de calor de `39 °C` ou baixa umidade de `25 %`) **são preservados**, marcados com `evento_climatico_extremo = True` e contabilizados em `eventos_extremos_preservados`.
   - Sinaliza possível sensor travado (`>= 6` leituras consecutivas idênticas) em `alertas_qualidade`.
3. **Preparação (`pipeline/preparation.py`)**: gera `DataFrame` pandas com faixas ideais por cultura, flags de conformidade (`dentro_faixa_temp`, `dentro_faixa_umid`, `dentro_faixa_geral`), `dia_local` e `hora_local`.

---

## 5. Regras, Indicadores e Metodologia

### 5.1 Análise Exploratória e Riscos (`analytics/exploratory.py`)
- Calcula média, mínima, máxima, mediana, desvio padrão e amplitude de temperatura e umidade.
- Gera série temporal diária e identifica dias atípicos via desvio estatístico (`|z| >= 1,8`), critério IQR (`1,5 × AIQ`), amplitude diária `>= 14 °C` ou picos climáticos.
- Identifica riscos configuráveis por espécie (`app/config.py`):
  - **Manga** (referência Embrapa Semiárido, *Cultivo da Mangueira*): ótimo `24–30 °C`; risco de estresse térmico (`>= 38 °C`), risco de antracnose (`umidade >= 75 %` com `22–32 °C`) e estresse hídrico (`umidade <= 35 %`).
  - **Uva** (referência Embrapa Semiárido, *Cultivo da Videira*): ótimo `20–30 °C`; risco de queima de bagas (`>= 35 °C`), risco de míldio (`umidade >= 70 %` com `18–28 °C`), amplitude elevada (`>= 13 °C`).
  - *Nota:* os limiares numéricos de alerta e percentuais de janela possuem caráter **auxiliar/experimental** e podem ser sobrescritos via `HARVESTPOINT_IA_REGRAS_JSON`.

### 5.2 Recomendação de Colheita (`recommendations/harvest.py`)
- Classifica cada lote em `favoravel`, `atencao` ou `desfavoravel` com base no progresso do ciclo (`data_plantio` vs. `ciclo_medio_dias`), histórico climático, leituras recentes (72 h), riscos ativos, previsão de chuva (`clima_regioes`) e suficiência amostral (mínimo padrão de 6 leituras válidas).
- **Importante:** `determina_maturacao_real` é sempre `false` quando não há métricas agronômicas de maturação (°Brix, firmeza, matéria seca). O módulo informa explicitamente que a recomendação é auxiliar climática/fenológica.

### 5.3 Recomendação de Exportação (`recommendations/export.py`)
- Combina cultura, área/produção disponível, janela de colheita, sazonalidade e destinos do Comex Stat, cotações locais (`preco_mercados`), FOB/PTAX e modais/saídas logísticas.
- Quando faltam produção estimada em kg, custos de frete ou prazos de trânsito (ausentes no schema atual do PostgreSQL), **não inventa valores**: preenche `custo_estimado: null`, `prazo_estimado_dias: null`, `recomendacao_incompleta: true` e lista todas as lacunas em `informacoes_ausentes`.

---

## 6. Limitações Conhecidas

1. O banco PostgreSQL atual não armazena °Brix/firmeza/matéria seca; a colheita não comprova maturação fisiológica do fruto.
2. O banco atual não armazena produtividade estimada (kg/t) por lote — apenas área (`ha`).
3. O banco atual não possui tabelas de custos logísticos/frete nem prazos de trânsito por rota; recomendações de exportação retornam `incompleta` até que esses dados sejam fornecidos.
4. A indisponibilidade das APIs públicas (Comex Stat / Banco Central) limita a visão de destinos, FOB e câmbio quando não houver cache prévio no Rails.

---

## 7. Endpoints REST

### Serviço Python (`Backend-IA` — padrão `http://localhost:8000`)

Todos os endpoints (exceto `/health`) aceitam o cabeçalho opcional `X-Service-Token` quando `BACKEND_IA_TOKEN` está definido.

| Método | Rota | Descrição | Códigos HTTP |
|--------|------|-----------|--------------|
| `GET` | `/health` | Status do serviço e configuração de fuso/auth | `200` |
| `POST` | `/api/v1/pipeline/validar` | Executa ingestão e limpeza retornando auditoria de descartes | `200`, `401`, `422` |
| `POST` | `/api/v1/analise/clima` | Retorna qualidade dos dados + análise exploratória climática | `200`, `401`, `422` |
| `POST` | `/api/v1/recomendacoes/colheita` | Retorna recomendações de colheita por lote | `200`, `401`, `422` |
| `POST` | `/api/v1/recomendacoes/exportacao` | Retorna recomendações de exportação por lote | `200`, `401`, `422` |
| `POST` | `/api/v1/analise/completa` | Executa pipeline completo (clima + colheita + exportação) | `200`, `401`, `422` |
| `GET` | `/api/v1/demo/sintetico` | Executa análise completa com dataset sintético rotulado | `200`, `401` |

### Integração no Backend Rails (`http://localhost:3333`)

Exige autenticação via `Authorization: Bearer <token>` e respeita RBAC (`PRODUTOR` vs `TECNICO`).

| Método | Rota | Parâmetros Query | Descrição | Códigos HTTP |
|--------|------|------------------|-----------|--------------|
| `GET` | `/api/inteligencia/saude` | — | Verifica conectividade do Rails com o Backend-IA | `200`, `401`, `503` |
| `GET` | `/api/inteligencia/analise` | `propriedade_id`, `cultura_id`, `lote_id`, `dias`, `data_inicio`, `data_fim`, `modo=sintetico` | Orquestra dados autorizados do PostgreSQL/ComexStat e retorna análise completa | `200`, `401`, `404`, `503` |

### Exemplo de Entrada (`POST /api/v1/analise/completa`)

```json
{
  "propriedades": [{ "id": 1, "nome": "Fazenda Boa Vista", "municipio": "Petrolina - PE" }],
  "culturas": [{ "id": 1, "nome": "Manga Palmer", "ciclo_medio_dias": 120, "temperatura_min": 22.0, "temperatura_max": 36.0, "umidade_min": 40.0, "umidade_max": 70.0 }],
  "lotes": [{ "id": 10, "nome": "Lote A1 - Manga", "propriedade_id": 1, "cultura_id": 1, "area": 85.0, "data_plantio": "2026-09-01" }],
  "sensores": [{ "id": 100, "codigo": "24:6F:28:AB:CD:01", "lote_id": 10, "status": "ATIVO" }],
  "leituras": [{ "id": 1, "sensor_id": 100, "temperatura": 29.4, "umidade": 54.0, "data_hora": "2026-12-08T10:00:00-03:00" }],
  "filtros": { "lote_id": 10, "dias": 30 },
  "origem_dados": "banco_rails"
}
```

### Exemplo Resumido de Saída

```json
{
  "data_analise": "2026-12-08T12:00:00-03:00",
  "origem_dados": "banco_rails",
  "dados_sinteticos": false,
  "qualidade_dados": {
    "total_leituras_recebidas": 1,
    "total_leituras_validas": 1,
    "total_leituras_descartadas": 0,
    "taxa_aproveitamento_pct": 100.0
  },
  "analise_climatica": {
    "temperatura": { "media": 29.4, "minima": 29.4, "maxima": 29.4 },
    "umidade": { "media": 54.0, "minima": 54.0, "maxima": 54.0 },
    "riscos_identificados": []
  },
  "recomendacoes_colheita": [
    {
      "lote_id": 10,
      "classificacao": "atencao",
      "determina_maturacao_real": false,
      "dados_suficientes": false
    }
  ],
  "recomendacoes_exportacao": [
    {
      "lote_id": 10,
      "compatibilidade": "incompleta",
      "recomendacao_incompleta": true
    }
  ]
}
```

---

## 8. Variáveis de Ambiente

| Serviço | Variável | Padrão | Descrição |
|---------|----------|--------|-----------|
| `Backend-IA` | `PORT` | `8000` | Porta HTTP do Uvicorn |
| `Backend-IA` | `HARVESTPOINT_IA_TIMEZONE` | `America/Recife` | Fuso de padronização das leituras |
| `Backend-IA` | `BACKEND_IA_TOKEN` | _(vazio)_ | Token compartilhado em `X-Service-Token` |
| `Backend-IA` | `HARVESTPOINT_IA_REGRAS_JSON` | _(vazio)_ | JSON para sobrescrever regras agronômicas |
| `Backend Rails` | `BACKEND_IA_URL` | `http://localhost:8000` | URL base do serviço Python |
| `Backend Rails` | `BACKEND_IA_TOKEN` | _(vazio)_ | Mesmo token enviado ao Python em `X-Service-Token` |

---

## 9. Execução Local e Testes

### Subir o serviço Python (`Backend-IA`)

```powershell
cd Backend-IA
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Executar os testes Python

```powershell
cd Backend-IA
python -m unittest discover -s tests -v
```
