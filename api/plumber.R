# ==============================================================================
# HarvestPoint AgroBusiness AI - API RESTful em R (Plumber)
# ==============================================================================
# Endpoints para previsao agronomica, retreino continuo supervisionado,
# diagnostico economico e alocacao de sensores IoT no Semiarido brasileiro.
# ==============================================================================

# Carregar modulos do sistema em R
caminho_r <- file.path(".", "R")
if (!dir.exists(caminho_r)) caminho_r <- file.path("..", "R")

source(file.path(caminho_r, "dados_embrapa.R"))
source(file.path(caminho_r, "simulador_agronomico.R"))
source(file.path(caminho_r, "modelo_colheita_rf.R"))
source(file.path(caminho_r, "modelo_payback_rf.R"))
source(file.path(caminho_r, "modelo_viabilidade_rf.R"))
source(file.path(caminho_r, "otimizador_zoneamento.R"))
source(file.path(caminho_r, "motor_feedback.R"))
source(file.path(caminho_r, "planejador_fazenda.R"))

# Inicializar motor central de IA em memoria
motor_ia <- criar_motor_ia(dir_modelos = "modelos", dir_dados = "dados")
motor_ia$inicializar()

#* @apiTitle HarvestPoint AgroBusiness AI (Backend R)
#* @apiDescription API RESTful em R com Random Forest (ranger) para Previsao de Colheita, Retreinamento Continuo e Planejamento Agricola.
#* @apiVersion 1.0.0
#* @apiContact list(name = "Equipe HarvestPoint R", email = "suporte@harvestpoint.ag")

