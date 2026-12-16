# Formato JSON dos arquivos de teste

Este documento descreve o arquivo gerado pelo botão **Exportar testes…** e lido
pelo botão **Importar testes…** do Testador de Concorrência HTTP.

O arquivo contém todos os testes de requisições salvos no cadastro, seus casos e
o contexto compartilhado de execução. A marcação da coluna **Executar** não
limita a exportação. Edições precisam ser salvas antes de exportar.

O formato atual é **`http-tester-tests`, versão `1`**. Esta versão é independente
da versão 3 do cadastro local `data/tests.json`.

## 1. Organização geral

```text
objeto raiz
├── format
├── version
├── context
│   └── synchronize_start
└── tests[]
    ├── identificação do teste
    ├── valores padrão da requisição
    ├── parâmetros de execução
    └── cases[]
        ├── identificação do caso
        └── substituições de URL, headers e body
```

O exportador escreve JSON em UTF-8, com indentação de dois espaços e caracteres
acentuados preservados. O importador também aceita UTF-8 com BOM.

## 2. Objeto raiz

Todos os campos desta seção são escritos pelo exportador.

| Campo | Tipo JSON | Descrição |
| --- | --- | --- |
| `format` | string | Identificador fixo: `"http-tester-tests"`. |
| `version` | integer | Versão do formato portátil. Atualmente, `1`. |
| `context` | object | Opções compartilhadas pelos testes da coleção. |
| `tests` | array de objects | Testes de requisições. A aplicação exige ao menos um teste para exportar e importar. |

### Contexto compartilhado: `context`

| Campo | Tipo JSON | Descrição |
| --- | --- | --- |
| `synchronize_start` | boolean | Corresponde a **Sincronizar início dos testes**. Quando `true`, os testes aguardam uma barreira global para começar suas primeiras repetições. |

A sincronização global ocorre no cliente e somente no início do conjunto. Não
garante ordem de chegada, início simultâneo do processamento no servidor ou
sincronização das repetições seguintes.

## 3. Estrutura de cada teste: `tests[]`

Os campos do teste ficam diretamente no objeto da lista `tests`; não existem
objetos intermediários `request` ou `execution` no JSON exportado.

### Identificação e requisição padrão

| Campo | Tipo JSON | Descrição e regras |
| --- | --- | --- |
| `id` | string | Identificador não vazio, único entre os testes do arquivo. A aplicação gera UUIDs, mas o importador aceita outros identificadores textuais não vazios. |
| `name` | string | Nome não vazio do teste. Nomes iguais são permitidos quando os identificadores são diferentes. |
| `method` | string | Um dos valores `GET`, `POST`, `PUT`, `DELETE` ou `PATCH`, em maiúsculas. Compartilhado por todos os casos do teste. |
| `url` | string | URL padrão, iniciada por `http://` ou `https://`. Os parâmetros de consulta fazem parte dessa string. |
| `headers` | object de strings | Headers padrão, no formato nome → valor. Pode ser `{}`. |
| `authorization` | string | Valor padrão do header Authorization, por exemplo `"Bearer TOKEN_DE_EXEMPLO"`. Uma string vazia não acrescenta esse header. |
| `content_type` | string | Valor padrão de Content-Type, por exemplo `"application/json"`. Uma string vazia não acrescenta esse header. |
| `body` | string | Body padrão como texto. Mesmo quando o conteúdo é JSON, este campo continua sendo uma string. `""` representa body vazio. |
| `timeout` | number | Limite individual de execução HTTP e leitura da resposta, em **segundos**, maior que zero. Não inclui a espera anterior por vaga ou barreira. |

O body é codificado em UTF-8 ao enviar a requisição. `content_type` não serializa
nem transforma o texto do body.

Authorization e Content-Type são acrescentados quando não existe um header
explícito correspondente. Nessa verificação, os nomes são comparados sem
distinguir maiúsculas de minúsculas. Isso permite que um header explícito do
teste ou do caso tenha prioridade sobre esses dois campos padrão.

### Parâmetros de execução

| Campo | Tipo JSON | Descrição e regras |
| --- | --- | --- |
| `total_requests` | integer | Quantidade de requisições por repetição. No arquivo exportado, é igual ao tamanho de `cases`. |
| `concurrency` | integer | Concorrência máxima do teste. Deve estar entre `1` e a quantidade de casos. |
| `repetitions` | integer | Quantidade de ciclos no modo finito. Deve ser maior que zero, mesmo quando o modo contínuo estiver habilitado. |
| `interval_ms` | integer | Intervalo em **milissegundos**, maior ou igual a zero. No modo regular, espaça os inícios; no modo em ondas, é a pausa entre o término de uma onda e a próxima. |
| `simultaneous_start` | boolean | Quando `true`, executa os casos em ondas limitadas por `concurrency`, com uma barreira própria por onda. É independente de `context.synchronize_start`. |
| `repeat_until_stopped` | boolean | Quando `true`, repete os ciclos até cancelar e ignora a quantidade finita de `repetitions` durante a execução. |
| `repetition_interval_ms` | integer | Pausa em **milissegundos** após um ciclo terminar e antes do seguinte. Deve ser maior ou igual a zero; no modo contínuo, deve ser maior que zero. |
| `cases` | array de objects | Casos do teste. Deve conter ao menos um caso. Cada caso gera uma requisição por repetição. |

