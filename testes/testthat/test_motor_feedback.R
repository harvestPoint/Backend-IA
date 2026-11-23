# ==============================================================================
# Testes Unitarios e de Integracao: Motor de Feedback e Retreino Continuo
# ==============================================================================

context("Motor de Feedback e Retreino Continuo")

source(file.path("..", "..", "R", "dados_embrapa.R"))
source(file.path("..", "..", "R", "simulador_agronomico.R"))
source(file.path("..", "..", "R", "modelo_colheita_rf.R"))
source(file.path("..", "..", "R", "motor_feedback.R"))

test_that("Registro de aceite (aceito = TRUE) persiste exemplo com peso 2.0", {
  dir_teste_dados <- tempfile(pattern = "dados_test_")
  dir_teste_modelos <- tempfile(pattern = "modelos_test_")
  on.exit({
    unlink(dir_teste_dados, recursive = TRUE)
    unlink(dir_teste_modelos, recursive = TRUE)
  })

  entrada <- list(
    cultura = "manga",
    mes_evento_inicial = 8,
    tipo_evento = "poda_producao",
    area_ha = 15.0
  )

  res <- registrar_feedback_agricultor(
    dados_entrada = entrada,
    mes_previsto = 11,
    aceito = TRUE,
    gatilho_retreino = 10,
    dir_dados = dir_teste_dados,
    dir_modelos = dir_teste_modelos
  )

  expect_true(res$sucesso)
  expect_equal(res$tipo_resposta, "aceite_confirmado")
  expect_equal(res$total_feedbacks_acumulados, 1)
  expect_false(res$retreino_executado)

  hist <- carregar_historico_feedback(dir_teste_dados)
  expect_equal(nrow(hist), 1)
  expect_true(hist$aceito[1])
  expect_equal(hist$mes_alvo_treino[1], 11)
  expect_equal(hist$peso_amostra[1], 2.0)
})

test_that("Registro de rejeicao com correcao persiste novo alvo com peso 3.0", {
  dir_teste_dados <- tempfile(pattern = "dados_test_")
  dir_teste_modelos <- tempfile(pattern = "modelos_test_")
  on.exit({
    unlink(dir_teste_dados, recursive = TRUE)
    unlink(dir_teste_modelos, recursive = TRUE)
  })

  entrada <- list(cultura = "uva", mes_evento_inicial = 1, area_ha = 10.0)

  res <- registrar_feedback_agricultor(
    dados_entrada = entrada,
    mes_previsto = 5,
    aceito = FALSE,
    mes_corrigido = 6, # Produtor corrigiu para Junho
    gatilho_retreino = 10,
    dir_dados = dir_teste_dados,
    dir_modelos = dir_teste_modelos
  )

  expect_true(res$sucesso)
  expect_equal(res$tipo_resposta, "rejeicao_com_correcao")

  hist <- carregar_historico_feedback(dir_teste_dados)
  expect_equal(nrow(hist), 1)
  expect_false(hist$aceito[1])
  expect_equal(hist$mes_corrigido[1], 6)
  expect_equal(hist$mes_alvo_treino[1], 6)
  expect_equal(hist$peso_amostra[1], 3.0)
})

test_that("Registro de rejeicao sem correcao preserva dados para auditoria", {
  dir_teste_dados <- tempfile(pattern = "dados_test_")
  dir_teste_modelos <- tempfile(pattern = "modelos_test_")
  on.exit({
    unlink(dir_teste_dados, recursive = TRUE)
    unlink(dir_teste_modelos, recursive = TRUE)
  })

  entrada <- list(cultura = "melao", mes_evento_inicial = 2, area_ha = 5.0)

  res <- registrar_feedback_agricultor(
    dados_entrada = entrada,
    mes_previsto = 4,
    aceito = FALSE,
    mes_corrigido = NULL,
    gatilho_retreino = 10,
    dir_dados = dir_teste_dados,
    dir_modelos = dir_teste_modelos
  )

  expect_true(res$sucesso)
  expect_equal(res$tipo_resposta, "rejeicao_sem_correcao")

  hist <- carregar_historico_feedback(dir_teste_dados)
  expect_false(hist$valido_para_treino[1])
  expect_true(is.na(hist$mes_alvo_treino[1]))
})

test_that("Gatilho automatico de retreino dispara ao atingir multiplo configurado", {
  dir_teste_dados <- tempfile(pattern = "dados_test_")
  dir_teste_modelos <- tempfile(pattern = "modelos_test_")
  on.exit({
    unlink(dir_teste_dados, recursive = TRUE)
    unlink(dir_teste_modelos, recursive = TRUE)
  })

  # Usar gatilho_retreino = 3 para agilizar o teste
  gatilho_teste <- 3

  for (i in 1:2) {
    res_i <- registrar_feedback_agricultor(
      dados_entrada = list(cultura = "manga", mes_evento_inicial = 8, area_ha = 10),
      mes_previsto = 11,
      aceito = TRUE,
      gatilho_retreino = gatilho_teste,
      dir_dados = dir_teste_dados,
      dir_modelos = dir_teste_modelos
    )
    expect_false(res_i$retreino_executado)
  }

  # Terceiro feedback: deve acionar o retreino e persistir o .rds
  res_3 <- registrar_feedback_agricultor(
    dados_entrada = list(cultura = "manga", mes_evento_inicial = 8, area_ha = 10),
    mes_previsto = 11,
    aceito = FALSE,
    mes_corrigido = 12,
    gatilho_retreino = gatilho_teste,
    dir_dados = dir_teste_dados,
    dir_modelos = dir_teste_modelos
  )

  expect_true(res_3$retreino_executado)
  expect_true(file.exists(file.path(dir_teste_modelos, "modelo_colheita_rf.rds")))
  expect_true(file.exists(file.path(dir_teste_modelos, "registro_modelos.json")))

  # Teste de recarregamento do modelo persistido
  modelo_recarregado <- readRDS(file.path(dir_teste_modelos, "modelo_colheita_rf.rds"))
  expect_s3_class(modelo_recarregado, "modelo_colheita_rf")
  expect_equal(modelo_recarregado$niveis_meses, as.character(1:12))
})
