#' @title Motor de Treinamento Continuo e Feedback do Agricultor
#' @description Gerencia a coleta de respostas dos agricultores (aceite ou rejeicao),
#'   o armazenamento persistente do historico de avaliacoes e o disparo automatico
#'   do retreinamento do Random Forest a cada 10 novos feedbacks registrados.
#' @author Equipe HarvestPoint R
#' @encoding UTF-8

if (!exists("treinar_modelo_colheita")) {
  caminho_base <- if (exists("sys.frame")) dirname(sys.frame(1)$ofile) else "R"
  source(file.path(caminho_base, "dados_embrapa.R"), local = TRUE)
  source(file.path(caminho_base, "simulador_agronomico.R"), local = TRUE)
  source(file.path(caminho_base, "modelo_colheita_rf.R"), local = TRUE)
}

# ==============================================================================
# Funcoes de Persistencia Atomica e Diretorios
# ==============================================================================

#' Garantir Diretorios do Sistema
#'
#' @description Cria os diretorios de dados e modelos caso ainda nao existam.
#'
#' @param dir_dados Caminho da pasta de dados (padrao: "dados").
#' @param dir_modelos Caminho da pasta de modelos (padrao: "modelos").
#' @export
garantir_diretorios <- function(dir_dados = "dados", dir_modelos = "modelos") {
  if (!dir.exists(dir_dados)) dir.create(dir_dados, recursive = TRUE, showWarnings = FALSE)
  if (!dir.exists(dir_modelos)) dir.create(dir_modelos, recursive = TRUE, showWarnings = FALSE)
}

#' Salvar Objeto RDS de Forma Atomica
#'
#' @description Grava um objeto em arquivo temporario e realiza rename atomico
#'   para evitar corrupcao de dados em caso de parada abrupta.
#'
#' @param objeto Objeto R a ser salvo.
#' @param caminho_destino Caminho final do arquivo .rds.
#' @export
salvar_rds_atomico <- function(objeto, caminho_destino) {
  dir_destino <- dirname(caminho_destino)
  if (!dir.exists(dir_destino)) dir.create(dir_destino, recursive = TRUE, showWarnings = FALSE)
  
  caminho_temp <- tempfile(pattern = "atomic_", tmpdir = dir_destino, fileext = ".rds")
  saveRDS(objeto, file = caminho_temp)
  
  sucesso <- file.rename(from = caminho_temp, to = caminho_destino)
  if (!sucesso) {
    # Em Windows, file.rename pode falhar se o arquivo de destino ja existir
    file.copy(from = caminho_temp, to = caminho_destino, overwrite = TRUE)
    unlink(caminho_temp)
  }
  return(TRUE)
}

# ==============================================================================
# Gerenciamento do Historico de Feedbacks
# ==============================================================================

#' Obter Caminho dos Arquivos de Feedback
#'
#' @param dir_dados Diretorio base dos dados.
#' @return Lista com caminhos para .rds e .csv.
obter_caminhos_feedback <- function(dir_dados = "dados") {
  list(
    rds = file.path(dir_dados, "historico_feedback.rds"),
    csv = file.path(dir_dados, "historico_feedback.csv")
  )
}

#' Carregar Historico de Feedbacks Acumulado
#'
#' @description Le o historico de avaliacoes dos produtores rurais.
#'
#' @param dir_dados Diretorio de dados.
#' @return data.frame com os feedbacks ou data.frame vazio estruturado.
#' @export
carregar_historico_feedback <- function(dir_dados = "dados") {
  caminhos <- obter_caminhos_feedback(dir_dados)
  if (file.exists(caminhos$rds)) {
    tryCatch({
      return(readRDS(caminhos$rds))
    }, error = function(e) {
      warning("[AVISO] Falha ao ler RDS de feedback. Tentando CSV...")
    })
  }
  if (file.exists(caminhos$csv)) {
    tryCatch({
      return(utils::read.csv(caminhos$csv, stringsAsFactors = FALSE))
    }, error = function(e) {
      warning("[AVISO] Falha ao ler CSV de feedback.")
    })
  }

  # Estrutura vazia inicial padronizada
  data.frame(
    id_feedback = character(0),
    data_hora = character(0),
    cultura = character(0),
    mes_evento_inicial = integer(0),
    tipo_evento = character(0),
    dias_ciclo_base = numeric(0),
    tipo_irrigacao = character(0),
    area_ha = numeric(0),
    risco_climatico = numeric(0),
    temperatura_media_c = numeric(0),
    precipitacao_mm = numeric(0),
    horas_sol_ano = numeric(0),
    mes_previsto = integer(0),
    aceito = logical(0),
    mes_corrigido = integer(0),
    mes_alvo_treino = integer(0),
    valido_para_treino = logical(0),
    peso_amostra = numeric(0),
    stringsAsFactors = FALSE
  )
}

