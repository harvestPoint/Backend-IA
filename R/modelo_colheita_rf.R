#' @title Modelo Random Forest para Previsao do Mes de Colheita
#' @description Implementa o modelo de classificacao supervisionada multiclasse
#'   utilizando o algoritmo Random Forest (pacote `ranger`) para prever o mes
#'   exato da colheita (1 a 12) e a distribuicao completa de probabilidades/confianca.
#' @author Equipe HarvestPoint R
#' @encoding UTF-8

if (!exists("obter_informacoes_culturas")) {
  caminho_base <- if (exists("sys.frame")) dirname(sys.frame(1)$ofile) else "R"
  source(file.path(caminho_base, "dados_embrapa.R"), local = TRUE)
  source(file.path(caminho_base, "simulador_agronomico.R"), local = TRUE)
}

# ==============================================================================
# Treinamento do Random Forest Multiclasse
# ==============================================================================

#' Treinar Modelo Random Forest para o Mes de Colheita
#'
#' @description Ajusta um classificador Random Forest probabilistico via `ranger`.
#'   Garante que a variavel alvo seja um `factor` com 12 niveis estritos ("1" a "12"),
#'   permitindo estimativa de probabilidades em todos os meses do ano.
#'
#' @param dados_treino data.frame com features agronomicas e target `mes_colheita`.
#'   Se for NULL, gera automaticamente o dataset calibrado da Embrapa.
#' @param n_arvores Numero de arvores no ensemble (padrao: 100).
#' @param seed Semente aleatoria para repetibilidade (padrao: 42).
#' @param pesos_amostras Vetor numerico opcional de pesos para cada observacao (`case.weights`).
#'
#' @return Objeto treinado do modelo `ranger` com metadados adicionais.
#' @export
treinar_modelo_colheita <- function(
  dados_treino = NULL,
  n_arvores = 100,
  seed = 42,
  pesos_amostras = NULL
) {
  if (is.null(dados_treino)) {
    dados_treino <- gerar_dataset_inicial_colheita(n_amostras = 600, seed = seed)
  }

  # Validacao obrigatoria: garantir niveis fixos de 1 a 12
  dados_treino$mes_colheita <- factor(
    as.character(dados_treino$mes_colheita),
    levels = as.character(1:12)
  )

  # Formula agronomica com fatores fenologicos, climaticos e de manejo
  formula_modelo <- mes_colheita ~ cultura + mes_evento_inicial + tipo_evento +
    dias_ciclo_base + tipo_irrigacao + area_ha + risco_climatico +
    temperatura_media_c + precipitacao_mm + horas_sol_ano

  if (requireNamespace("ranger", quietly = TRUE)) {
    parametros_ranger <- list(
      formula = formula_modelo,
      data = dados_treino,
      num.trees = n_arvores,
      probability = TRUE,
      importance = "impurity",
      seed = seed,
      verbose = FALSE
    )

    if (!is.null(pesos_amostras) && length(pesos_amostras) == nrow(dados_treino)) {
      parametros_ranger$case.weights <- pesos_amostras
    }

    modelo_rf <- do.call(ranger::ranger, parametros_ranger)
  } else {
    # Fallback transparente caso ranger ainda nao tenha sido instalado no ambiente
    warning("[ALERTA] Pacote 'ranger' nao encontrado. Utilizando simulador heuristico compativel.")
    modelo_rf <- list(
      tipo = "heuristico_fallback",
      n_arvores = n_arvores,
      classes = as.character(1:12),
      dados_resumo = summary(dados_treino)
    )
  }

  estrutura_retorno <- list(
    modelo = modelo_rf,
    formula = formula_modelo,
    niveis_meses = as.character(1:12),
    data_treinamento = Sys.time(),
    num_amostras = nrow(dados_treino),
    versao = "1.0.0"
  )
  class(estrutura_retorno) <- "modelo_colheita_rf"
  return(estrutura_retorno)
}

# ==============================================================================
# Inferencia e Previsao de Probabilidades por Mes
# ==============================================================================

