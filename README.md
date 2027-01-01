# Data Pilot

**Painel de vendas e assistente em português, desenvolvidos em Python para o desafio de projeto da DIO.**

Quanto a loja faturou, em média, por pedido e por cliente? O Data Pilot permite explorar essas perguntas de duas formas. No **Painel**, os filtros atualizam os indicadores e os gráficos. Em **Conversa**, o modelo escolhe uma ferramenta e o Python calcula a resposta sobre a mesma base.

![Painel de 2025 com indicadores, receita por mês, ranking de cidades e situação dos pedidos](docs/painel.png)

## O que os dados mostram

A base tem 500 pedidos entre janeiro e dezembro de 2025. Dos 295 pedidos concluídos, 94 clientes distintos geraram **R$ 653.416,96** em receita. Outros 205 pedidos foram cancelados, o equivalente a **41,00%** do total.

| Pergunta | Resultado no ano |
| --- | ---: |
| Quanto valeu cada pedido concluído, em média? | R$ 2.214,97 |
| Quanto cada cliente gerou em receita, em média? | R$ 6.951,24 |
| Qual mês registrou a maior receita? | Dezembro, R$ 85.634,82 |
| Qual cidade liderou as vendas por receita? | Porto Alegre, R$ 74.048,64 |

### Melhoria principal · Receita média por cliente

Um cliente pode fazer várias compras. Para entender essa diferença, acrescentei o indicador **receita por cliente** ao painel e ao catálogo do agente. O ticket médio divide a receita pelos 295 pedidos concluídos. Já a nova métrica divide a mesma receita pelos 94 clientes que concluíram pelo menos uma compra.

Em cada categoria, a contagem de clientes é refeita. Somar as contagens das categorias poderia contar uma mesma pessoa mais de uma vez. A média considera apenas o período selecionado.

O projeto também inclui um ranking das cinco cidades com maior receita, filtros de datas, a identificação do mês de maior faturamento e a exportação do recorte em CSV.

## Como executar

Use **Python 3.12**. Abra o terminal na pasta que contém [app.py](app.py) e [requirements.txt](requirements.txt). A base tratada já está incluída. É possível começar sem chave de API.

### Windows · PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

### macOS ou Linux

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

