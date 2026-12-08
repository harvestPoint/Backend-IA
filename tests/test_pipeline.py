"""Testes unitários do pipeline de ingestão, limpeza e validação."""

from __future__ import annotations

from datetime import datetime, timedelta
import unittest

from app.config import ConfiguracaoIA
from app.pipeline.cleaning import limpar_e_validar_leituras
from app.pipeline.ingestion import ingerir_dados
from app.schemas import LeituraInput
from tests.helpers import FUSO, construir_base_request


class TestPipelineLimpeza(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = ConfiguracaoIA()
        self.agora = datetime(2026, 12, 8, 12, 0, 0, tzinfo=FUSO)

    def test_dados_validos_sao_preservados(self) -> None:
        req = construir_base_request()
        dados = ingerir_dados(req)
        res = limpar_e_validar_leituras(dados, self.cfg)
        self.assertEqual(res.resumo.total_leituras_recebidas, 8)
        self.assertEqual(res.resumo.total_leituras_validas, 8)
        self.assertEqual(res.resumo.total_leituras_descartadas, 0)
        self.assertEqual(res.resumo.taxa_aproveitamento_pct, 100.0)

    def test_valores_ausentes_sao_descartados_com_motivo(self) -> None:
        leituras = [
            LeituraInput(id=1, sensor_id=100, temperatura=None, umidade=55.0, data_hora=self.agora.isoformat()),
            LeituraInput(id=2, sensor_id=100, temperatura=28.0, umidade=None, data_hora=self.agora.isoformat()),
            LeituraInput(id=3, sensor_id=100, temperatura=28.0, umidade=55.0, data_hora=None),
            LeituraInput(id=4, sensor_id=100, temperatura=28.0, umidade=55.0, data_hora=self.agora.isoformat()),
        ]
        req = construir_base_request(leituras=leituras)
        res = limpar_e_validar_leituras(ingerir_dados(req), self.cfg)
        self.assertEqual(res.resumo.total_leituras_validas, 1)
        self.assertEqual(res.resumo.total_leituras_descartadas, 3)
        self.assertEqual(res.resumo.descartes_por_categoria["valor_nulo_ou_invalido"], 2)
        self.assertEqual(res.resumo.descartes_por_categoria["data_invalida"], 1)

    def test_duplicidades_sao_removidas(self) -> None:
        ts = self.agora.isoformat()
        ts_utc = self.agora.astimezone().isoformat()
        leituras = [
            LeituraInput(id=1, sensor_id=100, temperatura=28.0, umidade=55.0, data_hora=ts),
            LeituraInput(id=2, sensor_id=100, temperatura=28.0, umidade=55.0, data_hora=ts_utc),
        ]
        req = construir_base_request(leituras=leituras)
        res = limpar_e_validar_leituras(ingerir_dados(req), self.cfg)
        self.assertEqual(res.resumo.total_leituras_validas, 1)
        self.assertEqual(res.resumo.descartes_por_categoria["duplicidade_timestamp"], 1)

    def test_valores_invalidos_e_inconsistencia_sensor_lote(self) -> None:
        leituras = [
            LeituraInput(id=1, sensor_id=100, temperatura=-55.0, umidade=50.0, data_hora=self.agora.isoformat()),
            LeituraInput(id=2, sensor_id=100, temperatura=28.0, umidade=120.0, data_hora=(self.agora - timedelta(minutes=10)).isoformat()),
            LeituraInput(id=3, sensor_id=100, lote_id=20, temperatura=28.0, umidade=50.0, data_hora=(self.agora - timedelta(minutes=20)).isoformat()),
            LeituraInput(id=4, sensor_id=999, temperatura=28.0, umidade=50.0, data_hora=(self.agora - timedelta(minutes=30)).isoformat()),
        ]
        req = construir_base_request(leituras=leituras)
        res = limpar_e_validar_leituras(ingerir_dados(req), self.cfg)
        self.assertEqual(res.resumo.total_leituras_validas, 0)
        self.assertEqual(res.resumo.descartes_por_categoria["fora_faixa_fisica_sensor"], 2)
        self.assertEqual(res.resumo.descartes_por_categoria["inconsistencia_sensor_lote"], 1)
        self.assertEqual(res.resumo.descartes_por_categoria["sensor_nao_cadastrado"], 1)

    def test_diferencia_extremo_climatico_legitimo_de_erro_sensor(self) -> None:
        leituras = [
            # Condição normal seguida de onda de calor plausível no Vale do São Francisco (39.5 °C) -> PRESERVADO
            LeituraInput(id=1, sensor_id=100, temperatura=34.0, umidade=45.0, data_hora=(self.agora - timedelta(hours=2)).isoformat()),
            LeituraInput(id=2, sensor_id=100, temperatura=39.5, umidade=32.0, data_hora=(self.agora - timedelta(hours=1)).isoformat()),
            # Salto abrupto de +19 °C em 5 minutos (erro elétrico transitório) -> DESCARTADO
            LeituraInput(id=3, sensor_id=100, temperatura=20.0, umidade=32.0, data_hora=(self.agora - timedelta(minutes=55)).isoformat()),
            # Valor fisicamente no range DHT22 (72 °C) mas implausível ao ar livre -> DESCARTADO
            LeituraInput(id=4, sensor_id=100, temperatura=72.0, umidade=30.0, data_hora=(self.agora - timedelta(minutes=40)).isoformat()),
        ]
        req = construir_base_request(leituras=leituras)
        res = limpar_e_validar_leituras(ingerir_dados(req), self.cfg)
        self.assertEqual(res.resumo.total_leituras_validas, 2)
        self.assertEqual(res.resumo.eventos_extremos_preservados, 1)
        self.assertEqual(res.resumo.descartes_por_categoria["salto_abrupto_erro_sensor"], 1)
        self.assertEqual(res.resumo.descartes_por_categoria["extremo_implausivel_medicao"], 1)

    def test_datas_inconsistentes_e_futuras(self) -> None:
        leituras = [
            LeituraInput(id=1, sensor_id=100, temperatura=28.0, umidade=55.0, data_hora="2026-13-45"),
            LeituraInput(id=2, sensor_id=100, temperatura=28.0, umidade=55.0, data_hora=(self.agora + timedelta(hours=3)).isoformat()),
            # Formato brasileiro legado padronizado corretamente
            LeituraInput(id=3, sensor_id=100, temperatura=28.0, umidade=55.0, data_hora="08/12/2026 10:30:00"),
        ]
        req = construir_base_request(leituras=leituras)
        res = limpar_e_validar_leituras(ingerir_dados(req), self.cfg)
        self.assertEqual(res.resumo.total_leituras_validas, 1)
        self.assertEqual(res.resumo.descartes_por_categoria["data_invalida"], 1)
        self.assertEqual(res.resumo.descartes_por_categoria["data_futura"], 1)


if __name__ == "__main__":
    unittest.main()
