#' @title Simulador Agronomico e Economico do Semiarido
#' @description Realiza simulacoes de fluxo de caixa plurianual (Curva J) e
#'   gera datasets calibrados com base na Embrapa Semiarido para os modelos de
#'   Random Forest (Previsao do Mes de Colheita, Payback e Viabilidade).
#' @author Equipe HarvestPoint R
#' @encoding UTF-8

if (!exists("obter_informacoes_culturas")) {
  # Carregar dependencias se executado de forma isolada
  source(file.path(dirname(sys.frame(1)$ofile), "dados_embrapa.R"), local = TRUE)
}

#' Codificar Identificador Numerico da Cultura
#'
#' @description Converte nomes de culturas em indices numericos para regressao.
#'
#' @param cultura String com nome da cultura ou combinacao.
#' @return Valor numerico representativo.
#' @export
codificar_cultura <- function(cultura) {
  cultura_limpa <- tolower(as.character(cultura))
  if (grepl("manga.*uva|uva.*manga", cultura_limpa)) return(5.0)
  if (grepl("manga.*mel[aã]o|mel[aã]o.*manga", cultura_limpa)) return(6.0)
  if (grepl("uva.*mel[aã]o|mel[aã]o.*uva", cultura_limpa)) return(2.5)
  if (grepl("manga", cultura_limpa)) return(1.0)
  if (grepl("uva", cultura_limpa)) return(2.0)
  if (grepl("mel[aã]o", cultura_limpa)) return(3.0)
  if (grepl("tomate", cultura_limpa)) return(4.0)
  return(1.0)
}

