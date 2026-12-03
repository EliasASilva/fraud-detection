# Dados

Este projeto usa a base **PaySim**, do Kaggle.

1. Entre em https://www.kaggle.com/datasets/ealaxi/paysim1 (logado na sua conta)
2. Clique em **Download**. Vem um arquivo .zip de uns 180 MB.
3. Descompacte. Dentro há um CSV de uns 470 MB, com um nome parecido com
   `PS_20174392719_1491204439457_log.csv`.
4. Coloque esse CSV dentro da pasta `data/raw/`. Não precisa mudar o nome.

Nada desta pasta vai para o GitHub (está no `.gitignore`): o arquivo é grande
demais e a licença do Kaggle não permite redistribuir.

Só quer testar se o código roda, sem baixar nada? Rode
`python scripts/gerar_dados_exemplo.py`, que cria um arquivo pequeno e falso no
mesmo formato. Os números dele **não** servem para o portfólio.
