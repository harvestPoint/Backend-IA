#' @title Servico Orquestrador do Planejamento Agricola (HarvestPoint R)
#' @description Integra todos os modelos de Inteligencia Artificial baseados em Random Forest:
#'   1. Previsao do Mes de Colheita da Safra e Matriz de Confianca (ranger);
#'   2. Regressao de Payback e Lucro Liquido Anual (ranger);
#'   3. Classificacao Probabilistica de Viabilidade Economica (ranger);
#'   4. Heuristica de Zoneamento Agronomico e Alocacao de Sensores IoT ESP-32.
#' @author Equipe HarvestPoint R
#' @encoding UTF-8

if (!exists("treinar_modelo_colheita")) {
  caminho_base <- if (exists("sys.frame")) dirname(sys.frame(1)$ofile) else "R"
  source(file.path(caminho_base, "dados_embrapa.R"), local = TRUE)
  source(file.path(caminho_base, "simulador_agronomico.R"), local = TRUE)
  source(file.path(caminho_base, "modelo_colheita_rf.R"), local = TRUE)
  source(file.path(caminho_base, "modelo_payback_rf.R"), local = TRUE)
  source(file.path(caminho_base, "modelo_viabilidade_rf.R"), local = TRUE)
  source(file.path(caminho_base, "otimizador_zoneamento.R"), local = TRUE)
  source(file.path(caminho_base, "motor_feedback.R"), local = TRUE)
}

