# Integração com Ruby on Rails (`Api::RecomendacoesController`)

Este guia documenta como o backend principal em **Ruby on Rails** (`Api::RecomendacoesController`, `RecomendacaoColheita`, `Lote`, `Cultura`, `HistoricoCultivo` e `LeituraSensor`) consome o microsserviço Python (`Backend-IA` em FastAPI) mantendo **fallback seguro** caso o serviço de ML esteja indisponível.

---

## 1. Mapeamento de Conceitos (Rails ↔ Python)

| Conceito no Rails | Campo enviado ao Python | Retorno do Python | Uso no `RecomendacaoColheita` |
| :--- | :--- | :--- | :--- |
| `Lote#id` | `lote_id` | `lote_id` | Rastreabilidade da predição |
| `Cultura#nome` | `cultura` | `cultura` | Normalizado (`manga`, `uva`, `melao`, `tomate`) |
| `HistoricoCultivo#data_plantio` | `data_plantio` (`YYYY-MM-DD`) | `mes_evento_inicial`, `data_inicio`, `data_fim` | Preenche `data_inicio` e `data_fim` (janela de 7 dias) |
| `Cultura#ciclo_medio_dias` | `ciclo_medio_dias` | — | Feature numérica de duração fenológica |
| `Lote#area_ha` | `area_ha` | — | Feature de escala produtiva |
| `LeituraSensor#temperatura` | `temperatura` | — | Última leitura térmica do lote |
| `LeituraSensor#umidade` | `umidade` | — | Última leitura hídrica do lote |
| Mês previsto | — | `mes_colheita` (`1..12`), `nome_mes_colheita`, `probabilidades_por_mes` | Exibição no frontend / registro para feedback |
| Confiança | — | `grau_confianca` (`0.0..1.0`) e `confianca_percentual` (`0..100`) | Persistido em `RecomendacaoColheita#grau_confianca` |

---

## 2. Cliente HTTP em Ruby (`app/services/ml_colheita_client.rb`)

Exemplo utilizando `Net::HTTP` da biblioteca padrão do Ruby, com timeouts curtos (`open_timeout = 2s`, `read_timeout = 5s`) para nunca travar requisições do Rails:

```ruby
# app/services/ml_colheita_client.rb
require "net/http"
require "json"
require "uri"

class MlColheitaClient
  BASE_URL = ENV.fetch("ML_COLHEITA_URL", "http://127.0.0.1:8000")

  def self.prever_colheita(payload)
    post_json("/api/v1/prever-colheita", payload)
  end

  def self.registrar_feedback(payload)
    post_json("/api/v1/feedback-colheita", payload)
  end

  def self.post_json(path, payload)
    uri = URI.join(BASE_URL, path)
    http = Net::HTTP.new(uri.host, uri.port)
    http.use_ssl = (uri.scheme == "https")
    http.open_timeout = 2
    http.read_timeout = 5

    request = Net::HTTP::Post.new(uri.request_uri, "Content-Type" => "application/json")
    request.body = payload.to_json

    response = http.request(request)
    return nil unless response.is_a?(Net::HTTPSuccess)

    JSON.parse(response.body)
  rescue StandardError => e
    Rails.logger.warn("[MlColheitaClient] Falha ao chamar #{path}: #{e.class} - #{e.message}")
    nil
  end
end
```

---

## 3. Exemplo de Integração no `Api::RecomendacoesController`

### A. Fluxo `gerar` (com fallback determinístico local)

```ruby
# POST /api/recomendacoes/gerar
def gerar
  lote = lotes_visiveis.find(params[:lote_id])
  historico = lote.historico_cultivos.order(data_plantio: :desc).first!
  cultura = historico.cultura
  ultima_leitura = lote.leitura_sensors.order(created_at: :desc).first

  payload_ml = {
    lote_id: lote.id,
    cultura: cultura.nome,
    data_plantio: historico.data_plantio&.strftime("%Y-%m-%d"),
    ciclo_medio_dias: cultura.ciclo_medio_dias,
    area_ha: lote.area_ha,
    temperatura: ultima_leitura&.temperatura,
    umidade: ultima_leitura&.umidade
  }.compact

  predicao_ml = MlColheitaClient.prever_colheita(payload_ml)

  if predicao_ml&.dig("sucesso")
    data_inicio = Date.parse(predicao_ml["data_inicio"])
    data_fim = Date.parse(predicao_ml["data_fim"])
    grau_confianca = predicao_ml["grau_confianca"] # ou predicao_ml["confianca_percentual"] se a coluna usar 0..100
  else
    # Fallback seguro caso o microsserviço Python esteja offline ou exceda timeout
    data_inicio = historico.data_plantio + cultura.ciclo_medio_dias.days
    data_fim = data_inicio + 6.days
    grau_confianca = calcular_confianca_fallback(ultima_leitura)
  end

  @recomendacao = RecomendacaoColheita.create!(
    lote: lote,
    data_inicio: data_inicio,
    data_fim: data_fim,
    grau_confianca: grau_confianca,
    status: "PENDENTE"
  )

  render json: {
    data: @recomendacao.as_json_public,
    ia: predicao_ml # nil em caso de fallback; contém mes_colheita e probabilidades_por_mes quando ativo
  }, status: :created
end
```

### B. Fluxo `aceitar` e `rejeitar` (envio de feedback contínuo)

```ruby
# POST /api/recomendacoes/:id/aceitar
def aceitar
  @recomendacao = recomendacoes_visiveis.find(params[:id])
  @recomendacao.aceitar!

  enviar_feedback_ml(@recomendacao, aceito: true)

  render json: { data: @recomendacao.as_json_public }, status: :ok
end

# POST /api/recomendacoes/:id/rejeitar
def rejeitar
  @recomendacao = recomendacoes_visiveis.find(params[:id])
  @recomendacao.rejeitar!

  mes_corrigido = params[:mes_corrigido].presence&.to_i
  enviar_feedback_ml(@recomendacao, aceito: false, mes_corrigido: mes_corrigido)

  render json: { data: @recomendacao.as_json_public }, status: :ok
end

private

def enviar_feedback_ml(recomendacao, aceito:, mes_corrigido: nil)
  lote = recomendacao.lote
  historico = lote.historico_cultivos.order(data_plantio: :desc).first
  ultima_leitura = lote.leitura_sensors.order(created_at: :desc).first

  MlColheitaClient.registrar_feedback(
    recomendacao_id: recomendacao.id,
    mes_previsto: recomendacao.data_inicio.month,
    aceito: aceito,
    mes_corrigido: mes_corrigido,
    dados_entrada: {
      lote_id: lote.id,
      cultura: historico&.cultura&.nome || "manga",
      data_plantio: historico&.data_plantio&.strftime("%Y-%m-%d"),
      mes_evento_inicial: historico&.data_plantio&.month || recomendacao.data_inicio.month,
      ciclo_medio_dias: historico&.cultura&.ciclo_medio_dias,
      area_ha: lote.area_ha,
      temperatura: ultima_leitura&.temperatura,
      umidade: ultima_leitura&.umidade
    }.compact
  )
end
```

> [!TIP]
> Em produção, `enviar_feedback_ml` pode ser enfileirado em um *ActiveJob* assíncrono (`FeedbackMlJob.perform_later(...)`) para que o retreinamento a cada 10 feedbacks no serviço Python nunca adicione latência ao endpoint de aceite/rejeição do Rails.