# ==============================================================================
# Registro de Feedback e Disparo do Retreino
# ==============================================================================

#' Registrar Resposta do Agricultor (Aceite / Rejeicao)
#'
#' @description Registra o feedback do produtor rural para uma previsao de colheita.
#'   - Se `aceito = TRUE`: o par (features, mes_previsto) e validado com peso prioritario (2.0).
#'   - Se `aceito = FALSE` e `mes_corrigido` for informado: o alvo torna-se o mes real informado com peso super-prioritario (3.0).
#'   - Se `aceito = FALSE` sem `mes_corrigido`: o registro e gravado como caso negativo para auditoria futura.
#'   Ao atingir multiplos de `gatilho_retreino` (padrao: 10), dispara automaticamente o retreinamento do Random Forest.
#'
#' @param dados_entrada data.frame ou lista com as caracteristicas da lavoura.
#' @param mes_previsto Inteiro de 1 a 12 indicando a previsao original.
#' @param aceito Booleano indicando se o agricultor aceitou (TRUE) ou rejeitou (FALSE).
#' @param mes_corrigido Inteiro opcional de 1 a 12 com o mes correto em caso de rejeicao.
#' @param id_feedback Identificador unico opcional (gerado automaticamente se omitido).
#' @param gatilho_retreino Inteiro indicando a frequencia de retreino (padrao: 10).
#' @param dir_dados Diretorio de dados (padrao: "dados").
#' @param dir_modelos Diretorio de modelos (padrao: "modelos").
#'
#' @return Lista contendo status do registro, contagem de feedbacks e status do retreino.
#' @export
registrar_feedback_agricultor <- function(
  dados_entrada,
  mes_previsto,
  aceito,
  mes_corrigido = NULL,
  id_feedback = NULL,
  gatilho_retreino = 10,
  dir_dados = "dados",
  dir_modelos = "modelos"
) {
  garantir_diretorios(dir_dados, dir_modelos)
  culturas_info <- obter_informacoes_culturas()
  clima <- obter_clima_semiarido()

  if (is.null(id_feedback)) {
    id_feedback <- sprintf("FB-%s-%04d", format(Sys.time(), "%Y%m%d%H%M%S"), sample(1000:9999, 1))
  }

  # Normalizacao dos dados de entrada
  if (is.list(dados_entrada) && !is.data.frame(dados_entrada)) {
    dados_entrada <- as.data.frame(dados_entrada, stringsAsFactors = FALSE)
  }

  cultura_id <- normalizar_identificador_cultura(dados_entrada$cultura[1])
  info_c <- culturas_info[[cultura_id]]

  mes_previsto <- as.integer(mes_previsto)
  aceito <- isTRUE(as.logical(aceito))

  mes_corrigido_num <- if (!is.null(mes_corrigido) && !is.na(mes_corrigido) && nzchar(as.character(mes_corrigido))) {
    as.integer(mes_corrigido)
  } else {
    NA_integer_
  }

  # Regras de Negocio do Feedback:
  # 1. Aceite: alvo supervisionado = mes_previsto, peso = 2.0 (peso dobro da base sintetica)
  # 2. Rejeicao com correcao: alvo supervisionado = mes_corrigido, peso = 3.0 (peso triplo)
  # 3. Rejeicao sem correcao: valido_para_treino = FALSE, preservado para auditoria e penalizacao analitica
  if (aceito) {
    mes_alvo_treino <- mes_previsto
    valido_para_treino <- TRUE
    peso_amostra <- 2.0
    tipo_resposta <- "aceite_confirmado"
  } else if (!is.na(mes_corrigido_num) && mes_corrigido_num >= 1 && mes_corrigido_num <= 12) {
    mes_alvo_treino <- mes_corrigido_num
    valido_para_treino <- TRUE
    peso_amostra <- 3.0
    tipo_resposta <- "rejeicao_com_correcao"
  } else {
    mes_alvo_treino <- NA_integer_
    valido_para_treino <- FALSE
    peso_amostra <- 0.0
    tipo_resposta <- "rejeicao_sem_correcao"
  }

  novo_registro <- data.frame(
    id_feedback = id_feedback,
    data_hora = as.character(format(Sys.time(), "%Y-%m-%d %H:%M:%S")),
    cultura = cultura_id,
    mes_evento_inicial = as.integer(dados_entrada$mes_evento_inicial[1]),
    tipo_evento = as.character(
      if ("tipo_evento" %in% names(dados_entrada)) dados_entrada$tipo_evento[1]
      else if (cultura_id %in% c("manga", "uva")) "poda_producao" else "plantio"
    ),
    dias_ciclo_base = as.numeric(
      if ("dias_ciclo_base" %in% names(dados_entrada)) dados_entrada$dias_ciclo_base[1]
      else info_c$dias_ciclo_poda_colheita
    ),
    tipo_irrigacao = as.character(
      if ("tipo_irrigacao" %in% names(dados_entrada)) dados_entrada$tipo_irrigacao[1] else "Gotejamento"
    ),
    area_ha = as.numeric(
      if ("area_ha" %in% names(dados_entrada)) dados_entrada$area_ha[1]
      else if ("area_hectares" %in% names(dados_entrada)) dados_entrada$area_hectares[1] else 15.0
    ),
    risco_climatico = as.numeric(
      if ("risco_climatico" %in% names(dados_entrada)) dados_entrada$risco_climatico[1] else info_c$risco_climatico_base
    ),
    temperatura_media_c = as.numeric(
      if ("temperatura_media_c" %in% names(dados_entrada)) dados_entrada$temperatura_media_c[1] else clima$temperatura_media_c
    ),
    precipitacao_mm = as.numeric(
      if ("precipitacao_mm" %in% names(dados_entrada)) dados_entrada$precipitacao_mm[1] else clima$precipitacao_media_anual_mm
    ),
    horas_sol_ano = as.numeric(
      if ("horas_sol_ano" %in% names(dados_entrada)) dados_entrada$horas_sol_ano[1] else clima$horas_sol_ano
    ),
    mes_previsto = mes_previsto,
    aceito = aceito,
    mes_corrigido = mes_corrigido_num,
    mes_alvo_treino = mes_alvo_treino,
    valido_para_treino = valido_para_treino,
    peso_amostra = peso_amostra,
    stringsAsFactors = FALSE
  )

  # Carregar historico existente e anexar o novo registro
  historico_atual <- carregar_historico_feedback(dir_dados)
  historico_atualizado <- rbind(historico_atual, novo_registro)

  # Persistencia segura em disco
  caminhos <- obter_caminhos_feedback(dir_dados)
  salvar_rds_atomico(historico_atualizado, caminhos$rds)
  utils::write.csv(historico_atualizado, file = caminhos$csv, row.names = FALSE)

  total_feedbacks <- nrow(historico_atualizado)
  disparar_retreino <- (total_feedbacks %% gatilho_retreino) == 0

  resultado_retreino <- NULL
  if (disparar_retreino) {
    message(sprintf("[RETREINO] Gatilho de %d feedbacks atingido (total: %d). Iniciando retreinamento do Random Forest...", gatilho_retreino, total_feedbacks))
    resultado_retreino <- executar_retreinamento_colheita(
      dir_dados = dir_dados,
      dir_modelos = dir_modelos
    )
  }

  feedbacks_para_proximo <- gatilho_retreino - (total_feedbacks %% gatilho_retreino)

  list(
    sucesso = TRUE,
    id_feedback = id_feedback,
    tipo_resposta = tipo_resposta,
    mensagem = if (aceito) {
      "Feedback registrado: previsao aceita e incorporada a base com peso 2.0."
    } else if (!is.na(mes_corrigido_num)) {
      sprintf("Feedback registrado: previsao rejeitada e corrigida para mes %d com peso prioritario 3.0.", mes_corrigido_num)
    } else {
      "Feedback registrado: rejeicao sem indicacao de mes correto registrada para auditoria futura."
    },
    total_feedbacks_acumulados = total_feedbacks,
    feedbacks_para_proximo_retreino = feedbacks_para_proximo,
    retreino_executado = disparar_retreino,
    detalhes_retreino = resultado_retreino
  )
}

