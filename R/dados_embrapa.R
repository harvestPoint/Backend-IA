#' @title Base de Conhecimento Agronomico do Semiarido Brasileiro
#' @description Parametros tecnicos, fenologicos, operacionais e mercadologicos
#'   calibrados com dados da Embrapa Semiarido e Valexport para o Vale do Sao Francisco
#'   (regiao integrada de desenvolvimento de Petrolina-PE e Juazeiro-BA).
#' @author Equipe HarvestPoint R
#' @encoding UTF-8

# ==============================================================================
# Parametros das Principais Culturas do Semiarido
# ==============================================================================

#' Obter Dicionario de Informacoes Tecnicas das Culturas
#'
#' @description Retorna a lista completa de parametros agronomicos, custos,
#'   ciclos fenologicos e demandas de infraestrutura para cada cultura monitorada.
#'
#' @return Uma lista nomeada com as informacoes tecnicas de manga, uva, melao e tomate.
#' @export
#'
#' @examples
#' culturas <- obter_informacoes_culturas()
#' print(culturas$manga$nome_exibicao)
obter_informacoes_culturas <- function() {
  list(
    manga = list(
      nome_exibicao = "Manga Palmer",
      tipo = "perene",
      categoria = "ciclo_longo",
      espacamento_recomendado = "6m x 4m (416 plantas/ha)",
      sistema_conducao = "Pomar irrigado com podas de formacao e producao",
      irrigacao_padrao = "Gotejamento ou microaspersao",
      consumo_hidrico_mm_dia = 5.5,
      meses_primeira_safra = 24.0,
      anos_maturidade = 3.5,
      custo_implantacao_ha = 28000.0,
      custo_manutencao_anual_ha = 14000.0,
      produtividade_ton_ha_ano = 25.0,
      preco_medio_kg = 4.20,
      calendario_poda = "Poda de producao em Julho/Agosto para colheita em Outubro a Dezembro (janela de exportacao premium)",
      risco_climatico_base = 0.20,
      sensores_iot_por_ha = 0.5,
      # Ciclo de poda de producao ate a colheita em dias (~105 a 125 dias, media de 115 dias ou ~4 meses)
      dias_ciclo_poda_colheita = 115,
      meses_ciclo_poda_colheita = 4
    ),
    uva = list(
      nome_exibicao = "Uva de Mesa (BRS Vitoria / Crimson)",
      tipo = "perene",
      categoria = "alta_rentabilidade",
      espacamento_recomendado = "Sistema Latada com espacamento 3m x 2m (1.666 plantas/ha)",
      sistema_conducao = "Pergula/Latada com arames galvanizados",
      irrigacao_padrao = "Gotejamento duplo pressurizado",
      consumo_hidrico_mm_dia = 6.0,
      meses_primeira_safra = 18.0,
      anos_maturidade = 2.0,
      custo_implantacao_ha = 45000.0,
      custo_manutencao_anual_ha = 22000.0,
      produtividade_ton_ha_ano = 22.0,
      preco_medio_kg = 7.50,
      calendario_poda = "Duas podas anuais: Janeiro/Fevereiro e Julho/Agosto para colheita em Maio/Junho e Outubro/Novembro",
      risco_climatico_base = 0.25,
      sensores_iot_por_ha = 0.5,
      # Ciclo da poda de producao ate a colheita da uva (~100 a 115 dias, media de 105 dias ou ~3.5 meses)
      dias_ciclo_poda_colheita = 105,
      meses_ciclo_poda_colheita = 3
    ),
    melao = list(
      nome_exibicao = "Melao Amarelo / Cantaloupe",
      tipo = "temporaria",
      categoria = "ciclo_curto",
      espacamento_recomendado = "2.0m x 0.3m com mulching plastico",
      sistema_conducao = "Rasteiro sob mulching",
      irrigacao_padrao = "Gotejamento sob mulching plastico",
      consumo_hidrico_mm_dia = 4.2,
      meses_primeira_safra = 2.5,
      anos_maturidade = 0.3,
      custo_implantacao_ha = 11000.0,
      custo_manutencao_anual_ha = 8000.0,
      produtividade_ton_ha_ano = 28.0,
      preco_medio_kg = 2.30,
      calendario_poda = "Semeadura escalonada. Evitar meses de chuva intensa (janeiro/fevereiro)",
      risco_climatico_base = 0.15,
      sensores_iot_por_ha = 0.33,
      # Ciclo do plantio ate colheita (~65 a 80 dias, media de 75 dias ou ~2.5 meses)
      dias_ciclo_poda_colheita = 75,
      meses_ciclo_poda_colheita = 2
    ),
    tomate = list(
      nome_exibicao = "Tomate de Mesa / Rasteiro",
      tipo = "temporaria",
      categoria = "ciclo_curto",
      espacamento_recomendado = "1.2m x 0.4m",
      sistema_conducao = "Tutorado ou cultivo protegido",
      irrigacao_padrao = "Gotejamento",
      consumo_hidrico_mm_dia = 4.8,
      meses_primeira_safra = 3.0,
      anos_maturidade = 0.3,
      custo_implantacao_ha = 13500.0,
      custo_manutencao_anual_ha = 9500.0,
      produtividade_ton_ha_ano = 35.0,
      preco_medio_kg = 2.80,
      calendario_poda = "Desbrota semanal e conducao em haste unica ou dupla",
      risco_climatico_base = 0.30,
      sensores_iot_por_ha = 0.33,
      # Ciclo do plantio ate colheita (~90 a 105 dias, media de 95 dias ou ~3 meses)
      dias_ciclo_poda_colheita = 95,
      meses_ciclo_poda_colheita = 3
    )
  )
}

