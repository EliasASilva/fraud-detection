"""
rastreio.py
===========
Registro dos experimentos com MLflow.

Toda vez que você treina, o MLflow guarda: parâmetros usados, métricas,
gráficos e o modelo. Depois dá para comparar rodadas numa página web:

    mlflow ui --backend-store-uri sqlite:///mlflow.db

e abrir http://127.0.0.1:5000 no navegador.

É assim que times de dados mantêm o histórico: "o modelo de março tinha
PR-AUC de 0,85; o de abril, com a variável nova, foi para 0,88".

Se o MLflow não estiver instalado, o projeto continua rodando: só não registra.
"""

from contextlib import contextmanager

from src import config

try:
    import mlflow
    TEM_MLFLOW = True
except ImportError:  # pragma: no cover
    TEM_MLFLOW = False

URI = f"sqlite:///{(config.RAIZ / 'mlflow.db').as_posix()}"


@contextmanager
def rodada(nome):
    """Abre uma 'rodada' (run) no MLflow. Uso: with rodada('xgboost') as r: ..."""
    if not TEM_MLFLOW:
        yield _SemMlflow()
        return
    mlflow.set_tracking_uri(URI)
    mlflow.set_experiment("deteccao-fraude")
    with mlflow.start_run(run_name=nome):
        yield _ComMlflow()


class _ComMlflow:
    def parametros(self, d):
        mlflow.log_params(d)

    def metricas(self, d):
        mlflow.log_metrics({k: float(v) for k, v in d.items()})

    def arquivo(self, caminho):
        mlflow.log_artifact(str(caminho))


class _SemMlflow:
    def parametros(self, d): pass
    def metricas(self, d): pass
    def arquivo(self, caminho): pass