#' Simular Cenario Economico e Curva J
#'
#' @description Simula a projecao de 5 anos de receita, custos e fluxo de caixa
#'   liquido acumulado da propriedade rural, calculando o ponto de equilibrio (payback).
#'
#' @param area_total Area total produtiva em hectares.
#' @param investimento_inicial Capital inicial aportado pelo produtor em R$.
#' @param culturas Vetor de strings com as culturas pretendidas.
#' @param risco_climatico Indice de risco climatico (0.1 a 0.5, padrao = 0.20).
#'
#' @return Lista contendo payback_anos, lucro_anual_projetado, ponto_equilibrio,
#'   classe_viabilidade, custos de implantacao e projecao anual detalhada.
#' @export
simular_cenario_economico <- function(
  area_total,
  investimento_inicial,
  culturas,
  risco_climatico = 0.20
) {
  culturas_info <- obter_informacoes_culturas()
  culturas_str <- tolower(paste(culturas, collapse = " "))

  tem_manga <- grepl("manga", culturas_str)
  tem_uva <- grepl("uva", culturas_str)
  tem_melao <- grepl("mel[aã]o", culturas_str)
  tem_tomate <- grepl("tomate", culturas_str)

  # Distribuicao de area da propriedade
  if (tem_manga && tem_uva) {
    if (area_total >= 10.0) {
      area_manga <- round(area_total * 0.53, 1)
      area_uva <- round(area_total * 0.27, 1)
      area_giro <- max(0.0, round(area_total - area_manga - area_uva, 1))
    } else {
      area_manga <- round(area_total * 0.60, 1)
      area_uva <- round(area_total * 0.40, 1)
      area_giro <- 0.0
    }
  } else if (tem_manga) {
    area_manga <- round(area_total * 0.75, 1)
    area_uva <- 0.0
    area_giro <- round(area_total * 0.25, 1)
  } else if (tem_uva) {
    area_manga <- 0.0
    area_uva <- round(area_total * 0.75, 1)
    area_giro <- round(area_total * 0.25, 1)
  } else {
    area_manga <- 0.0
    area_uva <- 0.0
    area_giro <- area_total
  }

  custo_manga_ha <- culturas_info$manga$custo_implantacao_ha
  custo_uva_ha   <- culturas_info$uva$custo_implantacao_ha
  custo_giro_ha  <- if (tem_tomate) culturas_info$tomate$custo_implantacao_ha else culturas_info$melao$custo_implantacao_ha

  custo_implantacao_total <- (
    area_manga * custo_manga_ha +
    area_uva * custo_uva_ha +
    area_giro * custo_giro_ha
  )
  custo_implantacao_ha <- if (area_total > 0) custo_implantacao_total / area_total else 0.0

  manut_manga_ha <- culturas_info$manga$custo_manutencao_anual_ha
  manut_uva_ha   <- culturas_info$uva$custo_manutencao_anual_ha
  manut_giro_ha  <- if (tem_tomate) culturas_info$tomate$custo_manutencao_anual_ha else culturas_info$melao$custo_manutencao_anual_ha

  prod_manga <- culturas_info$manga$produtividade_ton_ha_ano * (1.0 - risco_climatico * 0.5)
  preco_manga <- culturas_info$manga$preco_medio_kg * 1000.0

  prod_uva <- culturas_info$uva$produtividade_ton_ha_ano * (1.0 - risco_climatico * 0.5)
  preco_uva <- culturas_info$uva$preco_medio_kg * 1000.0

  prod_giro <- (if (tem_tomate) culturas_info$tomate$produtividade_ton_ha_ano else culturas_info$melao$produtividade_ton_ha_ano) * 2.0
  preco_giro <- (if (tem_tomate) culturas_info$tomate$preco_medio_kg else culturas_info$melao$preco_medio_kg) * 1000.0

  fluxo_anos <- list()
  saldo_acumulado <- -investimento_inicial
  payback_anos <- 0.0
  payback_encontrado <- FALSE
  lucro_ano_pleno <- 0.0
  ponto_equilibrio_safra <- "A partir do 4º ano"

  for (ano in 1:5) {
    # Fatores fenologicos de maturacao
    fator_manga <- if (ano == 1) 0.0 else if (ano == 2) 0.25 else if (ano == 3) 0.75 else 1.0
    fator_uva   <- if (ano == 1) 0.0 else if (ano == 2) 0.60 else 1.0
    fator_giro  <- if (ano <= 2) 1.0 else 0.5

    receita_ano <- (
      area_manga * prod_manga * fator_manga * preco_manga +
      area_uva * prod_uva * fator_uva * preco_uva +
      area_giro * prod_giro * fator_giro * preco_giro
    )

    custo_op_ano <- (
      area_manga * manut_manga_ha +
      area_uva * manut_uva_ha +
      area_giro * (manut_giro_ha * 2.0)
    )

    lucro_liquido_ano <- receita_ano - custo_op_ano
    saldo_anterior <- saldo_acumulado
    saldo_acumulado <- saldo_acumulado + lucro_liquido_ano

    if (ano == 3) {
      lucro_ano_pleno <- lucro_liquido_ano
    }

    if (!payback_encontrado && saldo_acumulado >= 0) {
      fracao_ano <- abs(saldo_anterior) / (lucro_liquido_ano + 1e-5)
      fracao_ano <- min(0.95, max(0.05, fracao_ano))
      payback_anos <- (ano - 1) + fracao_ano
      payback_encontrado <- TRUE
      ponto_equilibrio_safra <- sprintf("A partir da 2ª safra comercial (ano %d)", ano)
    }

    fluxo_anos[[ano]] <- list(
      ano = ano,
      receita = round(receita_ano, 2),
      custo = round(custo_op_ano, 2),
      lucro_liquido = round(lucro_liquido_ano, 2),
      saldo_acumulado = round(saldo_acumulado, 2)
    )
  }

  if (!payback_encontrado) {
    payback_anos <- 4.5 + max(0.0, (custo_implantacao_total - investimento_inicial) / 50000.0)
    ponto_equilibrio_safra <- "A partir da 3ª safra comercial (ano 4 ou superior)"
  }

  cobertura_investimento <- investimento_inicial / (custo_implantacao_total + 1e-5)
  tem_giro_rapido <- area_giro > 0

  if (cobertura_investimento < 0.35) {
    classe_viabilidade <- "Alto Risco"
  } else if (cobertura_investimento < 0.65 && !tem_giro_rapido) {
    classe_viabilidade <- "Moderado"
  } else if (cobertura_investimento >= 0.90 || (cobertura_investimento >= 0.55 && tem_giro_rapido && payback_anos <= 2.8)) {
    classe_viabilidade <- "Alta Rentabilidade"
  } else {
    classe_viabilidade <- "Equilibrado"
  }

  list(
    payback_anos = round(payback_anos, 2),
    lucro_anual_projetado = round(max(35000.0, lucro_ano_pleno), 2),
    ponto_equilibrio_safra = ponto_equilibrio_safra,
    classe_viabilidade = classe_viabilidade,
    custo_implantacao_ha = round(custo_implantacao_ha, 2),
    custo_implantacao_total = round(custo_implantacao_total, 2),
    fluxo_anos = fluxo_anos,
    area_manga = area_manga,
    area_uva = area_uva,
    area_giro = area_giro
  )
}

