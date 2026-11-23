#' @title Modelo Random Forest para Classificacao de Viabilidade Economica
#' @description Implementa um classificador Random Forest probabilistico (via `ranger`)
#'   para rotular a viabilidade do investimento agricola em quatro faixas de risco/retorno:
#'   "Alto Risco", "Moderado", "Equilibrado" e "Alta Rentabilidade".
#' @author Equipe HarvestPoint R
#' @encoding UTF-8

if (!exists("gerar_dataset_financeiro")) {
  caminho_base <- if (exists("sys.frame")) dirname(sys.frame(1)$ofile) else "R"
  source(file.path(caminho_base, "dados_embrapa.R"), local = TRUE)
  source(file.path(caminho_base, "simulador_agronomico.R"), local = TRUE)
}

#' Treinar Modelo de Viabilidade com Random Forest
#'
#' @description Ajusta o classificador com matriz de probabilidades de classes.
#'
#' @param dados_treino data.frame de treino. Se NULL, gerado automaticamente.
#' @param n_arvores Numero de arvores (padrao: 80).
#' @param seed Semente aleatoria.
#'
#' @return Objeto estruturado da classe `modelo_viabilidade_rf`.
#' @export
treinar_modelo_viabilidade <- function(dados_treino = NULL, n_arvores = 80, seed = 42) {
  if (is.null(dados_treino)) {
    dados_treino <- gerar_dataset_financeiro(n_amostras = 350, seed = seed)
  }

  classes_viabilidade <- c("Alto Risco", "Moderado", "Equilibrado", "Alta Rentabilidade")
  dados_treino$classe_viabilidade <- factor(dados_treino$classe_viabilidade, levels = classes_viabilidade)

  if (requireNamespace("ranger", quietly = TRUE)) {
    rf_viabilidade <- ranger::ranger(
      classe_viabilidade ~ area_total + investimento_inicial + custo_implantacao_ha +
        codigo_cultura + historico_preco_mercado + risco_climatico,
      data = dados_treino,
      num.trees = n_arvores,
      probability = TRUE,
      seed = seed,
      verbose = FALSE
    )
  } else {
    warning("[ALERTA] Pacote 'ranger' nao encontrado. Utilizando classificador heuristico.")
    rf_viabilidade <- list(tipo = "heuristico_viabilidade")
  }

  estrutura <- list(
    rf_viabilidade = rf_viabilidade,
    classes = classes_viabilidade,
    data_treino = Sys.time()
  )
  class(estrutura) <- "modelo_viabilidade_rf"
  return(estrutura)
}

#' Classificar Viabilidade Economica da Fazenda
#'
#' @description Estima a classe de viabilidade e as probabilidades associadas.
#'
#' @param objeto_modelo Objeto da classe `modelo_viabilidade_rf`.
#' @param area_total Area em hectares.
#' @param investimento_inicial Capital inicial em R$.
#' @param culturas Vetor de culturas.
#' @param risco_climatico Risco climatico regional.
#'
#' @return Lista contendo classe_viabilidade, probabilidades por classe e fatores do diagnostico.
#' @export
classificar_viabilidade <- function(
  objeto_modelo,
  area_total,
  investimento_inicial,
  culturas,
  risco_climatico = 0.20
) {
  sim <- simular_cenario_economico(
    area_total = area_total,
    investimento_inicial = investimento_inicial,
    culturas = culturas,
    risco_climatico = risco_climatico
  )

  cod_cultura <- codificar_cultura(paste(culturas, collapse = " "))
  preco_base <- 5.0

  df_entrada <- data.frame(
    area_total = as.numeric(area_total),
    investimento_inicial = as.numeric(investimento_inicial),
    custo_implantacao_ha = as.numeric(sim$custo_implantacao_ha),
    codigo_cultura = as.numeric(cod_cultura),
    historico_preco_mercado = as.numeric(preco_base),
    risco_climatico = as.numeric(risco_climatico)
  )

  classes_alvo <- c("Alto Risco", "Moderado", "Equilibrado", "Alta Rentabilidade")

  if (inherits(objeto_modelo$rf_viabilidade, "ranger")) {
    pred_obj <- stats::predict(objeto_modelo$rf_viabilidade, data = df_entrada)
    matriz_prob <- pred_obj$predictions

    probs_lista <- list()
    for (cls in classes_alvo) {
      probs_lista[[cls]] <- if (cls %in% colnames(matriz_prob)) round(matriz_prob[1, cls], 4) else 0.0
    }
    classe_vencedora <- names(which.max(unlist(probs_lista)))
  } else {
    classe_vencedora <- sim$classe_viabilidade
    probs_lista <- list(
      "Alto Risco" = if (classe_vencedora == "Alto Risco") 0.85 else 0.05,
      "Moderado" = if (classe_vencedora == "Moderado") 0.85 else 0.05,
      "Equilibrado" = if (classe_vencedora == "Equilibrado") 0.85 else 0.05,
      "Alta Rentabilidade" = if (classe_vencedora == "Alta Rentabilidade") 0.85 else 0.05
    )
  }

  fatores <- list(
    cobertura_capital_proprio = round((investimento_inicial / (sim$custo_implantacao_total + 1e-5)) * 100, 1),
    estrategia_giro_rapido = if (sim$area_giro > 0) "Consorcio com cultura de giro rapido (liquidez inicial)" else "Sem cultura temporaria de giro rapido",
    sensibilidade_climatica = sprintf("%.0f%% de risco parametrizado", risco_climatico * 100)
  )

  list(
    classe_viabilidade = classe_vencedora,
    probabilidades = probs_lista,
    fatores_diagnostico = fatores
  )
}