#* Habilitar CORS para aplicacoes Web/Mobile (React, Vue, Flutter)
#* @filter cors
function(req, res) {
  res$setHeader("Access-Control-Allow-Origin", "*")
  res$setHeader("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
  res$setHeader("Access-Control-Allow-Headers", "Content-Type, Authorization")
  if (req$REQUEST_METHOD == "OPTIONS") {
    res$status <- 200
    return(list())
  }
  plumber::forward()
}

#* Rota Raiz - Informacoes do Servico
#* @get /
#* @serializer json
function() {
  list(
    status = "online",
    servico = "HarvestPoint AgroBusiness AI (Plumber R)",
    versao = "1.0.0",
    docs = "/__docs__/",
    endpoints_principais = list(
      previsao_colheita = "/api/v1/prever-colheita",
      feedback_agricultor = "/api/v1/feedback-colheita",
      diagnostico_completo = "/api/v1/diagnostico",
      exemplo_real = "/api/v1/exemplo-real",
      culturas = "/api/v1/culturas",
      status_modelo = "/api/v1/status-modelo"
    )
  )
}

#* Verificacao de Integridade (Healthcheck)
#* @get /health
#* @serializer json
function() {
  list(
    status = "healthy",
    motor_inicializado = TRUE,
    algoritmo = "Random Forest (ranger)",
    data_hora = as.character(Sys.time())
  )
}

#* Listagem de Culturas Calibradas pela Embrapa Semiarido
#* @get /api/v1/culturas
#* @serializer json
function() {
  list(
    clima_regional = obter_clima_semiarido(),
    culturas = obter_informacoes_culturas()
  )
}

#* Previsao do Mes de Colheita da Safra com Distribuicao de Probabilidades
#* @post /api/v1/prever-colheita
#* @serializer json
function(req, res) {
  corpo <- jsonlite::fromJSON(req$postBody, simplifyVector = TRUE)
  
  if (is.null(corpo$cultura) || is.null(corpo$mes_evento_inicial)) {
    res$status <- 400
    return(list(sucesso = FALSE, erro = "Campos obrigatorios: 'cultura' e 'mes_evento_inicial' (1 a 12)."))
  }

  modelo_atual <- motor_ia$obter_modelo_colheita()
  resultado <- prever_mes_colheita(modelo_atual, corpo)
  return(resultado)
}

#* Registrar Feedback do Agricultor (Aceite / Rejeicao) e Disparar Retreino a cada 10 registros
#* @post /api/v1/feedback-colheita
#* @serializer json
function(req, res) {
  corpo <- jsonlite::fromJSON(req$postBody, simplifyVector = TRUE)

  if (is.null(corpo$mes_previsto) || is.null(corpo$aceito)) {
    res$status <- 400
    return(list(sucesso = FALSE, erro = "Campos obrigatorios: 'mes_previsto' e 'aceito' (TRUE/FALSE)."))
  }

  dados_lavoura <- if (!is.null(corpo$dados_entrada)) corpo$dados_entrada else corpo

  resultado_fb <- registrar_feedback_agricultor(
    dados_entrada = dados_lavoura,
    mes_previsto = corpo$mes_previsto,
    aceito = corpo$aceito,
    mes_corrigido = corpo$mes_corrigido,
    id_feedback = corpo$id_feedback,
    gatilho_retreino = if (!is.null(corpo$gatilho_retreino)) as.integer(corpo$gatilho_retreino) else 10,
    dir_dados = "dados",
    dir_modelos = "modelos"
  )

  # Se o retreino foi executado, recarregar o novo modelo em memoria
  if (isTRUE(resultado_fb$retreino_executado)) {
    motor_ia$recarregar_modelo_colheita()
  }

  return(resultado_fb)
}

#* Diagnostico Completo da Fazenda (Colheita, Payback, Viabilidade e Zoneamento IoT)
#* @post /api/v1/diagnostico
#* @serializer json
function(req, res) {
  corpo <- jsonlite::fromJSON(req$postBody, simplifyVector = TRUE)

  if (is.null(corpo$area_hectares) || is.null(corpo$investimento_inicial) || is.null(corpo$culturas_desejadas)) {
    res$status <- 400
    return(list(sucesso = FALSE, erro = "Campos obrigatorios: 'area_hectares', 'investimento_inicial' e 'culturas_desejadas'."))
  }

  resultado <- motor_ia$processar_planejamento(
    area_hectares = corpo$area_hectares,
    investimento_inicial = corpo$investimento_inicial,
    culturas_desejadas = corpo$culturas_desejadas,
    mes_evento_inicial = if (!is.null(corpo$mes_evento_inicial)) corpo$mes_evento_inicial else 8,
    tipo_irrigacao = if (!is.null(corpo$tipo_irrigacao)) corpo$tipo_irrigacao else "Gotejamento",
    regiao = if (!is.null(corpo$regiao)) corpo$regiao else "Vale do Sao Francisco"
  )

  return(resultado)
}

#* Exemplo Real de Diagnostico do Caso de Teste (15 ha, Manga e Uva, R$ 120.000)
#* @get /api/v1/exemplo-real
#* @serializer json
function() {
  motor_ia$processar_planejamento(
    area_hectares = 15.0,
    investimento_inicial = 120000.0,
    culturas_desejadas = c("Uva de Mesa", "Manga"),
    mes_evento_inicial = 8
  )
}

#* Consultar Historico de Versoes e Metadados do Modelo de Colheita
#* @get /api/v1/status-modelo
#* @serializer json
function() {
  caminho_registro <- file.path("modelos", "registro_modelos.json")
  registro <- list()
  if (file.exists(caminho_registro)) {
    registro <- jsonlite::fromJSON(caminho_registro, simplifyVector = FALSE)
  }

  historico_fb <- carregar_historico_feedback("dados")
  modelo_atual <- motor_ia$obter_modelo_colheita()

  list(
    versao_ativa = if (!is.null(modelo_atual$versao)) modelo_atual$versao else "v1.0.0",
    data_treinamento = as.character(modelo_atual$data_treinamento),
    total_feedbacks_acumulados = nrow(historico_fb),
    feedbacks_aceitos = sum(historico_fb$aceito == TRUE),
    feedbacks_corrigidos = sum(!is.na(historico_fb$mes_corrigido)),
    feedbacks_rejeitados_sem_correcao = sum(historico_fb$aceito == FALSE & is.na(historico_fb$mes_corrigido)),
    historico_versoes = registro
  )
}