# ==============================================================================
# Geradores de Datasets para Treinamento Supervisionado
# ==============================================================================

#' Gerar Dataset Sintetico para Previsao do Mes de Colheita
#'
#' @description Cria um dataset agronomicamente consistente para treinar o Random Forest
#'   multiclasse, calibrado com a fenologia e o calendario de podas/plantios do Semiárido.
#'
#' @param n_amostras Numero total de observacoes sinteticas (padrao: 600).
#' @param seed Semente aleatoria para reprodutibilidade (padrao: 42).
#'
#' @return Um data.frame pronto para o `ranger` contendo features e a variavel alvo
#'   `mes_colheita` estritamente como `factor` com 12 niveis ("1" a "12").
#' @export
gerar_dataset_inicial_colheita <- function(n_amostras = 600, seed = 42) {
  set.seed(seed)
  culturas_info <- obter_informacoes_culturas()

  culturas_possiveis <- c("manga", "uva", "melao", "tomate")
  tipos_evento_possiveis <- c("poda_producao", "plantio", "semeadura")
  irrigacoes_possiveis <- c("Gotejamento", "Microaspersao")

  registros <- vector("list", n_amostras)

  for (i in seq_len(n_amostras)) {
    cultura_nome <- sample(culturas_possiveis, 1, prob = c(0.35, 0.35, 0.15, 0.15))
    info <- culturas_info[[cultura_nome]]

    # Tipo de evento inicial adequado a perenidade da cultura
    tipo_evento <- if (cultura_nome %in% c("manga", "uva")) {
      sample(c("poda_producao", "plantio"), 1, prob = c(0.85, 0.15))
    } else {
      sample(c("plantio", "semeadura"), 1, prob = c(0.5, 0.5))
    }

    # Mes inicial (1 a 12)
    # No Semiárido, mangas e uvas tem concentracao de podas em Jan/Fev e Jul/Ago
    mes_inicial <- if (cultura_nome == "manga" && tipo_evento == "poda_producao") {
      sample(1:12, 1, prob = c(0.05, 0.05, 0.05, 0.05, 0.05, 0.10, 0.35, 0.25, 0.03, 0.01, 0.01, 0.0))
    } else if (cultura_nome == "uva" && tipo_evento == "poda_producao") {
      sample(1:12, 1, prob = c(0.20, 0.20, 0.05, 0.02, 0.02, 0.05, 0.25, 0.20, 0.01, 0.0, 0.0, 0.0))
    } else {
      sample(1:12, 1)
    }

    tipo_irrigacao <- sample(irrigacoes_possiveis, 1, prob = c(0.80, 0.20))
    area_ha <- round(runif(1, 2.0, 60.0), 1)
    risco_climatico <- round(runif(1, 0.10, 0.40), 2)
    temperatura_media_c <- round(rnorm(1, mean = 26.5, sd = 1.2), 1)
    precipitacao_mm <- round(rnorm(1, mean = 450, sd = 60), 0)
    horas_sol_ano <- round(rnorm(1, mean = 3000, sd = 150), 0)

    # Duracao do ciclo agronômico base
    dias_ciclo_base <- info$dias_ciclo_poda_colheita
    duracao_meses_base <- info$meses_ciclo_poda_colheita

    # Ajuste fenologico por temperatura e risco climatico
    # Temperaturas mais elevadas levemente aceleram a maturacao; estresse hidrico/risco pode postergar
    ajuste_dias <- round((temperatura_media_c - 26.5) * (-2.0) + (risco_climatico - 0.20) * 15.0)
    dias_ciclo_real <- max(45, dias_ciclo_base + ajuste_dias)

    # Variacao agronomica natural (-15 a +15 dias)
    dias_ciclo_observado <- dias_ciclo_real + sample(-15:15, 1)
    meses_transcorridos <- max(1, round(dias_ciclo_observado / 30.4))

    # Calculo do mes de colheita no calendario ciclico (1 a 12)
    mes_colheita_calculado <- ((mes_inicial - 1 + meses_transcorridos) %% 12) + 1

    registros[[i]] <- list(
      cultura = cultura_nome,
      mes_evento_inicial = as.integer(mes_inicial),
      tipo_evento = tipo_evento,
      dias_ciclo_base = as.numeric(dias_ciclo_base),
      tipo_irrigacao = tipo_irrigacao,
      area_ha = as.numeric(area_ha),
      risco_climatico = as.numeric(risco_climatico),
      temperatura_media_c = as.numeric(temperatura_media_c),
      precipitacao_mm = as.numeric(precipitacao_mm),
      horas_sol_ano = as.numeric(horas_sol_ano),
      mes_colheita = as.character(mes_colheita_calculado)
    )
  }

  df <- do.call(rbind, lapply(registros, as.data.frame, stringsAsFactors = FALSE))
  df$cultura <- as.factor(df$cultura)
  df$tipo_evento <- as.factor(df$tipo_evento)
  df$tipo_irrigacao <- as.factor(df$tipo_irrigacao)
  # OBRIGATORIO: Target como factor com niveis fixos de "1" a "12"
  df$mes_colheita <- factor(df$mes_colheita, levels = as.character(1:12))

  return(df)
}