#' Motor Central de Inteligencia Artificial HarvestPoint R
#'
#' @description Estrutura de ambiente (Closure/R6-like) que mantem em memoria os modelos
#'   Random Forest aquecidos e prontos para inferencia rapida.
#'
#' @return Lista de funcoes publicas do motor de IA.
#' @export
criar_motor_ia <- function(dir_modelos = "modelos", dir_dados = "dados") {
  garantir_diretorios(dir_dados, dir_modelos)

  # Estado interno
  modelo_colheita <- NULL
  modelo_payback <- NULL
  modelo_viabilidade <- NULL
  inicializado <- FALSE

  inicializar <- function(forcar_retreino = FALSE) {
    caminho_colheita_rds <- file.path(dir_modelos, "modelo_colheita_rf.rds")

    # 1. Carregar ou treinar Modelo de Colheita
    if (!forcar_retreino && file.exists(caminho_colheita_rds)) {
      tryCatch({
        modelo_colheita <<- readRDS(caminho_colheita_rds)
        message("[INFO] Modelo de colheita carregado com sucesso do disco.")
      }, error = function(e) {
        warning("[AVISO] Falha ao ler modelo salvo. Treinando novo modelo...")
        modelo_colheita <<- treinar_modelo_colheita()
        salvar_rds_atomico(modelo_colheita, caminho_colheita_rds)
      })
    } else {
      message("[INFO] Treinando modelo inicial de colheita...")
      modelo_colheita <<- treinar_modelo_colheita()
      salvar_rds_atomico(modelo_colheita, caminho_colheita_rds)
    }

    # 2. Carregar ou treinar Modelo de Payback
    caminho_payback_rds <- file.path(dir_modelos, "modelo_payback_rf.rds")
    if (!forcar_retreino && file.exists(caminho_payback_rds)) {
      modelo_payback <<- readRDS(caminho_payback_rds)
    } else {
      modelo_payback <<- treinar_modelo_payback()
      salvar_rds_atomico(modelo_payback, caminho_payback_rds)
    }

    # 3. Carregar ou treinar Modelo de Viabilidade
    caminho_viabilidade_rds <- file.path(dir_modelos, "modelo_viabilidade_rf.rds")
    if (!forcar_retreino && file.exists(caminho_viabilidade_rds)) {
      modelo_viabilidade <<- readRDS(caminho_viabilidade_rds)
    } else {
      modelo_viabilidade <<- treinar_modelo_viabilidade()
      salvar_rds_atomico(modelo_viabilidade, caminho_viabilidade_rds)
    }

    inicializado <<- TRUE
    return(TRUE)
  }

  processar_planejamento <- function(
    area_hectares,
    investimento_inicial,
    culturas_desejadas,
    mes_evento_inicial = 8,
    tipo_irrigacao = "Gotejamento",
    regiao = "Vale do Sao Francisco"
  ) {
    if (!inicializado) inicializar()

    area_hectares <- as.numeric(area_hectares)
    investimento_inicial <- as.numeric(investimento_inicial)
    mes_evento_inicial <- as.integer(mes_evento_inicial)

    cultura_principal <- normalizar_identificador_cultura(culturas_desejadas[1])

    # 1. Execucao da Previsao do Mes de Colheita
    entrada_colheita <- list(
      cultura = cultura_principal,
      mes_evento_inicial = mes_evento_inicial,
      area_ha = area_hectares,
      tipo_irrigacao = tipo_irrigacao
    )
    res_colheita <- prever_mes_colheita(modelo_colheita, entrada_colheita)

    # 2. Execucao da Regressao Financeira (Payback & Lucro Pleno)
    res_financeiro <- prever_payback_financeiro(
      modelo_payback,
      area_total = area_hectares,
      investimento_inicial = investimento_inicial,
      culturas = culturas_desejadas
    )

    # 3. Execucao da Classificacao de Viabilidade
    res_viabilidade <- classificar_viabilidade(
      modelo_viabilidade,
      area_total = area_hectares,
      investimento_inicial = investimento_inicial,
      culturas = culturas_desejadas
    )

    # 4. Execucao do Zoneamento Agronomico e Sensores IoT ESP-32
    res_zoneamento <- otimizar_zoneamento(
      area_total = area_hectares,
      culturas = culturas_desejadas,
      tipo_irrigacao_usuario = tipo_irrigacao
    )

    # Formatacao textual do relatorio para o agricultor
    linhas_lotes <- character()
    for (l in res_zoneamento$lotes) {
      sensores_texto <- if (l$sensores_iot > 1) {
        sprintf("instalar %d sensores", l$sensores_iot)
      } else {
        sprintf("instalar %d sensor", l$sensores_iot)
      }
      if (l$lote == "Lote 01") sensores_texto <- paste0(sensores_texto, " IoT")
      linhas_lotes <- c(linhas_lotes, sprintf("• %s (%.0f ha): %s (%s).", l$lote, l$area_ha, l$detalhes, sensores_texto))
    }

    dicas_formatadas <- character()
    for (i in seq_along(res_zoneamento$dicas_inteligentes[1:2])) {
      dicas_formatadas <- c(dicas_formatadas, sprintf("%d. %s", i, res_zoneamento$dicas_inteligentes[i]))
    }

    relatorio_texto <- paste(
      "🌾 Diagnóstico do seu Modelo de Negócio — HarvestPoint R",
      sprintf("• ⏳ Tempo Estimado para o Lucro (Payback): %s.", res_financeiro$tempo_estimado_payback),
      sprintf("• 💰 Ponto de Equilíbrio: %s", res_financeiro$ponto_equilibrio),
      sprintf("• 📅 Previsão do Mês de Colheita: %s (Confiança: %.1f%%)", res_colheita$mes_previsto_nome, res_colheita$confianca * 100),
      "",
      "💡 Dicas Inteligentes da IA para Maximizar o Lucro:",
      paste(dicas_formatadas, collapse = "\n"),
      "",
      "📐 Organização Recomendada dos Lotes:",
      paste(linhas_lotes, collapse = "\n"),
      sep = "\n"
    )

    list(
      sucesso = TRUE,
      nome_ia = "HarvestPoint AgroBusiness AI (Versao R / Random Forest)",
      versao_ia = if (!is.null(modelo_colheita$versao)) modelo_colheita$versao else "v1.0.0",
      entrada = list(
        area_hectares = area_hectares,
        investimento_inicial = investimento_inicial,
        culturas_desejadas = culturas_desejadas,
        mes_evento_inicial = mes_evento_inicial,
        tipo_irrigacao = tipo_irrigacao,
        regiao = regiao
      ),
      diagnostico_exibicao = relatorio_texto,
      previsao_colheita = res_colheita,
      camada_1_regressao = res_financeiro,
      camada_2_classificacao = res_viabilidade,
      camada_3_zoneamento = res_zoneamento
    )
  }

  obter_modelo_colheita <- function() {
    if (!inicializado) inicializar()
    modelo_colheita
  }

  recarregar_modelo_colheita <- function() {
    caminho_colheita_rds <- file.path(dir_modelos, "modelo_colheita_rf.rds")
    if (file.exists(caminho_colheita_rds)) {
      modelo_colheita <<- readRDS(caminho_colheita_rds)
      return(TRUE)
    }
    return(FALSE)
  }

  list(
    inicializar = inicializar,
    processar_planejamento = processar_planejamento,
    obter_modelo_colheita = obter_modelo_colheita,
    recarregar_modelo_colheita = recarregar_modelo_colheita
  )
}
