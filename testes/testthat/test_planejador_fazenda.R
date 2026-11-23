# ==============================================================================
# Testes de Integracao: Planejador Central e Zoneamento IoT
# ==============================================================================

context("Planejador Central e Zoneamento IoT")

source(file.path("..", "..", "R", "dados_embrapa.R"))
source(file.path("..", "..", "R", "simulador_agronomico.R"))
source(file.path("..", "..", "R", "modelo_colheita_rf.R"))
source(file.path("..", "..", "R", "modelo_payback_rf.R"))
source(file.path("..", "..", "R", "modelo_viabilidade_rf.R"))
source(file.path("..", "..", "R", "otimizador_zoneamento.R"))
source(file.path("..", "..", "R", "motor_feedback.R"))
source(file.path("..", "..", "R", "planejador_fazenda.R"))

test_that("Otimizador de zoneamento particiona adequadamente 15 hectares", {
  zoneamento <- otimizar_zoneamento(
    area_total = 15.0,
    culturas = c("Manga Palmer", "Uva de Mesa")
  )

  expect_equal(length(zoneamento$lotes), 3)
  expect_equal(zoneamento$lotes[[1]]$area_ha, 8.0)
  expect_equal(zoneamento$lotes[[2]]$area_ha, 4.0)
  expect_equal(zoneamento$lotes[[3]]$area_ha, 3.0)
  expect_true(zoneamento$total_sensores_iot >= 6)
  expect_equal(length(zoneamento$dicas_inteligentes), 3)
})

test_that("Diagnostico completo integra todas as camadas de IA e gera texto do agricultor", {
  dir_m <- tempfile(pattern = "m_")
  dir_d <- tempfile(pattern = "d_")
  on.exit({
    unlink(dir_m, recursive = TRUE)
    unlink(dir_d, recursive = TRUE)
  })

  motor <- criar_motor_ia(dir_modelos = dir_m, dir_dados = dir_d)
  motor$inicializar()

  diag <- motor$processar_planejamento(
    area_hectares = 15.0,
    investimento_inicial = 120000.0,
    culturas_desejadas = c("Uva de Mesa", "Manga"),
    mes_evento_inicial = 8
  )

  expect_true(diag$sucesso)
  expect_true(is.character(diag$diagnostico_exibicao))
  expect_true(grepl("Diagnóstico do seu Modelo de Negócio", diag$diagnostico_exibicao))
  expect_true(grepl("Previsão do Mês de Colheita", diag$diagnostico_exibicao))
  expect_equal(diag$previsao_colheita$cultura, "uva")
  expect_true(!is.null(diag$camada_1_regressao))
  expect_true(!is.null(diag$camada_2_classificacao))
  expect_true(!is.null(diag$camada_3_zoneamento))
})