# ==============================================================================
# Execucao do Retreinamento e Atualizacao de Versao
# ==============================================================================

#' Executar Retreinamento do Random Forest de Colheita
#'
#' @description Combina o dataset inicial agronômico com todas as amostras validas
#'   de feedback, aplica os pesos amostrais e atualiza o modelo salvo em disco.
#'
#' @param dir_dados Diretorio de dados (padrao: "dados").
#' @param dir_modelos Diretorio de modelos (padrao: "modelos").
#' @param n_arvores Numero de arvores do novo ensemble (padrao: 100).
#'
#' @return Lista contendo versao gerada, total de amostras e data/hora.
#' @export
executar_retreinamento_colheita <- function(
  dir_dados = "dados",
  dir_modelos = "modelos",
  n_arvores = 100
) {
  garantir_diretorios(dir_dados, dir_modelos)

  # 1. Obter dataset base calibrado (600 amostras com peso 1.0)
  df_base <- gerar_dataset_inicial_colheita(n_amostras = 600, seed = 42)
  df_base$peso_amostra <- 1.0

  # 2. Obter feedbacks validos para treino
  historico <- carregar_historico_feedback(dir_dados)
  feedbacks_validos <- historico[historico$valido_para_treino == TRUE, ]

  if (nrow(feedbacks_validos) > 0) {
    df_fb <- data.frame(
      cultura = factor(feedbacks_validos$cultura, levels = c("manga", "uva", "melao", "tomate")),
      mes_evento_inicial = as.integer(feedbacks_validos$mes_evento_inicial),
      tipo_evento = factor(feedbacks_validos$tipo_evento, levels = c("poda_producao", "plantio", "semeadura")),
      dias_ciclo_base = as.numeric(feedbacks_validos$dias_ciclo_base),
      tipo_irrigacao = factor(feedbacks_validos$tipo_irrigacao, levels = c("Gotejamento", "Microaspersao")),
      area_ha = as.numeric(feedbacks_validos$area_ha),
      risco_climatico = as.numeric(feedbacks_validos$risco_climatico),
      temperatura_media_c = as.numeric(feedbacks_validos$temperatura_media_c),
      precipitacao_mm = as.numeric(feedbacks_validos$precipitacao_mm),
      horas_sol_ano = as.numeric(feedbacks_validos$horas_sol_ano),
      mes_colheita = factor(as.character(feedbacks_validos$mes_alvo_treino), levels = as.character(1:12)),
      peso_amostra = as.numeric(feedbacks_validos$peso_amostra)
    )

    df_consolidado <- rbind(df_base, df_fb)
  } else {
    df_consolidado <- df_base
  }

  # Garantir niveis estritos de 1 a 12 na variavel alvo
  df_consolidado$mes_colheita <- factor(as.character(df_consolidado$mes_colheita), levels = as.character(1:12))

  # 3. Treinar novo Random Forest com pesos
  novo_modelo <- treinar_modelo_colheita(
    dados_treino = df_consolidado,
    n_arvores = n_arvores,
    seed = sample(1:10000, 1),
    pesos_amostras = df_consolidado$peso_amostra
  )

  # 4. Calcular nova versao incremental
  caminho_registro <- file.path(dir_modelos, "registro_modelos.json")
  registro_anterior <- list()
  if (file.exists(caminho_registro)) {
    tryCatch({
      registro_anterior <- jsonlite::fromJSON(caminho_registro, simplifyVector = FALSE)
    }, error = function(e) {
      registro_anterior <- list()
    })
  }

  proximo_num_versao <- length(registro_anterior) + 1
  tag_versao <- sprintf("v1.%d.0", proximo_num_versao)
  novo_modelo$versao <- tag_versao

  # 5. Persistencia atomica do modelo atualizado (.rds)
  caminho_modelo_rds <- file.path(dir_modelos, "modelo_colheita_rf.rds")
  salvar_rds_atomico(novo_modelo, caminho_modelo_rds)

  # 6. Atualizar arquivo de registro de versoes
  nova_entrada_registro <- list(
    versao = tag_versao,
    data_hora = as.character(format(Sys.time(), "%Y-%m-%d %H:%M:%S")),
    total_amostras = nrow(df_consolidado),
    feedbacks_totais = nrow(historico),
    feedbacks_incorporados = nrow(feedbacks_validos),
    feedbacks_aceitos = sum(historico$aceito == TRUE),
    feedbacks_corrigidos = sum(!is.na(historico$mes_corrigido)),
    feedbacks_sem_correcao = sum(historico$aceito == FALSE & is.na(historico$mes_corrigido))
  )
  registro_atualizado <- c(registro_anterior, list(nova_entrada_registro))
  write(jsonlite::toJSON(registro_atualizado, auto_unbox = TRUE, pretty = TRUE), file = caminho_registro)

  message(sprintf("[SUCESSO] Random Forest de colheita atualizado para versao %s com %d amostras.", tag_versao, nrow(df_consolidado)))

  return(nova_entrada_registro)
}