# ==============================================================================
# Parametros Climaticos Regionais
# ==============================================================================

#' Obter Parametros Climaticos do Semiarido
#'
#' @description Retorna as medias climatologicas tipicas do polo Juazeiro-BA / Petrolina-PE.
#'
#' @return Lista com informacoes climaticas de insolacao, precipitacao, temperatura e umidade.
#' @export
obter_clima_semiarido <- function() {
  list(
    regiao = "Polo Juazeiro-BA / Petrolina-PE",
    horas_sol_ano = 3000,
    precipitacao_media_anual_mm = 450,
    temperatura_media_c = 26.5,
    umidade_relativa_media = 60,
    janela_exportacao_ouro = "Outubro a Dezembro (inverno europeu/norte-americano com precos maximos)"
  )
}

#' Mapear Nomes Amigaveis dos Meses do Ano
#'
#' @description Mapeia o indice inteiro do mes (1 a 12) para seu nome em portugues.
#'
#' @param mes_num Inteiro de 1 a 12.
#' @return String com o nome do mes correspondente.
#' @export
obter_nome_mes <- function(mes_num) {
  meses <- c(
    "Janeiro", "Fevereiro", "Marco", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"
  )
  mes_num <- as.integer(mes_num)
  if (is.na(mes_num) || mes_num < 1 || mes_num > 12) {
    return("Desconhecido")
  }
  meses[mes_num]
}

#' Normalizar Nome da Cultura
#'
#' @description Converte strings com variacoes de grafia para o identificador padrao
#'   ("manga", "uva", "melao", "tomate").
#'
#' @param texto_cultura String informada pelo usuario.
#' @return Identificador padronizado da cultura.
#' @export
normalizar_identificador_cultura <- function(texto_cultura) {
  cultura_limpa <- tolower(trimws(as.character(texto_cultura)))
  if (grepl("manga", cultura_limpa)) return("manga")
  if (grepl("uva", cultura_limpa)) return("uva")
  if (grepl("mel[aã]o", cultura_limpa)) return("melao")
  if (grepl("tomate", cultura_limpa)) return("tomate")
  return("manga") # Fallback padrao do semiárido
}
