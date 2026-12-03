"""
pipeline.py
===========
Monta o "data lake" em 3 camadas (arquitetura medalhão) usando DuckDB + SQL.

    BRONZE  -> o CSV do Kaggle do jeito que chegou, só convertido para Parquet
    PRATA   -> dados limpos e padronizados       (sql/prata.sql)
    OURO    -> variáveis prontas para o modelo   (sql/ouro.sql)

Por que separar em camadas?
    * Se der problema no modelo, dá para voltar uma camada e investigar.
    * Cada camada tem uma responsabilidade só, o que facilita manutenção.
    * É o padrão usado em empresas (Databricks, por exemplo, usa esse nome).

Por que DuckDB?
    É um banco de dados analítico que roda dentro do Python, sem instalar
    servidor. Ele processa milhões de linhas em segundos e entende SQL.

Por que Parquet?
    Formato de arquivo colunar e comprimido: o CSV de ~470 MB vira ~150 MB
    e é lido muito mais rápido. É o formato padrão de data lakes.

Uso, na raiz do projeto:
    python -m src.pipeline
"""

import time

from src import config

try:
    import duckdb
except ImportError:  # pragma: no cover
    duckdb = None


# =============================================================================
# Utilidades
# =============================================================================
def conectar():
    if duckdb is None:
        raise ImportError("Instale o DuckDB: pip install duckdb")
    config.PASTA_LAKE.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(config.ARQUIVO_BANCO))


def executar_arquivo_sql(con, nome_arquivo):
    """Lê um arquivo .sql e executa cada comando (separados por ponto e vírgula)."""
    texto = (config.PASTA_SQL / nome_arquivo).read_text(encoding="utf-8")
    # remove os comentários (linhas que começam com --) antes de separar
    linhas = [l for l in texto.splitlines() if not l.strip().startswith("--")]
    for comando in "\n".join(linhas).split(";"):
        if comando.strip():
            con.execute(comando)


def exportar_parquet(con, tabela, pasta):
    pasta.mkdir(parents=True, exist_ok=True)
    destino = (pasta / f"{tabela}.parquet").as_posix()
    con.execute(f"COPY {tabela} TO '{destino}' (FORMAT PARQUET)")


def contar(con, tabela):
    return con.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0]


def num(n):
    return f"{n:,}".replace(",", ".")


# =============================================================================
# Checagens de qualidade (rodam na camada prata)
# =============================================================================
# Cada checagem é uma consulta que CONTA linhas com problema.
# "critica" = se falhar, o pipeline para (dado errado não pode chegar ao modelo).
CHECAGENS = [
    ("Campos obrigatórios vazios",
     """SELECT COUNT(*) FROM prata_transacoes
        WHERE passo IS NULL OR tipo IS NULL OR valor IS NULL OR eh_fraude IS NULL""", True),
    ("IDs repetidos",
     "SELECT COUNT(*) - COUNT(DISTINCT id) FROM prata_transacoes", True),
    ("Tipo de transação desconhecido",
     """SELECT COUNT(*) FROM prata_transacoes
        WHERE tipo NOT IN ('CASH_IN','CASH_OUT','DEBIT','PAYMENT','TRANSFER')""", True),
    ("Saldos negativos",
     """SELECT COUNT(*) FROM prata_transacoes
        WHERE saldo_origem_antes < 0 OR saldo_origem_depois < 0
           OR saldo_destino_antes < 0 OR saldo_destino_depois < 0""", True),
    ("Alvo fora de 0/1",
     "SELECT COUNT(*) FROM prata_transacoes WHERE eh_fraude NOT IN (0, 1)", True),
    # As próximas são informativas: não param o pipeline, mas vão para o relatório
    ("Fraudes fora de TRANSFER/CASH_OUT (informativo)",
     """SELECT COUNT(*) FROM prata_transacoes
        WHERE eh_fraude = 1 AND tipo NOT IN ('TRANSFER','CASH_OUT')""", False),
    ("Saldo da origem não fecha (informativo)",
     """SELECT COUNT(*) FROM prata_transacoes
        WHERE ABS(saldo_origem_antes - valor - saldo_origem_depois) > 0.01""", False),
]


def checar_qualidade(con):
    resultados = []
    total = contar(con, "prata_transacoes")
    for nome, sql, critica in CHECAGENS:
        problemas = con.execute(sql).fetchone()[0]
        status = "OK" if problemas == 0 else ("FALHOU" if critica else "ATENÇÃO")
        resultados.append((nome, problemas, problemas / total, status))
        print(f"    [{status:^7}] {nome}: {num(problemas)}")

    config.PASTA_RELATORIOS.mkdir(exist_ok=True)
    linhas = ["# Relatório de qualidade dos dados (camada prata)", "",
              f"Total de transações: {num(total)}", "",
              "| Checagem | Linhas com problema | % | Status |", "|---|---|---|---|"]
    for nome, p, pct, status in resultados:
        pct_br = f"{pct * 100:.2f}%".replace(".", ",")
        linhas.append(f"| {nome} | {num(p)} | {pct_br} | {status} |")
    (config.PASTA_RELATORIOS / "qualidade.md").write_text("\n".join(linhas), encoding="utf-8")

    falhas = [r[0] for r in resultados if r[3] == "FALHOU"]
    if falhas:
        raise ValueError(f"Checagens críticas falharam: {falhas}. Veja reports/qualidade.md")


# =============================================================================
# As 3 camadas
# =============================================================================
def camada_bronze(con):
    arquivos = sorted(config.PASTA_BRUTO.glob(config.PADRAO_CSV))
    if not arquivos:
        raise FileNotFoundError(
            "Nenhum CSV em data/raw/. Baixe o PaySim no Kaggle (veja data/LEIA-ME.md) "
            "ou rode: python scripts/gerar_dados_exemplo.py"
        )
    # Se houver mais de um CSV (ex.: o de exemplo e o real), usa o MAIOR
    csv = max(arquivos, key=lambda a: a.stat().st_size)
    if len(arquivos) > 1:
        print(f"    {len(arquivos)} CSVs em data/raw/, usando o maior: {csv.name}")
    csv = csv.as_posix()
    # row_number() cria um ID para cada transação (o arquivo original não tem)
    con.execute(f"""
        CREATE OR REPLACE TABLE bronze_transacoes AS
        SELECT row_number() OVER () AS id, *
        FROM read_csv_auto('{csv}')
    """)
    exportar_parquet(con, "bronze_transacoes", config.BRONZE)


def camada_prata(con):
    executar_arquivo_sql(con, "prata.sql")
    checar_qualidade(con)
    exportar_parquet(con, "prata_transacoes", config.PRATA)


def camada_ouro(con):
    executar_arquivo_sql(con, "ouro.sql")
    exportar_parquet(con, "ouro_transacoes", config.OURO)


def main():
    con = conectar()
    for nome, etapa, tabela in [("BRONZE", camada_bronze, "bronze_transacoes"),
                                ("PRATA", camada_prata, "prata_transacoes"),
                                ("OURO", camada_ouro, "ouro_transacoes")]:
        inicio = time.time()
        print(f"Camada {nome}...")
        etapa(con)
        print(f"    {num(contar(con, tabela))} linhas em {time.time() - inicio:.1f}s")
    con.close()
    print("Pipeline concluído! Tabelas em data/lake/ (arquivos .parquet e fraude.duckdb)")


if __name__ == "__main__":
    main()
