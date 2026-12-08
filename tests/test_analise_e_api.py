"""Testes da análise exploratória climática e recomendações de colheita e exportação."""

from __future__ import annotations

from datetime import datetime, timedelta
import unittest

from fastapi import HTTPException

from app.main import (
    analisar_clima_endpoint,
    analisar_completo_endpoint,
    app,
    config_global,
    demo_sintetico_endpoint,
    health,
    validar_pipeline,
    verificar_token_servico,
)
from app.schemas import AnaliseCompletaRequest, ClimaRegiaoInput, FiltrosAnalise, LeituraInput
from app.service import executar_analise_completa
from tests.helpers import FUSO, construir_base_request


def _executar_coro(coro):
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise AssertionError("Corrotina suspendeu inesperadamente em teste síncrono")


class TestAnaliseClimaticaERecomendacoes(unittest.TestCase):
    def setUp(self) -> None:
        self.agora = datetime(2026, 12, 8, 12, 0, 0, tzinfo=FUSO)

    def test_estatisticas_climaticas_e_filtros_por_lote_e_periodo(self) -> None:
        leituras = [
            LeituraInput(id=1, sensor_id=100, temperatura=24.0, umidade=50.0, data_hora=(self.agora - timedelta(days=10)).isoformat()),
            LeituraInput(id=2, sensor_id=100, temperatura=26.0, umidade=55.0, data_hora=(self.agora - timedelta(days=1)).isoformat()),
            LeituraInput(id=3, sensor_id=100, temperatura=30.0, umidade=65.0, data_hora=self.agora.isoformat()),
            LeituraInput(id=4, sensor_id=200, temperatura=22.0, umidade=60.0, data_hora=self.agora.isoformat()),
        ]
        req = construir_base_request(
            leituras=leituras,
            filtros=FiltrosAnalise(lote_id=10, dias=3),
        )
        res = executar_analise_completa(req)
        clima = res.analise_climatica
        self.assertEqual(res.qualidade_dados.total_leituras_validas, 4)
        self.assertEqual(res.qualidade_dados.total_leituras_filtradas, 2)
        self.assertEqual(clima.temperatura.minima, 26.0)
        self.assertEqual(clima.temperatura.maxima, 30.0)
        self.assertEqual(clima.temperatura.media, 28.0)
        self.assertEqual(len(clima.comparativo_lotes), 1)
        self.assertEqual(clima.comparativo_lotes[0].id, 10)

    def test_identificacao_riscos_calor_e_fungo(self) -> None:
        leituras = [
            LeituraInput(id=1, sensor_id=100, temperatura=39.0, umidade=80.0, data_hora=(self.agora - timedelta(hours=3)).isoformat()),
            LeituraInput(id=2, sensor_id=100, temperatura=28.0, umidade=78.0, data_hora=(self.agora - timedelta(hours=2)).isoformat()),
            LeituraInput(id=3, sensor_id=100, temperatura=27.0, umidade=82.0, data_hora=(self.agora - timedelta(hours=1)).isoformat()),
        ]
        clima_prev = [
            ClimaRegiaoInput(
                id=1,
                propriedade_id=1,
                data_previsao=self.agora.date().isoformat(),
                temperatura_min=23.0,
                temperatura_max=37.0,
                chance_chuva_percentual=80.0,
                precipitacao_mm=22.0,
            )
        ]
        req = construir_base_request(leituras=leituras, clima_regioes=clima_prev, filtros=FiltrosAnalise(lote_id=10))
        res = executar_analise_completa(req)
        tipos = {r.tipo for r in res.analise_climatica.riscos_identificados}
        self.assertIn("ESTRESSE_TERMICO_CALOR", tipos)
        self.assertIn("RISCO_FUNGICO", tipos)
        self.assertIn("CHUVA_PREVISTA_REGIAO", tipos)

    def test_colheita_lote_favoravel_sem_afirmar_maturacao_real(self) -> None:
        req = construir_base_request(dias_plantio=105, filtros=FiltrosAnalise(lote_id=10))
        res = executar_analise_completa(req)
        rec = res.recomendacoes_colheita[0]
        self.assertEqual(rec.classificacao, "favoravel")
        self.assertTrue(rec.dados_suficientes)
        self.assertFalse(rec.determina_maturacao_real)
        self.assertTrue(any("maturação" in lim.lower() for lim in rec.limitacoes))

    def test_colheita_preserva_janela_enviada_pelo_rails(self):
        req = construir_base_request(
            dias_plantio=105,
            filtros=FiltrosAnalise(lote_id=10),
        )

        lote = next(l for l in req.lotes if l.id == 10)
        lote.data_inicio_recomendacao = "2027-03-17"
        lote.data_fim_recomendacao = "2027-03-24"

        res = executar_analise_completa(req)
        rec = res.recomendacoes_colheita[0]

        self.assertEqual(
            rec.periodo_recomendado["data_inicio"],
            "2027-03-17",
        )
        self.assertEqual(
            rec.periodo_recomendado["data_fim"],
            "2027-03-24",
        )
    def test_colheita_sem_leituras_e_dados_insuficientes(self) -> None:
        # Lote 10 sem leituras, Lote 20 com apenas 2 leituras
        leituras = [
            LeituraInput(id=1, sensor_id=200, temperatura=26.0, umidade=55.0, data_hora=self.agora.isoformat()),
            LeituraInput(id=2, sensor_id=200, temperatura=27.0, umidade=56.0, data_hora=(self.agora - timedelta(hours=1)).isoformat()),
        ]
        req = construir_base_request(leituras=leituras)
        res = executar_analise_completa(req)
        por_lote = {r.lote_id: r for r in res.recomendacoes_colheita}

        self.assertFalse(por_lote[10].dados_suficientes)
        self.assertEqual(por_lote[10].classificacao, "atencao")
        self.assertIn("sem leituras", " ".join(por_lote[10].limitacoes).lower())

        self.assertFalse(por_lote[20].dados_suficientes)
        self.assertIn("amostra climática reduzida", " ".join(por_lote[20].limitacoes).lower())
    def test_colheita_desfavoravel_em_estresse_critico(self) -> None:
        leituras = [
            LeituraInput(id=i + 1, sensor_id=100, temperatura=41.0, umidade=25.0, data_hora=(self.agora - timedelta(hours=8 - i)).isoformat())
            for i in range(8)
        ]
        req = construir_base_request(leituras=leituras, dias_plantio=105, filtros=FiltrosAnalise(lote_id=10))
        res = executar_analise_completa(req)
        self.assertEqual(res.recomendacoes_colheita[0].classificacao, "desfavoravel")

    def test_exportacao_completa_vs_incompleta_vs_producao_insuficiente(self) -> None:
        # 1. Dados completos (produção + preços + comex + custos/prazos)
        req_ok = construir_base_request(
            dias_plantio=105,
            producao_kg=12000.0,
            incluir_precos=True,
            incluir_comex=True,
            incluir_custos=True,
            filtros=FiltrosAnalise(lote_id=10),
        )
        res_ok = executar_analise_completa(req_ok).recomendacoes_exportacao[0]
        self.assertFalse(res_ok.recomendacao_incompleta)
        self.assertEqual(res_ok.compatibilidade, "favoravel")
        self.assertEqual(res_ok.prazo_estimado_dias, 18)

        # 2. Ausência de custos/prazos e produção
        req_inc = construir_base_request(
            dias_plantio=105,
            producao_kg=None,
            incluir_precos=True,
            incluir_comex=True,
            incluir_custos=False,
            filtros=FiltrosAnalise(lote_id=10),
        )
        res_inc = executar_analise_completa(req_inc).recomendacoes_exportacao[0]
        self.assertTrue(res_inc.recomendacao_incompleta)
        self.assertEqual(res_inc.compatibilidade, "incompleta")
        self.assertIsNone(res_inc.custo_estimado)
        self.assertIsNone(res_inc.prazo_estimado_dias)

        # 3. Ausência de preço e logística
        req_sem_preco = construir_base_request(
            dias_plantio=105,
            producao_kg=5000.0,
            incluir_precos=False,
            incluir_comex=False,
            incluir_custos=False,
            filtros=FiltrosAnalise(lote_id=10),
        )
        res_sem = executar_analise_completa(req_sem_preco).recomendacoes_exportacao[0]
        self.assertTrue(res_sem.recomendacao_incompleta)
        self.assertTrue(any("preço" in item.lower() for item in res_sem.informacoes_ausentes))

        # 4. Produção insuficiente
        req_baixa = construir_base_request(
            dias_plantio=105,
            producao_kg=250.0,
            incluir_precos=True,
            incluir_comex=True,
            incluir_custos=True,
            filtros=FiltrosAnalise(lote_id=10),
        )
        res_baixa = executar_analise_completa(req_baixa).recomendacoes_exportacao[0]
        self.assertEqual(res_baixa.compatibilidade, "desfavoravel")

