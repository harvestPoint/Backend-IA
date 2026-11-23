# ==============================================================================
# HarvestPoint R - Script de Instalacao de Dependencias
# ==============================================================================
# Este script verifica e instala automaticamente os pacotes necessarios
# para a execucao do sistema de Random Forest, API Plumber e suite de testes.
# ==============================================================================

pacotes_obrigatorios <- c(
  "ranger",     # Implementacao de alto desempenho em C++ do Random Forest
  "plumber",    # Framework para criacao de APIs RESTful em R
  "jsonlite",   # Serializacao e desserializacao de JSON
  "testthat"    # Framework de testes unitarios e integrados
)

instalar_se_ausente <- function(pacote) {
  if (!requireNamespace(pacote, quietly = TRUE)) {
    message(sprintf("[INFO] Instalando pacote ausente: %s...", pacote))
    install.packages(pacote, repos = "https://cloud.r-project.org", quiet = FALSE)
  } else {
    message(sprintf("[OK] Pacote ja instalado: %s", pacote))
  }
}

message("==================================================================")
message("  HarvestPoint R - Verificacao e Instalacao de Pacotes")
message("==================================================================")

invisible(lapply(pacotes_obrigatorios, instalar_se_ausente))

message("==================================================================")
message("  Todas as dependencias foram verificadas com sucesso!")
message("==================================================================")