#' Gerar Dataset Sintetico para Payback e Viabilidade
#'
#' @description Gera dataset calibrado com Curva J para regressao financeira e classificacao.
#'
#' @param n_amostras Numero de registros (padrao: 350).
#' @param seed Semente aleatoria.
#'
#' @return Data.frame contendo features economicas e targets (payback_anos, lucro_anual, classe_viabilidade).
#' @export
gerar_dataset_financeiro <- function(n_amostras = 350, seed = 42) {
  set.seed(seed)
  culturas_lista <- list(
    list(culturas = c("manga", "uva"), cod = 5.0, preco_base = 5.85),
    list(culturas = c("manga"), cod = 1.0, preco_base = 4.20),
    list(culturas = c("uva"), cod = 2.0, preco_base = 7.50),
    list(culturas = c("manga", "melao"), cod = 6.0, preco_base = 3.25),
    list(culturas = c("uva", "melao"), cod = 2.5, preco_base = 4.90)
  )

  registros <- vector("list", n_amostras)

  for (i in seq_len(n_amostras)) {
    area <- round(runif(1, 5.0, 50.0), 1)
    opcao <- sample(culturas_lista, 1)[[1]]
    investimento <- round(runif(1, area * 4000.0, area * 18000.0), -3)
    risco_clim <- round(runif(1, 0.10, 0.35), 2)
    preco_mercado <- round(opcao$preco_base * runif(1, 0.85, 1.20), 2)

    sim <- simular_cenario_economico(
      area_total = area,
      investimento_inicial = investimento,
      culturas = opcao$culturas,
      risco_climatico = risco_clim
    )

    registros[[i]] <- list(
      area_total = area,
      investimento_inicial = investimento,
      custo_implantacao_ha = sim$custo_implantacao_ha,
      codigo_cultura = opcao$cod,
      historico_preco_mercado = preco_mercado,
      risco_climatico = risco_clim,
      payback_anos = sim$payback_anos,
      lucro_anual_projetado = sim$lucro_anual_projetado,
      classe_viabilidade = sim$classe_viabilidade
    )
  }

  df <- do.call(rbind, lapply(registros, as.data.frame, stringsAsFactors = FALSE))
  df$classe_viabilidade <- factor(
    df$classe_viabilidade,
    levels = c("Alto Risco", "Moderado", "Equilibrado", "Alta Rentabilidade")
  )
  return(df)
}
