# ==============================================================================
# Testes Unitarios: Modelos Financeiros (Payback e Viabilidade com Random Forest)
# ==============================================================================

context("Modelos Financeiros Random Forest")

source(file.path("..", "..", "R", "dados_embrapa.R"))
source(file.path("..", "..", "R", "simulador_agronomico.R"))
source(file.path("..", "..", "R", "modelo_payback_rf.R"))
source(file.path("..", "..", "R", "modelo_viabilidade_rf.R"))

test_that("Modelo de Payback estima tempo de retorno e lucro consistentes", {
  modelo_payback <- treinar_modelo_payback(n_arvores = 20, seed = 42)
  expect_s3_class(modelo_payback, "modelo_payback_rf")

  res <- prever_payback_financeiro(
    modelo_payback,
    area_total = 15.0,
    investimento_inicial = 120000.0,
    culturas = c("Manga", "Uva")
  )

  expect_true(is.character(res$tempo_estimado_payback))
  expect_true(res$payback_anos_decimal > 0)
  expect_true(res$lucro_anual_projetado > 0)
  expect_equal(length(res$projecao_fluxo_caixa_curva_j), 5)
})

test_that("Modelo de Viabilidade classifica em uma das quatro faixas validas", {
  modelo_viab <- treinar_modelo_viabilidade(n_arvores = 20, seed = 42)
  expect_s3_class(modelo_viab, "modelo_viabilidade_rf")

  res <- classificar_viabilidade(
    modelo_viab,
    area_total = 15.0,
    investimento_inicial = 120000.0,
    culturas = c("Uva de Mesa", "Manga")
  )

  classes_validas <- c("Alto Risco", "Moderado", "Equilibrado", "Alta Rentabilidade")
  expect_true(res$classe_viabilidade %in% classes_validas)
  expect_equal(length(res$probabilidades), 4)
  expect_true(is.list(res$fatores_diagnostico))
})
