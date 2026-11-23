# ==============================================================================
# Script de Execucao da Bateria de Testes Automatizados (testthat)
# ==============================================================================
# Executa todos os testes unitarios e integrados do projeto HarvestPoint R.
# ==============================================================================

if (!requireNamespace("testthat", quietly = TRUE)) {
  stop("[ERRO] Pacote 'testthat' nao encontrado. Execute 'Rscript instalar_dependencias.R'.")
}

message("==================================================================")
message("  Executando Suite de Testes HarvestPoint R (testthat)")
message("==================================================================")

caminho_testes <- file.path("testes", "testthat")
if (!dir.exists(caminho_testes)) {
  caminho_testes <- file.path(".", "testthat")
}

resultados <- testthat::test_dir(caminho_testes, reporter = "summary")

message("==================================================================")
message("  Execucao de testes concluida!")
message("==================================================================")