Acesse [localhost:8501](http://localhost:8501) ou o endereço exibido no terminal. Para encerrar, pressione Ctrl+C. Nos próximos comandos, se estiver no PowerShell sem ativar o ambiente, substitua `python` por `.\.venv\Scripts\python.exe`.

## Como ativar o agente

1. Crie uma chave na [página de chaves do OpenRouter](https://openrouter.ai/settings/keys).
2. Na raiz do projeto, copie [.env.example](.env.example) para um arquivo local chamado `.env`. Use `Copy-Item .env.example .env` no PowerShell ou `cp .env.example .env` no macOS e Linux. Se já houver um arquivo configurado, edite-o diretamente.
3. Preencha `OPENROUTER_API_KEY` com a chave e mantenha `OPENROUTER_MODEL=openrouter/free`.
4. Reinicie o Streamlit. Abra **Conversa** e confira se a opção **Usar OpenRouter** está ativa.

A chave é lida pelo servidor Python. O [.gitignore](.gitignore) exclui credenciais e o ambiente virtual. Mantenha a chave fora de commits e capturas de tela.

### Uma pergunta para conferir o resultado

Com todas as categorias e o ano inteiro selecionados, pergunte **“Qual foi a receita média por cliente?”**. A resposta esperada usa `receita_por_cliente` e retorna **R$ 6.951,24**. Mude o filtro para **Acessórios** e repita. O resultado passa para **R$ 2.622,90**.

Também é possível testar uma chamada real pelo terminal após configurar a chave.

```bash
python verificar_openrouter.py
```

O [verificador](verificar_openrouter.py) compara a ferramenta selecionada, o intervalo e o valor retornados com a referência calculada pelo Python. Pode consumir a cota da API. A disponibilidade e o tempo de resposta do [roteador gratuito](https://openrouter.ai/openrouter/free) variam. Se trocar de modelo, confira o [suporte à chamada de ferramentas](https://openrouter.ai/docs/guides/features/tool-calling).

### Demonstração sem chave

Sem a chave, o app exibe **Modo local · sem IA**. Nesse modo, palavras-chave identificam uma pergunta por vez. Use as sugestões da tela ou experimente “Qual o faturamento de Acessórios em março?”. Para intervalos personalizados, selecione as datas no painel.

A captura abaixo mostra a aplicação em execução no modo local. As duas respostas exibem a divisão usada, os filtros e o nome da ferramenta.

![Conversa local comparando receita por cliente e ticket médio com os dados do painel](docs/conversa.png)

## Como o agente consulta os dados

O [agente](agente.py) envia a pergunta, os filtros e as definições das ferramentas ao OpenRouter com `tool_choice="auto"`. Para manter o contexto, pode incluir as duas últimas interações com o modelo. A aplicação não envia linhas do CSV nem identificadores individuais de clientes. Evite escrever informações pessoais no chat.

O [catálogo](ferramentas.py) valida o nome da função e os parâmetros opcionais `categoria`, `inicio` e `fim`. As datas seguem o formato `AAAA-MM-DD` e incluem os dois extremos. Uma pergunta pode restringir os filtros ativos. Para ampliar o período ou mudar de categoria, altere os filtros na tela. A alteração limpa a conversa.

| Ferramenta | Cálculo em Python |
| --- | --- |
| `receita_total` | Soma da receita de pedidos concluídos |
| `pedidos_concluidos` | Contagem de pedidos concluídos distintos |
| `ticket_medio` | Receita dividida pelos pedidos concluídos |
| `clientes_unicos` | Clientes distintos com uma ou mais compras concluídas |
| `taxa_cancelamento` | Pedidos cancelados divididos por todos os pedidos do recorte, em porcentagem |
| `receita_por_cliente` | Receita dividida pelos clientes únicos |
| `receita_mensal` | Receita por mês, incluindo meses sem vendas |
| `melhor_mes` | Maior receita mensal e todos os meses empatados nesse valor |
| `top_cidades` | As cinco maiores receitas por cidade, com desempate alfabético |

O Python executa apenas as operações do catálogo. O agente devolve o resultado agregado ao modelo com o identificador da chamada. A interface exibe os números calculados diretamente e reserva à IA uma explicação curta. Frases com algarismos ou símbolos monetários são descartadas. Se não houver ferramenta válida, a interface informa que a consulta falhou. O modelo ainda pode escolher uma métrica inadequada, por isso o nome da função e o recorte ficam visíveis.

## Origem e preparação da base

O arquivo [sales.csv](dados/sales.csv) foi fornecido com o desafio Data Pilot da DIO. Cada linha identifica um pedido da loja. Há cinco categorias, doze cidades e quatro canais de venda. A implementação foi construída com base no enunciado e nesse arquivo.

O script [preparar_dados.py](preparar_dados.py) converte as datas, remove espaços, normaliza os status, verifica quantidades e preços e exclui linhas duplicadas. A base original tem cinco grafias de status e nenhum pedido duplicado. Um mesmo identificador com dados conflitantes interrompe a preparação para evitar perda silenciosa.

A receita é a quantidade multiplicada pelo preço unitário em pedidos concluídos. Cancelamentos ficam com receita zero e permanecem na base para o cálculo da taxa. O arquivo [sales_limpo.csv](dados/sales_limpo.csv) usa UTF-8 com BOM, separador `;` e vírgula decimal. As somas são feitas em centavos e as médias usam arredondamento decimal para duas casas. Médias sem denominador aparecem como um traço.

Para recriar a base tratada, execute o comando abaixo.

```bash
python preparar_dados.py
```

O botão **Exportar CSV** baixa os pedidos do recorte com os dois status. Ao somar a coluna de receita no arquivo exportado, o resultado deve coincidir com o cartão do painel.

## Testes e organização

```bash
python -m unittest discover -s tests -v
```

Os testes rodam sem acesso à rede. Eles verificam [limpeza e métricas](tests/test_dados.py), [ferramentas e respostas simuladas do OpenRouter](tests/test_agente.py) e [navegação e filtros do Streamlit](tests/test_interface.py). A verificação real do OpenRouter é separada.

As regras de negócio ficam em [metricas.py](metricas.py). O [módulo visual](visual.py) monta os cartões, o gráfico Plotly e as respostas, com estilos em [estilo.css](estilo.css) e o tema em [config.toml](.streamlit/config.toml).
