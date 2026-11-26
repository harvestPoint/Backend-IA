"""Orquestrador central do sistema HarvestPoint AgroBusiness AI em Python.

Gerencia o ciclo de vida dos modelos Random Forest em memória (carregamento inicial,
persistência atômica via `joblib`, *hot-reload* após retreinamento e execução
integrada de previsão de colheita, finanças e zoneamento IoT).
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any, Sequence

import joblib

from app.config import ConfiguracaoServico, carregar_configuracao
from app.dominio.dados_embrapa import normalizar_identificador_cultura
from app.ml.modelo_colheita_rf import (
    ModeloColheitaArtefato,
    prever_mes_colheita,
    treinar_modelo_colheita,
)
from app.ml.modelo_payback_rf import (
    ModeloPaybackArtefato,
    prever_payback_financeiro,
    treinar_modelo_payback,
)
from app.ml.modelo_viabilidade_rf import (
    ModeloViabilidadeArtefato,
    classificar_viabilidade,
    treinar_modelo_viabilidade,
)
from app.ml.motor_feedback import (
    carregar_historico_feedback,
    carregar_registro_modelos,
    garantir_diretorios,
    registrar_feedback_agricultor,
    salvar_joblib_atomico,
)
from app.servicos.otimizador_zoneamento import otimizar_zoneamento

logger = logging.getLogger(__name__)


class MotorIA:
    """Serviço stateful que mantém os modelos Random Forest aquecidos em memória."""

    def __init__(self, config: ConfiguracaoServico | None = None) -> None:
        self.config = config or carregar_configuracao()
        self._lock = threading.RLock()
        self.modelo_colheita: ModeloColheitaArtefato | None = None
        self.modelo_payback: ModeloPaybackArtefato | None = None
        self.modelo_viabilidade: ModeloViabilidadeArtefato | None = None
        self.inicializado: bool = False

    def _caminho_modelo_colheita(self) -> Path:
        return self.config.dir_modelos / "modelo_colheita_rf.joblib"

    def _caminho_modelo_payback(self) -> Path:
        return self.config.dir_modelos / "modelo_payback_rf.joblib"

    def _caminho_modelo_viabilidade(self) -> Path:
        return self.config.dir_modelos / "modelo_viabilidade_rf.joblib"

    def inicializar(self, forcar_retreino: bool = False) -> bool:
        """Carrega os artefatos `.joblib` do disco ou treina os modelos iniciais."""
        with self._lock:
            garantir_diretorios(self.config.dir_dados, self.config.dir_modelos)

            caminho_colheita = self._caminho_modelo_colheita()
            if not forcar_retreino and caminho_colheita.exists():
                try:
                    self.modelo_colheita = joblib.load(caminho_colheita)
                except Exception as exc:
                    logger.warning("Falha ao carregar modelo de colheita; retreinando: %s", exc)
                    self.modelo_colheita = self._treinar_e_salvar_colheita(caminho_colheita)
            else:
                self.modelo_colheita = self._treinar_e_salvar_colheita(caminho_colheita)

            caminho_payback = self._caminho_modelo_payback()
            if not forcar_retreino and caminho_payback.exists():
                try:
                    self.modelo_payback = joblib.load(caminho_payback)
                except Exception as exc:
                    logger.warning("Falha ao carregar modelo de payback; retreinando: %s", exc)
                    self.modelo_payback = self._treinar_e_salvar_payback(caminho_payback)
            else:
                self.modelo_payback = self._treinar_e_salvar_payback(caminho_payback)

            caminho_viab = self._caminho_modelo_viabilidade()
            if not forcar_retreino and caminho_viab.exists():
                try:
                    self.modelo_viabilidade = joblib.load(caminho_viab)
                except Exception as exc:
                    logger.warning("Falha ao carregar modelo de viabilidade; retreinando: %s", exc)
                    self.modelo_viabilidade = self._treinar_e_salvar_viabilidade(caminho_viab)
            else:
                self.modelo_viabilidade = self._treinar_e_salvar_viabilidade(caminho_viab)

            self.inicializado = True
            return True

    def _treinar_e_salvar_colheita(self, destino: Path) -> ModeloColheitaArtefato:
        modelo = treinar_modelo_colheita(
            n_arvores=self.config.n_arvores_colheita,
            seed=self.config.seed_padrao,
        )
        salvar_joblib_atomico(modelo, destino)
        return modelo

    def _treinar_e_salvar_payback(self, destino: Path) -> ModeloPaybackArtefato:
        modelo = treinar_modelo_payback(
            n_arvores=self.config.n_arvores_financeiro,
            seed=self.config.seed_padrao,
        )
        salvar_joblib_atomico(modelo, destino)
        return modelo

    def _treinar_e_salvar_viabilidade(self, destino: Path) -> ModeloViabilidadeArtefato:
        modelo = treinar_modelo_viabilidade(
            n_arvores=self.config.n_arvores_financeiro,
            seed=self.config.seed_padrao,
        )
        salvar_joblib_atomico(modelo, destino)
        return modelo

    def obter_modelo_colheita(self) -> ModeloColheitaArtefato:
        """Retorna o modelo de colheita ativo em memória, inicializando se necessário."""
        with self._lock:
            if not self.inicializado or self.modelo_colheita is None:
                self.inicializar()
            assert self.modelo_colheita is not None
            return self.modelo_colheita

    def recarregar_modelo_colheita(self) -> bool:
        """Recarrega o modelo de colheita atualizado do disco (*hot-reload*)."""
        with self._lock:
            caminho = self._caminho_modelo_colheita()
            if caminho.exists():
                self.modelo_colheita = joblib.load(caminho)
                return True
            return False

    def prever_colheita(self, dados_entrada: Any) -> dict[str, Any]:
        """Executa inferência do mês de colheita usando o modelo ativo."""
        modelo = self.obter_modelo_colheita()
        return prever_mes_colheita(modelo, dados_entrada)

    def registrar_feedback(
        self,
        dados_entrada: dict[str, Any],
        mes_previsto: int,
        aceito: bool,
        mes_corrigido: int | None = None,
        recomendacao_id: int | None = None,
        id_feedback: str | None = None,
        gatilho_retreino: int | None = None,
    ) -> dict[str, Any]:
        """Registra o feedback e recarrega o modelo em memória se houver retreinamento."""
        if not self.inicializado:
            self.inicializar()

        resultado = registrar_feedback_agricultor(
            dados_entrada=dados_entrada,
            mes_previsto=mes_previsto,
            aceito=aceito,
            mes_corrigido=mes_corrigido,
            recomendacao_id=recomendacao_id,
            id_feedback=id_feedback,
            gatilho_retreino=gatilho_retreino or self.config.gatilho_retreino,
            dir_dados=self.config.dir_dados,
            dir_modelos=self.config.dir_modelos,
            n_arvores=self.config.n_arvores_colheita,
        )

        if resultado.get("retreino_executado"):
            self.recarregar_modelo_colheita()

        return resultado

    def processar_planejamento(
        self,
        area_hectares: float,
        investimento_inicial: float,
        culturas_desejadas: Sequence[str],
        mes_evento_inicial: int = 8,
        tipo_irrigacao: str = "Gotejamento",
        regiao: str = "Vale do São Francisco",
        risco_climatico: float = 0.20,
    ) -> dict[str, Any]:
        """Executa o diagnóstico completo integrando colheita, payback, viabilidade e IoT."""
        with self._lock:
            if not self.inicializado:
                self.inicializar()
            assert self.modelo_colheita is not None
            assert self.modelo_payback is not None
            assert self.modelo_viabilidade is not None

            cultura_principal = normalizar_identificador_cultura(
                culturas_desejadas[0] if culturas_desejadas else "manga"
            )

            res_colheita = prever_mes_colheita(
                self.modelo_colheita,
                {
                    "cultura": cultura_principal,
                    "mes_evento_inicial": int(mes_evento_inicial),
                    "area_ha": float(area_hectares),
                    "tipo_irrigacao": tipo_irrigacao,
                    "risco_climatico": float(risco_climatico),
                },
            )

            res_financeiro = prever_payback_financeiro(
                self.modelo_payback,
                area_total=float(area_hectares),
                investimento_inicial=float(investimento_inicial),
                culturas=culturas_desejadas,
                risco_climatico=float(risco_climatico),
            )

            res_viabilidade = classificar_viabilidade(
                self.modelo_viabilidade,
                area_total=float(area_hectares),
                investimento_inicial=float(investimento_inicial),
                culturas=culturas_desejadas,
                risco_climatico=float(risco_climatico),
            )

            res_zoneamento = otimizar_zoneamento(
                area_total=float(area_hectares),
                culturas=culturas_desejadas,
                tipo_irrigacao_usuario=tipo_irrigacao,
            )

        linhas_lotes: list[str] = []
        for lote in res_zoneamento["lotes"]:
            qtd = int(lote["sensores_iot"])
            texto_sensores = f"instalar {qtd} sensores" if qtd > 1 else f"instalar {qtd} sensor"
            if lote["lote"] == "Lote 01":
                texto_sensores += " IoT"
            linhas_lotes.append(
                f"• {lote['lote']} ({lote['area_ha']:.0f} ha): {lote['detalhes']} ({texto_sensores})."
            )

        dicas_fmt = [
            f"{idx}. {dica}"
            for idx, dica in enumerate(res_zoneamento["dicas_inteligentes"][:2], start=1)
        ]

        relatorio_texto = "\n".join(
            [
                "🌾 Diagnóstico do seu Modelo de Negócio — HarvestPoint Python",
                f"• ⏳ Tempo Estimado para o Lucro (Payback): {res_financeiro['tempo_estimado_payback']}.",
                f"• 💰 Ponto de Equilíbrio: {res_financeiro['ponto_equilibrio']}",
                (
                    f"• 📅 Previsão do Mês de Colheita: {res_colheita['nome_mes_colheita']} "
                    f"(Confiança: {res_colheita['confianca_percentual']:.1f}%)"
                ),
                "",
                "💡 Dicas Inteligentes da IA para Maximizar o Lucro:",
                *dicas_fmt,
                "",
                "📐 Organização Recomendada dos Lotes:",
                *linhas_lotes,
            ]
        )

        return {
            "sucesso": True,
            "nome_ia": "HarvestPoint AgroBusiness AI (Python / scikit-learn Random Forest)",
            "versao_ia": self.modelo_colheita.versao,
            "entrada": {
                "area_hectares": float(area_hectares),
                "investimento_inicial": float(investimento_inicial),
                "culturas_desejadas": list(culturas_desejadas),
                "mes_evento_inicial": int(mes_evento_inicial),
                "tipo_irrigacao": tipo_irrigacao,
                "regiao": regiao,
            },
            "diagnostico_exibicao": relatorio_texto,
            "previsao_colheita": res_colheita,
            "camada_1_regressao": res_financeiro,
            "camada_2_classificacao": res_viabilidade,
            "camada_3_zoneamento": res_zoneamento,
        }

    def obter_status_modelo(self) -> dict[str, Any]:
        """Retorna métricas do modelo ativo e contadores acumulados de feedback."""
        modelo = self.obter_modelo_colheita()
        historico = carregar_historico_feedback(self.config.dir_dados)
        registro = carregar_registro_modelos(self.config.dir_modelos)

        if historico.empty:
            total = aceitos = corrigidos = sem_correcao = 0
        else:
            aceitos_mask = historico["aceito"].astype(str).str.lower().isin({"true", "1"})
            corrigidos_mask = historico["mes_corrigido"].notna()
            total = int(len(historico))
            aceitos = int(aceitos_mask.sum())
            corrigidos = int(corrigidos_mask.sum())
            sem_correcao = int((~aceitos_mask & ~corrigidos_mask).sum())

        return {
            "versao_ativa": modelo.versao,
            "algoritmo": f"RandomForestClassifier (scikit-learn, {modelo.n_arvores} árvores)",
            "data_treinamento": modelo.data_treinamento,
            "oob_score": modelo.oob_score,
            "num_amostras_treino": modelo.num_amostras,
            "total_feedbacks_acumulados": total,
            "feedbacks_aceitos": aceitos,
            "feedbacks_corrigidos": corrigidos,
            "feedbacks_rejeitados_sem_correcao": sem_correcao,
            "historico_versoes": registro,
        }