class TestEndpointsFastAPI(unittest.TestCase):
    def test_rotas_registradas_e_endpoints_fastapi(self) -> None:
        caminhos = {getattr(r, "path", None) for r in app.routes}
        for rota in (
            "/health",
            "/api/v1/pipeline/validar",
            "/api/v1/analise/clima",
            "/api/v1/recomendacoes/colheita",
            "/api/v1/recomendacoes/exportacao",
            "/api/v1/analise/completa",
            "/api/v1/demo/sintetico",
        ):
            self.assertIn(rota, caminhos)

        h = _executar_coro(health())
        self.assertEqual(h["status"], "ok")

        demo = _executar_coro(demo_sintetico_endpoint())
        self.assertTrue(demo.dados_sinteticos)
        self.assertEqual(demo.origem_dados, "sintetico_demonstracao")
        self.assertGreaterEqual(demo.qualidade_dados.total_leituras_descartadas, 2)
        self.assertGreaterEqual(len(demo.recomendacoes_colheita), 3)
        self.assertGreaterEqual(len(demo.recomendacoes_exportacao), 3)

        req_validada = AnaliseCompletaRequest.model_validate(construir_base_request().model_dump())
        comp = _executar_coro(analisar_completo_endpoint(req_validada))
        self.assertFalse(comp.dados_sinteticos)

        clima = _executar_coro(analisar_clima_endpoint(req_validada))
        self.assertIn("analise_climatica", clima)

        val = _executar_coro(validar_pipeline(req_validada))
        self.assertEqual(val.total_leituras_validas, 8)

    def test_autenticacao_por_token_de_servico(self) -> None:
        token_anterior = config_global.backend_ia_token
        config_global.backend_ia_token = "segredo-teste-ia"
        try:
            with self.assertRaises(HTTPException) as ctx_vazio:
                _executar_coro(verificar_token_servico(None))
            self.assertEqual(ctx_vazio.exception.status_code, 401)

            with self.assertRaises(HTTPException) as ctx_errado:
                _executar_coro(verificar_token_servico("errado"))
            self.assertEqual(ctx_errado.exception.status_code, 401)

            self.assertIsNone(_executar_coro(verificar_token_servico("segredo-teste-ia")))
        finally:
            config_global.backend_ia_token = token_anterior


if __name__ == "__main__":
    unittest.main()
