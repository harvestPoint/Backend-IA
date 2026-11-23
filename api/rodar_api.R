# ==============================================================================
# Script de Inicializacao do Servidor Plumber API
# ==============================================================================
# Executa a API RESTful na porta 8000 e host 0.0.0.0 com documentacao Swagger.
# ==============================================================================

if (!requireNamespace("plumber", quietly = TRUE)) {
  stop("[ERRO] Pacote 'plumber' nao instalado. Execute 'Rscript instalar_dependencias.R'.")
}

porta <- as.integer(Sys.getenv("PORT", "8000"))
host <- Sys.getenv("HOST", "0.0.0.0")

caminho_api <- file.path("api", "plumber.R")
if (!file.exists(caminho_api)) {
  caminho_api <- "plumber.R"
}

message("==================================================================")
message("  Iniciando HarvestPoint AgroBusiness AI (Plumber R Server)")
message(sprintf("  Escutando em: http://%s:%d", host, porta))
message(sprintf("  Documentacao Swagger disponivel em: http://localhost:%d/__docs__/", porta))
message("==================================================================")

pr <- plumber::plumb(caminho_api)
pr$run(host = host, port = porta, swagger = TRUE)
