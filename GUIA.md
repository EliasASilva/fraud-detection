# Guia passo a passo (para você, Elias)

Mesmo processo do projeto de crédito. Faça um passo de cada vez.

## 1. Abrir o projeto
1. Descompacte o `fraud-detection.zip` (botão direito > **Extrair tudo...**).
2. No VS Code: **File > Open Folder** e escolha a pasta `fraud-detection`.
3. Abra o terminal: **Terminal > New Terminal** (ou `Ctrl + '`).

## 2. Criar o ambiente e instalar as bibliotecas
O `python` comum do seu computador está quebrado (o Anaconda antigo), então
criamos o ambiente chamando o Python 3.13 pelo endereço completo:
```
& "$env:LOCALAPPDATA\Python\pythoncore-3.13-64\python.exe" -m venv .venv
```
```
.venv\Scripts\activate
```
```
python -m pip install --upgrade pip
```
```
pip install -r requirements.txt
```
O último demora alguns minutos (o MLflow é grande).

## 3. Colocar os dados
Siga o `data/LEIA-ME.md`: baixe o PaySim no Kaggle e coloque o CSV em `data/raw/`.

## 4. Rodar o pipeline (bronze > prata > ouro)
```
python -m src.pipeline
```
Você vai ver as 3 camadas sendo criadas e as checagens de qualidade (OK / ATENÇÃO).
Com o arquivo real, leva cerca de 1 a 2 minutos.

## 5. Treinar os modelos
```
python -m src.treinar
```
No final aparece `README.md atualizado com os resultados`: os números reais já
entram no README sozinhos. Leva alguns minutos.

## 6. Ver o painel
```
streamlit run app/streamlit_app.py
```
Tire um print da tela inteira e salve em `reports/figuras/painel.png`
(é a imagem que aparece no topo do README).

## 7. Ver o histórico de experimentos (MLflow)
Pare o painel (`Ctrl + C`) e rode:
```
mlflow ui --backend-store-uri sqlite:///mlflow.db
```
Abra http://127.0.0.1:5000 no navegador. Cada treino aparece como uma linha,
com as métricas lado a lado. Tirar um print daqui também é ótimo para o LinkedIn.

## 8. Publicar no GitHub
1. Crie o repositório `fraud-detection` em https://github.com/new
   (público, **sem** README, sem .gitignore, sem licença).
2. No terminal:
```
git init
git add .
git status
```
Confira no `git status` que **não** aparecem: `data/raw/*.csv`, `data/lake/`,
`mlflow.db` e `.venv`. Se estiver tudo certo:
```
git commit -m "Projeto de detecção de fraude: pipeline medalhão, XGBoost, MLflow e painel"
git branch -M main
git remote add origin https://github.com/EliasASilva/fraud-detection.git
git push -u origin main
```

## Problemas comuns
| Erro | O que fazer |
|---|---|
| `No module named 'duckdb'` (ou xgboost, mlflow) | O ambiente não está ativo: rode `.venv\Scripts\activate` e tente de novo. |
| `Nenhum CSV em data/raw/` | O CSV não está na pasta certa. |
| `Checagens críticas falharam` | Abra `reports/qualidade.md` e me mande o print. |
| O treino demora muito | É normal com 2,7 milhões de linhas: espere uns minutos. |