Para um teste finito, o total planejado é `quantidade de casos × repetitions`.
No modo contínuo, não há total planejado finito.

O intervalo entre ciclos também é aplicado às repetições finitas quando maior
que zero. No editor, esse campo aparece em segundos e só fica habilitado no
modo contínuo, mas seu valor é salvo mesmo quando está desabilitado. O JSON
sempre usa milissegundos em `repetition_interval_ms`.

## 4. Estrutura de cada caso: `tests[].cases[]`

Todos os cinco campos abaixo são escritos pelo exportador, inclusive os campos
com valor `null` ou objeto vazio.

| Campo | Tipo JSON | Descrição e regras |
| --- | --- | --- |
| `id` | string | Identificador não vazio, único dentro do teste. Testes diferentes podem conter casos com o mesmo identificador. |
| `name` | string | Nome não vazio usado para identificar o caso nos resultados. |
| `url` | string ou null | `null` usa a URL padrão do teste. Uma string preenchida substitui a URL inteira e deve começar por `http://` ou `https://`. |
| `headers` | object de strings | Headers adicionais ou substitutos. `{}` mantém os headers padrão. |
| `body` | string ou null | `null` usa o body padrão. Uma string substitui o body, inclusive quando está vazia. |

### Diferença entre herdar, substituir e enviar vazio

| Valor de `cases[].body` | Body utilizado |
| --- | --- |
| `null` | O texto de `tests[].body`. |
| `""` | Body vazio, mesmo que o teste tenha um body padrão preenchido. |
| `"texto do caso"` | Exatamente o texto informado no caso. |

Na importação, URL ausente, `null` ou vazia usa a URL padrão. O exportador
preserva os valores armazenados no caso; normalmente, a herança é escrita
como `url: null`.

Os headers são mesclados: primeiro os do teste, depois os do caso. A substituição
nessa etapa compara os nomes **exatamente**, incluindo maiúsculas e minúsculas.
Para substituir `X-Arquivo`, use a mesma grafia no caso. Informar `{}` não remove
headers do teste.

Método HTTP, timeout e os campos padrão de Authorization e Content-Type são
compartilhados pelos casos do teste. Um caso não possui campos próprios de
método, timeout, repetições ou concorrência.

## 5. Exemplo completo exportável

O exemplo contém um teste com três casos e duas repetições, totalizando seis
requisições planejadas. As URLs e o token são ilustrativos.

```json
{
  "format": "http-tester-tests",
  "version": 1,
  "context": {
    "synchronize_start": true
  },
  "tests": [
    {
      "id": "d54f89cf-2e14-4b74-91a9-2ca395b789a1",
      "name": "Gravar arquivos",
      "method": "POST",
      "url": "http://localhost:5978/gravarArquivo",
      "headers": {
        "X-Cenario": "concorrencia",
        "X-Arquivo": "padrao.xml"
      },
      "authorization": "Bearer TOKEN_DE_EXEMPLO",
      "content_type": "application/json",
      "body": "{\"arquivo\":\"padrao.xml\"}",
      "timeout": 10.0,
      "total_requests": 3,
      "concurrency": 2,
      "repetitions": 2,
      "interval_ms": 100,
      "simultaneous_start": true,
      "repeat_until_stopped": false,
      "repetition_interval_ms": 2000,
      "cases": [
        {
          "id": "aa0156b4-0318-4f73-9b51-041e6390ae1f",
          "name": "Usar valores padrão",
          "url": null,
          "headers": {},
          "body": null
        },
        {
          "id": "89926b48-204f-42ba-8ea8-08a78c58ee95",
          "name": "Arquivo B",
          "url": "http://localhost:5978/gravarArquivo?origem=caso-2",
          "headers": {
            "X-Arquivo": "B.xml"
          },
          "body": "{\"arquivo\":\"B.xml\"}"
        },
        {
          "id": "efcc3934-bfd2-4b70-a8d1-c0ad79f01726",
          "name": "Body vazio",
          "url": null,
          "headers": {},
          "body": ""
        }
      ]
    }
  ]
}
```