#' Prever Mes de Colheita e Distribuicao de Confianca
#'
#' @description Recebe as caracteristicas da lavoura e infere o mes mais provavel
#'   de colheita e as probabilidades associadas para cada um dos 12 meses do ano.
#'
#' @param objeto_modelo Objeto da classe `modelo_colheita_rf`.
#' @param dados_entrada data.frame ou lista contendo os parametros de entrada.
#'
#' @return Lista contendo:
#'   - `mes_previsto_num`: Inteiro de 1 a 12 indicando o mes de maior probabilidade;
#'   - `mes_previsto_nome`: Nome por extenso do mes (ex.: "Outubro");
#'   - `confianca`: Probabilidade estimada (0.0 a 1.0) do mes previsto;
#'   - `probabilidades_por_mes`: Lista nomeada com a probabilidade para os 12 meses;
#'   - `janela_exportacao_favoravel`: Booleano indicando se coincide com a janela de ouro do semiárido (Out-Dez).
#' @export
prever_mes_colheita <- function(objeto_modelo, dados_entrada) {
  if (is.list(dados_entrada) && !is.data.frame(dados_entrada)) {
    # Converter lista simples em data.frame de 1 linha
    dados_entrada <- as.data.frame(dados_entrada, stringsAsFactors = FALSE)
  }

  culturas_info <- obter_informacoes_culturas()
  clima <- obter_clima_semiarido()

  # Normalizacao e completamento de colunas ausentes com defaults agronomicos
  cultura_id <- normalizar_identificador_cultura(dados_entrada$cultura[1])
  info_cultura <- culturas_info[[cultura_id]]

  df_pred <- data.frame(
    cultura = factor(cultura_id, levels = c("manga", "uva", "melao", "tomate")),
    mes_evento_inicial = as.integer(dados_entrada$mes_evento_inicial[1]),
    tipo_evento = factor(
      if ("tipo_evento" %in% names(dados_entrada)) as.character(dados_entrada$tipo_evento[1])
      else if (cultura_id %in% c("manga", "uva")) "poda_producao" else "plantio",
      levels = c("poda_producao", "plantio", "semeadura")
    ),
    dias_ciclo_base = as.numeric(
      if ("dias_ciclo_base" %in% names(dados_entrada)) dados_entrada$dias_ciclo_base[1]
      else info_cultura$dias_ciclo_poda_colheita
    ),
    tipo_irrigacao = factor(
      if ("tipo_irrigacao" %in% names(dados_entrada)) as.character(dados_entrada$tipo_irrigacao[1])
      else "Gotejamento",
      levels = c("Gotejamento", "Microaspersao")
    ),
    area_ha = as.numeric(
      if ("area_ha" %in% names(dados_entrada)) dados_entrada$area_ha[1]
      else if ("area_hectares" %in% names(dados_entrada)) dados_entrada$area_hectares[1]
      else 15.0
    ),
    risco_climatico = as.numeric(
      if ("risco_climatico" %in% names(dados_entrada)) dados_entrada$risco_climatico[1]
      else info_cultura$risco_climatico_base
    ),
    temperatura_media_c = as.numeric(
      if ("temperatura_media_c" %in% names(dados_entrada)) dados_entrada$temperatura_media_c[1]
      else clima$temperatura_media_c
    ),
    precipitacao_mm = as.numeric(
      if ("precipitacao_mm" %in% names(dados_entrada)) dados_entrada$precipitacao_mm[1]
      else clima$precipitacao_media_anual_mm
    ),
    horas_sol_ano = as.numeric(
      if ("horas_sol_ano" %in% names(dados_entrada)) dados_entrada$horas_sol_ano[1]
      else clima$horas_sol_ano
    )
  )

  # Previsao via ranger
  if (inherits(objeto_modelo$modelo, "ranger")) {
    pred_obj <- stats::predict(objeto_modelo$modelo, data = df_pred)
    matriz_prob <- pred_obj$predictions # Matriz onde colunas sao "1".."12"

    # Garantir presenca de todas as 12 colunas mesmo se alguma classe tiver prob 0
    prob_vetor <- numeric(12)
    names(prob_vetor) <- as.character(1:12)

    for (col_nome in colnames(matriz_prob)) {
      if (col_nome %in% names(prob_vetor)) {
        prob_vetor[col_nome] <- matriz_prob[1, col_nome]
      }
    }
  } else {
    # Calculo fenologico analitico para o modo heuristico
    mes_ini <- df_pred$mes_evento_inicial[1]
    duracao_meses <- max(1, round(df_pred$dias_ciclo_base[1] / 30.4))
    mes_alvo <- ((mes_ini - 1 + duracao_meses) %% 12) + 1

    prob_vetor <- rep(0.01, 12)
    prob_vetor[mes_alvo] <- 0.70
    mes_ant <- if (mes_alvo == 1) 12 else mes_alvo - 1
    mes_pos <- if (mes_alvo == 12) 1 else mes_alvo + 1
    prob_vetor[mes_ant] <- 0.12
    prob_vetor[mes_pos] <- 0.12
    prob_vetor <- prob_vetor / sum(prob_vetor)
    names(prob_vetor) <- as.character(1:12)
  }

  mes_idx <- as.integer(names(which.max(prob_vetor)))
  confianca_max <- as.numeric(max(prob_vetor))

  # Construir dicionario amigavel de probabilidades por extenso
  nomes_meses <- c(
    "Janeiro", "Fevereiro", "Marco", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"
  )
  lista_probabilidades <- as.list(round(prob_vetor, 4))
  names(lista_probabilidades) <- nomes_meses

  janela_ouro <- mes_idx %in% c(10, 11, 12)

  list(
    sucesso = TRUE,
    cultura = cultura_id,
    mes_evento_inicial = df_pred$mes_evento_inicial[1],
    tipo_evento = as.character(df_pred$tipo_evento[1]),
    mes_previsto_num = mes_idx,
    mes_previsto_nome = obter_nome_mes(mes_idx),
    confianca = round(confianca_max, 4),
    probabilidades_por_mes = lista_probabilidades,
    janela_exportacao_favoravel = janela_ouro,
    observacao_agronomica = if (janela_ouro) {
      "Excelente janela: a colheita coincide com a demanda de exportacao do Vale do Sao Francisco."
    } else {
      "Janela comercial regular: colheita voltada prioritariamente ao mercado regional interno."
    }
  )
}
