# ==============================================================================
# Testes Unitarios: Modelo Random Forest de Previsao do Mes de Colheita
# ==============================================================================

context("Modelo Random Forest de Colheita")

# Carregar modulos necessarios
source(file.path("..", "..", "R", "dados_embrapa.R"))
source(file.path("..", "..", "R", "simulador_agronomico.R"))
source(file.path("..", "..", "R", "modelo_colheita_rf.R"))

test_that("Dataset sintetico possui 12 niveis estritos na variavel alvo", {
  df <- gerar_dataset_inicial_colheita(n_amostras = 50, seed = 123)
  expect_s3_class(df$mes_colheita, "factor")
  expect_equal(levels(df$mes_colheita), as.character(1:12))
  expect_true(nrow(df) == 50)
})

test_that("Treinamento e inferencia do modelo de colheita retornam formato esperado", {
  modelo <- treinar_modelo_colheita(n_arvores = 20, seed = 42)
  expect_s3_class(modelo, "modelo_colheita_rf")
  expect_equal(modelo$niveis_meses, as.character(1:12))

  # Teste de inferencia para Manga Palmer (poda em agosto -> colheita prevista em nov/dez)
  entrada_manga <- list(
    cultura = "Manga Palmer",
    mes_evento_inicial = 8,
    tipo_evento = "poda_producao",
    area_ha = 10.0,
    tipo_irrigacao = "Gotejamento"
  )

  predicao <- prever_mes_colheita(modelo, entrada_manga)

  expect_true(predicao$sucesso)
  expect_true(predicao$mes_previsto_num >= 1 && predicao$mes_previsto_num <= 12)
  expect_true(is.character(predicao$mes_previsto_nome))
  expect_true(predicao$confianca > 0 && predicao$confianca <= 1.0)
  expect_equal(length(predicao$probabilidades_por_mes), 12)
  
  # A soma das probabilidades deve ser proxima a 1.0
  soma_probs <- sum(unlist(predicao$probabilidades_por_mes))
  expect_true(soma_probs >= 0.98 && soma_probs <= 1.02)
})

test_that("Previsao funciona para culturas de giro rapido (melao e tomate)", {
  modelo <- treinar_modelo_colheita(n_arvores = 20, seed = 42)

  entrada_melao <- list(
    cultura = "Melão Amarelo",
    mes_evento_inicial = 3, # Marco
    tipo_evento = "plantio",
    area_ha = 5.0
  )

  pred_melao <- prever_mes_colheita(modelo, entrada_melao)
  expect_true(pred_melao$sucesso)
  expect_equal(pred_melao$cultura, "melao")
  expect_true(pred_melao$mes_previsto_num %in% 1:12)
})