Nesse exemplo, cada ciclo forma uma onda com dois casos e outra com um. A pausa
entre ondas é de 100 ms, e a pausa entre ciclos é de 2.000 ms. Os parâmetros são
limites e pausas do cliente; não garantem uma taxa exata de requisições.

## 6. Importação, campos opcionais e compatibilidade

O exportador sempre grava os campos documentados nas seções 2 a 4. O importador
aceita algumas omissões para compatibilidade com arquivos anteriores.

### Padrões utilizados quando um campo está ausente

| Local | Campo | Padrão na importação |
| --- | --- | --- |
| Raiz | `version` | `1`. |
| Raiz | `context` | `{}`. |
| Contexto | `synchronize_start` | `false`. |
| Teste | `headers` | `{}`. |
| Teste | `authorization`, `content_type`, `body` | `""`. |
| Teste | `timeout` | `10.0` segundos. |
| Teste | `concurrency` | `1`. |
| Teste | `repetitions` | `1`. |
| Teste | `interval_ms`, `repetition_interval_ms` | `0`. |
| Teste | `simultaneous_start`, `repeat_until_stopped` | `false`. |
| Caso | `url`, `body` | `null`. |
| Caso | `headers` | `{}`. |

Os campos `id`, `name`, `method` e `url` do teste são necessários. Em cada caso
explícito, `id` e `name` são necessários. A lista raiz `tests` é necessária e
não pode ser vazia.

Quando `cases` é uma lista explícita, sua quantidade determina o total de
requisições; um `total_requests` divergente não altera essa quantidade na
importação. Para produzir arquivos consistentes, mantenha os dois valores iguais.

Quando `cases` está ausente ou é `null`, o importador aplica a migração legada:
cria a quantidade indicada em `total_requests`, cujo padrão é `1`. Cada caso
recebe nome `Caso 1`, `Caso 2` etc., body copiado do teste e identificador
determinístico derivado do identificador do teste e da posição.

Arquivos antigos sem `format` são aceitos com `version` igual a `1`, `2` ou `3`.
Se `format` for informado, o valor reconhecido é `"http-tester-tests"`, com
`version` igual a `1`. Versões desconhecidas são rejeitadas.

Use os tipos JSON indicados nas tabelas ao criar arquivos manualmente. O leitor
atual faz conversões de alguns campos para manter compatibilidade, portanto
não é um validador estrito de tipos para todos os campos. Em particular, use
`true` e `false` sem aspas: nos parâmetros booleanos do teste, a string
`"false"` pode ser convertida em verdadeiro. Já `context.synchronize_start`
é validado estritamente como booleano.

### Efeito sobre o cadastro existente

- O arquivo inteiro é lido e validado antes de salvar os testes importados.
- Identificadores de testes repetidos dentro do arquivo são rejeitados.
- Identificadores de casos repetidos dentro do mesmo teste são rejeitados.
- Os testes são acrescentados ao cadastro atual. Se um identificador de teste
  já existir no cadastro, a cópia importada recebe um novo UUID; nome, casos e
  parâmetros são mantidos.
- Após importar, os testes recebidos ficam marcados para execução e a opção
  global de sincronização assume o valor do arquivo. Não há disparo automático.

## 7. Informações que não fazem parte do arquivo

O contexto exportado abrange a definição e a execução dos testes de requisições.
Ele não contém:

- Tema ou outras preferências visuais da aplicação.
- Resultados, estatísticas, histórico, respostas ou exceções de execuções passadas.
- Marcações da coluna **Executar**, linha selecionada ou filtro do resumo.
- Alterações de testes ainda não salvas.
- Definições de ambientes ou mecanismos de substituição de variáveis.

Headers de autenticação e bodies são parte das requisições e ficam em texto no
JSON. Não há criptografia ou referência a um cofre de credenciais nesse formato.

## 8. Evolução futura

O suporte a variáveis de ambiente está previsto para uma etapa posterior. No
formato atual, valores são tratados como literais: não existem campos definidos
para ambientes, seleção de ambiente ou resolução de referências.

O campo `version` identifica o contrato do arquivo e permite diferenciar futuras
estruturas. Novos campos de ambiente e suas regras precisarão ser documentados
quando esse recurso for implementado.

## 9. Referências da implementação

- [Leitura e escrita do arquivo](src/http_tester/repositories/test_repository.py).
- [Serialização e carregamento de testes](src/http_tester/models/test_definition.py).
- [Serialização, herança e substituições dos casos](src/http_tester/models/request_case.py).
- [Requisição padrão e headers efetivos](src/http_tester/models/request_config.py).
- [Validações dos parâmetros de execução](src/http_tester/models/test_config.py).
- [Importação e exportação pelo controlador](src/http_tester/ui/mw_controller.py).
