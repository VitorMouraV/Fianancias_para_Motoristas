# Finanças para motoristas de aplicativo

Aplicativo de desktop em Python e Tkinter para estimar quanto sobra de uma corrida e acompanhar o resultado do dia. O motorista informa distância, valor bruto e duração. O simulador apresenta o valor líquido, o ganho por quilômetro e o ganho por hora com base nos custos configurados.

## Uma corrida de exemplo

Considere uma corrida fictícia de **15 km**, com duração de **30 minutos** e receita bruta de **R$ 45,00**. A simulação abaixo usa consumo de 10 km/L, combustível a R$ 6,00/L, taxa de aplicativo de 20%, taxa fixa por corrida de R$ 0,00 e custo adicional de R$ 0,20 por quilômetro.

| Indicador | Cálculo | Resultado |
| --- | --- | ---: |
| Taxa do aplicativo | 20% de R$ 45,00 | R$ 9,00 |
| Combustível | 15 km ÷ 10 km/L × R$ 6,00/L | R$ 9,00 |
| Custo adicional | 15 km × R$ 0,20/km | R$ 3,00 |
| Resultado líquido da corrida | R$ 45,00 − R$ 9,00 − R$ 9,00 − R$ 3,00 | **R$ 24,00** |
| Ganho líquido por quilômetro | R$ 24,00 ÷ 15 km | **R$ 1,60/km** |
| Ganho líquido por hora de corrida | R$ 24,00 ÷ 0,5 h | **R$ 48,00/h** |

Os custos fixos do dia entram no fechamento, após a soma dos resultados das corridas. O ganho por hora usa os minutos de corrida informados.

## Executar no Windows

1. Baixe o projeto e abra o terminal na pasta que contém `videos.py`. É preciso ter Python 3 com Tkinter instalado.
2. Inicie o aplicativo.

   ```powershell
   py videos.py
   ```

   Se o comando do Python no seu computador for `python`, use `python videos.py`.

3. Em **Cadastro do Dia**, confira o consumo, o preço do combustível e as taxas. Salve a configuração.
4. Em **Simulador**, informe o valor, a distância e a duração. Use a aba **Corridas** para acompanhar os registros e **Fechamento** para ver o total do dia.

## Onde conferir os dados e as contas

| Arquivo | Conteúdo |
| --- | --- |
| [videos.py](videos.py) | Interface e cálculos. A função `compute_ride` calcula o resultado por corrida. A função `totals` consolida o dia. |
| [data/setup_day.csv](data/setup_day.csv) | Configurações de consumo, taxas, custos e metas. |
| [data/rides_day.csv](data/rides_day.csv) | Registros de corridas com distância, receita, custos e indicadores. |

As opções de exportação permitem salvar as corridas em CSV e o resumo do fechamento em TXT.
