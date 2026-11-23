#' @title Modelo Random Forest para Regressao Financeira e Payback
#' @description Implementa dois ensembles Random Forest (via `ranger`) para prever
#'   o tempo de retorno do investimento (Payback em anos) e o Lucro Liquido Anual
#'   no ano de maturidade plena da fazenda.
#' @author Equipe HarvestPoint R
#' @encoding UTF-8

if (!exists("gerar_dataset_financeiro")) {
  caminho_base <- if (exists("sys.frame")) dirname(sys.frame(1)$ofile) else "R"
  source(file.path(caminho_base, "dados_embrapa.R"), local = TRUE)
  source(file.path(caminho_base, "simulador_agronomico.R"), local = TRUE)
}

#' Treinar Modelos Random Forest de Payback e Lucro
#'
#' @description Ajusta modelos de regressao florestal para estimar payback e faturamento liquido.
#'
#' @param dados_treino data.frame de treino. Se NULL, gerado automaticamente.
#' @param n_arvores Numero de arvores (padrao: 80).
#' @param seed Semente aleatoria (padrao: 42).
#'
#' @return Lista contendo os dois submodelos (`rf_payback` e `rf_lucro`).
#' @export
treinar_modelo_payback <- function(dados_treino = NULL, n_arvores = 80, seed = 42) {
  if (is.null(dados_treino)) {
    dados_treino <- gerar_dataset_financeiro(n_amostras = 350, seed = seed)
  }

  if (requireNamespace("ranger", quietly = TRUE)) {
    rf_payback <- ranger::ranger(
      payback_anos ~ area_total + investimento_inicial + custo_implantacao_ha +
        codigo_cultura + historico_preco_mercado + risco_climatico,
      data = dados_treino,
      num.trees = n_arvores,
      seed = seed,
      verbose = FALSE
    )

    rf_lucro <- ranger::ranger(
      lucro_anual_projetado ~ area_total + investimento_inicial + custo_implantacao_ha +
        codigo_cultura + historico_preco_mercado + risco_climatico,
      data = dados_treino,
      num.trees = n_arvores,
      seed = seed,
      verbose = FALSE
    )
  } else {
    warning("[ALERTA] Pacote 'ranger' nao encontrado. Utilizando simulador heuristico.")
    rf_payback <- list(tipo = "heuristico_payback")
    rf_lucro <- list(tipo = "heuristico_lucro")
  }

  estrutura <- list(
    rf_payback = rf_payback,
    rf_lucro = rf_lucro,
    data_treino = Sys.time()
  )
  class(estrutura) <- "modelo_payback_rf"
  return(estrutura)
}

#' Prever Tempo de Retorno (Payback) e Lucro Projetado
#'
#' @description Executa a predicao financeira a partir das caracteristicas da fazenda.
#'
#' @param objeto_modelo Objeto da classe `modelo_payback_rf`.
#' @param area_total Area da propriedade em hectares.
#' @param investimento_inicial Capital inicial aportado em R$.
#' @param culturas Vetor de culturas pretendidas.
#' @param risco_climatico Risco climatico regional (0.1 a 0.5).
#'
#' @return Lista contendo tempo formatado de payback, anos decimais, lucro projetado e curva J.
#' @export
prever_payback_financeiro <- function(
  objeto_modelo,
  area_total,
  investimento_inicial,
  culturas,
  risco_climatico = 0.20
) {
  # Simulacao base da Curva J para balizamento analitico e targets consistentes
  sim <- simular_cenario_economico(
    area_total = area_total,
    investimento_inicial = investimento_inicial,
    culturas = culturas,
    risco_climatico = risco_climatico
  )

  cod_cultura <- codificar_cultura(paste(culturas, collapse = " "))
  preco_base <- 5.0 # Preco medio ponderado do mercado

  df_entrada <- data.frame(
    area_total = as.numeric(area_total),
    investimento_inicial = as.numeric(investimento_inicial),
    custo_implantacao_ha = as.numeric(sim$custo_implantacao_ha),
    codigo_cultura = as.numeric(cod_cultura),
    historico_preco_mercado = as.numeric(preco_base),
    risco_climatico = as.numeric(risco_climatico)
  )

  if (inherits(objeto_modelo$rf_payback, "ranger")) {
    pred_payback <- stats::predict(objeto_modelo$rf_payback, data = df_entrada)$predictions[1]
    pred_lucro   <- stats::predict(objeto_modelo$rf_lucro, data = df_entrada)$predictions[1]
  } else {
    pred_payback <- sim$payback_anos
    pred_lucro   <- sim$lucro_anual_projetado
  }

  anos_int <- floor(pred_payback)
  meses_restantes <- round((pred_payback - anos_int) * 12)
  if (meses_restantes == 12) {
    anos_int <- anos_int + 1
    meses_restantes <- 0
  }

  tempo_formatado <- if (anos_int == 0) {
    sprintf("%d meses", meses_restantes)
  } else if (meses_restantes == 0) {
    sprintf("%d anos", anos_int)
  } else {
    sprintf("%d anos e %d meses", anos_int, meses_restantes)
  }

  list(
    tempo_estimado_payback = tempo_formatado,
    payback_anos_decimal = round(pred_payback, 2),
    ponto_equilibrio = sim$ponto_equilibrio_safra,
    lucro_anual_projetado = round(pred_lucro, 2),
    projecao_fluxo_caixa_curva_j = sim$fluxo_anos
  )
}
