# Testador de Concorrência HTTP

Aplicação desktop em Python e PySide6 para cadastrar requisições HTTP,
executar variações em paralelo e inspecionar respostas, falhas e tempos.
O nome do pacote é `http-concurrency-tester` e a versão declarada é `0.1.0`.

## Proposta do projeto

A ferramenta apoia a investigação de comportamentos que aparecem quando várias
requisições disputam um recurso: gravação e leitura do mesmo arquivo, bloqueios,
conflitos, timeouts ou diferenças de tempo entre rotas.

A ideia é permitir que o desenvolvedor monte um cenário pequeno e controlado,
repita os mesmos casos e relacione cada resposta à entrada que a produziu.
Por exemplo, disparar gravações e consultas de arquivos em paralelo e comparar
as respostas HTTP com os logs do servidor.

A aplicação produz as chamadas e apresenta o que o cliente observou. A análise
da causa de um conflito e a confirmação de que o servidor executou a regra de
negócio corretamente dependem das respostas, dos logs e das verificações do
sistema testado. As limitações dessa análise estão descritas abaixo.

## O que está implementado

| Área | Comportamento atual |
| --- | --- |
| Cadastro | Criar, editar, duplicar e excluir testes e seus casos de requisição. |
| Requisição | Métodos GET, POST, PUT, DELETE e PATCH; URL, headers, Authorization, Content-Type, body textual e timeout. |
| Variações | Cada caso tem nome e pode substituir URL e body, além de adicionar ou substituir headers. |
| Execução | Executar os testes marcados em paralelo, cada um com sua própria concorrência e repetições. |
| Sincronização | Barreira opcional entre os testes e disparo opcional em ondas dentro de cada teste. |
| Repetição | Quantidade finita de ciclos ou repetição contínua até interromper. |
| Cancelamento | Botão para interromper o conjunto em execução, mantendo os resultados já recebidos. |
| Inspeção | Tabela por requisição e abas com detalhes, prévia do corpo da resposta e exceção. |
| Resumo | Contagens, requisições por segundo, tempos, percentis e distribuição de status, globalmente ou por teste. |
| Persistência | Definições em JSON local e preferência de tema nas configurações do sistema. |
| Arquivos de teste | Importar e exportar testes de requisições com seus casos e contexto de execução em JSON. |
| Aparência | Temas **Grafite escuro** e **JetBrains escuro**, alteráveis em tempo real. |

## Requisitos e instalação

- Python 3.11 ou superior.
- Ambiente gráfico com suporte ao PySide6.
- Acesso às URLs que serão testadas; o projeto não inicia o servidor da aplicação
  que será alvo das requisições.

Execute os comandos na raiz deste projeto, a pasta que contém `pyproject.toml`.

### Windows — PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m http_tester
```

### Linux e macOS — terminal

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m http_tester
```

O extra `dev` instala o pytest. Para apenas executar a aplicação, é possível
instalar com `-e .`. Depois da instalação, o comando `http-tester` também fica
disponível no ambiente virtual. Os atalhos `run.bat` e `bash run.sh` utilizam o
ambiente `.venv` existente e iniciam a aplicação na pasta do projeto.

Há scripts e workflow de empacotamento para Windows e Linux. O macOS depende da
execução pelo código-fonte com um ambiente compatível; não há empacotamento
específico para ele no repositório.

## Primeiro uso

1. Inicie o servidor que deseja testar.
2. Clique em **Novo** e preencha a aba **Requisição** com os valores padrão.
3. Na aba **Casos**, configure uma entrada para cada variação desejada. O editor
   já cria um caso inicial; ajuste-o ou acrescente outros.
4. Na aba **Execução**, ajuste concorrência, repetições e intervalos.
5. Clique em **Salvar teste**. Repita o cadastro para outras rotas ou cenários.
6. Marque a coluna **Executar** dos testes desejados. A seleção de uma linha para
   consulta ou edição é independente dessa marcação.
7. Se necessário, habilite **Sincronizar início dos testes** e clique em
   **Executar testes selecionados**.
8. Expanda **Resumo**, escolha a visão global ou um teste e selecione linhas da
   tabela para examinar respostas e exceções.

Durante a execução, o cadastro fica desabilitado. **Parar execução** solicita o
cancelamento de todos os testes em andamento. Uma nova execução limpa os
resultados anteriores; **Limpar resultados** também os descarta.

## Importar e exportar arquivos de teste

Consulte a [documentação da estrutura JSON](FORMATO_ARQUIVO_TESTES.md) para a
descrição de cada campo, regras de herança, compatibilidade e um exemplo completo.

Acima dos painéis **Testes configurados** e **Configuração do teste selecionado**
ficam os botões **Importar testes…** e **Exportar testes…**.

- **Exportar testes…** gera um arquivo JSON com **todos os testes salvos** no
  cadastro, independentemente dos checkboxes da coluna **Executar**. Inclui nome,
  identificadores, método, URL, headers, Authorization, Content-Type, body,
  timeout, todos os casos e seus valores específicos, concorrência, repetições,
  intervalos e modo de disparo. Inclui também a opção global de sincronizar o
  início dos testes. Salve a edição de um teste antes de exportar.
- **Importar testes…** valida o arquivo inteiro antes de acrescentar seus testes
  ao cadastro. Os testes atuais são preservados; um identificador em conflito
  recebe um novo identificador, mantendo nome e conteúdo. Os testes importados
  ficam marcados para execução e a sincronização global assume o valor do
  arquivo. Não há execução automática após importar.

Os botões ficam desabilitados durante uma execução ou edição. A exportação só
fica disponível quando há ao menos um teste salvo. Cancelar o diálogo não
altera o cadastro. Um arquivo inválido ou uma falha ao salvar a importação
mantém os testes carregados anteriormente.

O arquivo representa um contexto de testes de requisições. Não contém tema,
preferências da aplicação, resultados anteriores ou alterações ainda não salvas.
Os headers de autenticação e bodies fazem parte desse contexto e são exportados
em texto, assim como no cadastro local.

O formato portátil possui `format: "http-tester-tests"`, `version: 1`,
`context: {"synchronize_start": true ou false}` e uma lista `tests`. Cada teste
usa os mesmos campos do cadastro JSON exemplificado na seção de persistência.
Esse versionamento é próprio do arquivo portátil; o cadastro local continua
usando a versão 3. A importação também aceita os arquivos antigos de cadastro
com versões 1, 2 e 3, incluindo a conversão de testes sem casos explícitos.
Neles, a sincronização global assume `false` quando não informada no contexto.

O suporte a variáveis de ambiente está previsto para uma etapa futura. A versão
atual trabalha com os valores literais das requisições; não define ambientes nem
substitui variáveis ao executar. O formato versionado permite evoluir esse
contrato quando o recurso for implementado.

## Como as requisições são montadas

Um **teste** reúne a configuração padrão de uma requisição, seus **casos** e a
configuração de execução. Cada **repetição** executa todos os casos desse teste.

O total por repetição é derivado da quantidade de casos. Assim, cinco casos
com duas repetições planejam dez requisições. A concorrência deve ser maior que
zero e não pode ultrapassar a quantidade de casos.

| Campo do caso | Regra |
| --- | --- |
| URL em branco | Usa a URL padrão do teste. |
| URL preenchida | Substitui a URL inteira, incluindo eventuais parâmetros de consulta. |
| Headers | São mesclados com os headers padrão; um nome exatamente igual substitui o valor padrão. |
| **Usar body padrão do teste** marcado | Usa o body da aba **Requisição**. Na persistência, corresponde a `body: null`. |
| Opção de body padrão desmarcada | Usa o texto do caso, inclusive quando está vazio (`body: ""`). |

Um caso novo no diálogo começa com body vazio e a opção de herança desmarcada.
Para enviar o body padrão, marque essa opção explicitamente.

Método HTTP e timeout são compartilhados pelos casos do mesmo teste. Os campos
Authorization e Content-Type complementam os headers quando não há um header
explícito correspondente, com comparação sem distinguir maiúsculas e minúsculas.
Já a mesclagem entre os dicionários de headers do teste e do caso usa nomes
exatos; mantenha a mesma grafia ao substituir um header.

O body é enviado como texto codificado em UTF-8. Selecionar Content-Type não
converte nem serializa seu conteúdo. **Formatar JSON** apenas formata um JSON
válido no editor; o body também pode conter outros textos, como XML.

## Concorrência, sincronização e intervalos

Os testes selecionados executam de forma independente no mesmo event loop,
em uma thread de trabalho separada da interface. Cada teste tem seu próprio
cliente HTTP, reutilizado entre seus casos e repetições naquela execução.

### Os dois níveis de sincronização

| Opção | Efeito |
| --- | --- |
| **Sincronizar início dos testes** | Depois de criar seus clientes HTTP, os testes aguardam uma barreira global para iniciar suas primeiras repetições. Sem essa opção, eles continuam concorrentes, mas iniciam conforme ficam prontos. |
| **Disparar requisições internas simultaneamente** | Divide os casos em ondas do tamanho da concorrência. Cada onda libera seus disparos por uma barreira própria e termina antes de a próxima começar. |

As opções são independentes. A sincronização global ocorre uma vez no início
do conjunto; ela não realinha as repetições seguintes. Dentro de cada teste,
as ondas são formadas novamente a cada repetição.

Com cinco casos e concorrência dois, o modo em ondas executa grupos de dois,
dois e um. No modo regular, novas requisições podem ocupar as vagas conforme
as anteriores terminam, sem aguardar o fechamento de uma onda.

As barreiras coordenam a liberação das tarefas no cliente. Não garantem que as
requisições cheguem ao servidor no mesmo instante, em uma ordem específica ou
que o processamento no servidor se sobreponha. Não há preparação prévia das
conexões TCP/TLS antes da liberação global.

### Os dois intervalos

| Configuração | Quando é aplicada |
| --- | --- |
| **Intervalo entre disparos/ondas**, em milissegundos | No modo regular, espaça os inícios das requisições de um teste. No modo em ondas, é uma pausa após uma onda terminar e antes da próxima. |
| **Intervalo entre repetições**, em segundos no editor | É uma pausa após todos os casos do ciclo terminarem e antes do próximo ciclo. Na persistência, fica em `repetition_interval_ms`. |

Esses intervalos não representam uma taxa garantida de requisições por segundo.
O tempo das respostas, a concorrência e o agendamento também afetam o ritmo.

No modo **Repetir continuamente até interromper**, a quantidade finita de
repetições é ignorada, o intervalo entre ciclos precisa ser positivo e o resumo
mostra **Contínuo** em vez de um total planejado. Se houver um teste contínuo
no conjunto, o total planejado global também aparece como **Contínuo**.

**Particularidade atual do editor:** o campo de intervalo entre repetições só
fica habilitado no modo contínuo, mas seu valor é salvo e aplicado também às
repetições finitas quando maior que zero. Seu valor inicial é dois segundos.
Portanto, desmarcar o modo contínuo não elimina necessariamente a pausa entre
ciclos.

### Cancelamento

O cancelamento é cooperativo: interrompe tarefas em andamento ou aguardando
execução e impede novos ciclos. Os resultados concluídos são preservados.
No modo regular, tarefas já criadas podem gerar linhas com estado **Cancelada**;
no modo em ondas, as ondas ainda não criadas não geram resultados.
O total de linhas após cancelar pode, portanto, ser menor que o planejado.

Cancelar ou atingir um timeout no cliente não desfaz operações já recebidas
pelo servidor nem confirma que ele interrompeu seu processamento.

## Como interpretar os resultados

Cada linha identifica teste, caso, sequência e repetição, além de apresentar
horário de início, duração, método, URL, status HTTP, bytes do corpo e estado.
Os resultados aparecem conforme são recebidos, não necessariamente na ordem
dos casos. A sequência ajuda a relacionar as linhas ao planejamento do teste.

- **Sucesso:** resposta com status de 200 a 299 e sem exceção de execução.
- **Falha:** resposta fora dessa faixa ou erro de execução. Uma resposta 409 ou
  500 mantém seu status e seu corpo para inspeção.
- **Timeout:** o limite individual foi excedido; ele cobre a execução HTTP e a
  leitura da resposta, sem incluir a espera anterior por vaga ou barreira.
- **Cancelada:** a tarefa foi interrompida por cancelamento.

O estado **Concluído** de um teste indica que seu runner terminou, mesmo que
algumas requisições tenham falhado. Uma falha de infraestrutura do runner pode
produzir o estado **Erro**; erros HTTP individuais entram nas estatísticas.

### Métricas do resumo

| Métrica | Cálculo e alcance |
| --- | --- |
| Planejadas | Casos × repetições, ou **Contínuo**. |
| Concluídas | Quantidade de resultados recebidos, incluindo falhas e cancelamentos. |
| Sucesso, erros e canceladas | Classificação dos resultados recebidos; cancelamentos ficam separados dos erros. |
| Mínimo, máximo, média e mediana | Durações dos resultados não cancelados, incluindo falhas e timeouts. |
| P90, P95 e P99 | Percentis com interpolação linear sobre as mesmas durações. |
| Req/s | Resultados recebidos divididos pelo tempo transcorrido desde o início do conjunto. Inclui resultados cancelados. |
| Códigos HTTP | Contagem por status recebido; resultados sem status não entram nessa distribuição. |

Os tempos das requisições incluem o trabalho do cliente HTTP e a leitura do
corpo; não isolam o tempo de processamento do servidor. A contagem de bytes se
refere ao corpo lido pelo executor, não ao tráfego total de rede.

O filtro por teste usa o mesmo tempo global do conjunto para calcular Req/s.
Esse tempo não é congelado ao terminar: atualizar o resumo posteriormente,
por exemplo trocando o filtro, pode reduzir a taxa exibida. Não há atualização
periódica por relógio; o resumo é recalculado ao receber resultados e em ações
da interface. Use esses números como observações da execução, considerando
essas regras ao comparar cenários.

## Persistência e dados locais

As definições são carregadas de `data/tests.json`, caminho relativo ao diretório
de trabalho do processo. Os atalhos `run.bat` e `run.sh` fixam esse diretório na
pasta do projeto; ao iniciar por outro meio, o local pode mudar. A pasta precisa
permitir escrita para salvar testes.

O arquivo usa um objeto com `version: 3` e a lista `tests`. Exemplo mínimo com
dois casos; os demais campos opcionais usam os padrões do carregador:

```json
{
  "version": 3,
  "tests": [
    {
      "id": "teste-gravar",
      "name": "Gravar arquivo",
      "method": "POST",
      "url": "http://localhost:5978/gravarArquivo",
      "body": "{\"arquivo\":\"padrao.xml\"}",
      "concurrency": 2,
      "repetitions": 1,
      "cases": [
        {"id": "caso-a", "name": "arquivo-A", "body": "{\"arquivo\":\"A.xml\"}"},
        {"id": "caso-b", "name": "arquivo-padrao", "body": null}
      ]
    }
  ]
}
```

Ao carregar definições antigas sem `cases`, o código gera um caso por requisição
prevista no antigo `total_requests`, com identificadores determinísticos.
O salvamento escreve primeiro um arquivo temporário e depois substitui o JSON.
Não há coordenação de escrita entre várias instâncias nem mesclagem de alterações.

Headers, tokens de Authorization e bodies são gravados em texto no arquivo,
sem criptografia ou cofre de credenciais. A preferência de tema usa `QSettings`,
separadamente das definições. Resultados e estatísticas permanecem em memória;
não são gravados nesse JSON.

## Limitações atuais

| Limitação | Consequência prática |
| --- | --- |
| Sucesso baseado em status HTTP | Não há asserções de conteúdo, schema ou regra de negócio. Uma resposta 2xx pode conter um resultado incorreto para o seu cenário. |
| Cenários independentes e estáticos | Não há encadeamento entre testes, extração de valores de respostas, variáveis dinâmicas ou garantia de que uma gravação termine antes de uma consulta. |
| Body textual | Não há seleção de arquivos para upload, montagem de multipart ou editor para payload binário. |
| Autenticação por headers | Não há fluxo de login, obtenção ou renovação automática de tokens. |
| Redirecionamentos e novas tentativas | Redirecionamentos não são seguidos automaticamente e requisições com falha não recebem novas tentativas automáticas. |
| Configuração de transporte | A interface não oferece configuração própria de proxy, certificados de cliente ou opções de TLS. |
| Concorrência por teste | Não existe limite global configurável; a concorrência potencial do conjunto é a soma dos limites dos testes ativos. |
| Execução local | Não há geração de carga distribuída, rampas de usuários ou modo de execução de cenários sem interface gráfica. |
| Histórico apenas em memória | Não há exportação de resultados, relatórios persistentes ou recuperação de uma execução anterior. |
| Retenção sem limite de resultados | Execuções longas ou contínuas acumulam linhas e prévias; o uso de memória e o custo de atualizar o resumo crescem. Não há capacidade máxima de carga validada documentada. |
| Prévia de resposta limitada | Por padrão, são retidos até 64 KiB do corpo de cada resposta. O executor continua lendo e contando o restante; a prévia não é uma cópia integral da resposta. |
| Detalhes dos headers enviados | A aba de detalhes mostra os headers da configuração padrão do teste. Não reconstrói os headers específicos do caso nem todos os headers efetivamente enviados pelo cliente. |
| Cancelamento global na interface | O serviço admite cancelamento por teste, mas a janela expõe somente o botão para parar o conjunto. |

As particularidades dos intervalos, da sincronização e do cálculo de Req/s
descritas nas seções anteriores também fazem parte dos limites atuais.

## Exemplo: gravação e leitura concorrentes

Com um servidor que implemente as rotas do exemplo, cadastre:

```text
Teste 1: Gravar arquivo
POST http://localhost:5978/gravarArquivo
5 casos com bodies distintos | Concorrência: 5 | Disparo interno simultâneo: Sim

Teste 2: Recuperar arquivo
GET http://localhost:5978/coletarArquivo
5 casos com URLs ou bodies correspondentes | Concorrência: 5
Disparo interno simultâneo: Sim
```

Marque os dois testes e habilite **Sincronizar início dos testes**. Compare os
horários e a sobreposição das chamadas nos logs do servidor, depois examine
status, corpos e tempos por caso na aplicação. Os nomes das rotas são exemplos;
não são endpoints fornecidos por este projeto.

Como os testes são independentes, uma consulta pode chegar antes da gravação
correspondente. Esse cenário serve para observar a disputa entre as operações;
ele não estabelece uma sequência de preparação e verificação. Uma execução sem
falhas também não comprova a ausência de condições de corrida.

## Desenvolvimento e validação

### Organização do código

| Diretório | Responsabilidade |
| --- | --- |
| [models](src/http_tester/models/) | Configurações, casos, resultados e serialização das definições. |
| [repositories](src/http_tester/repositories/) | Leitura e escrita do cadastro em JSON. |
| [services](src/http_tester/services/) | Executor HTTP, concorrência, ondas, sincronização e cancelamento. |
| [statistics](src/http_tester/statistics/) | Contagens, taxas e estatísticas de duração. |
| [ui](src/http_tester/ui/) | Janela, editores, temas e integração da thread de trabalho com os widgets. |
| [tests](tests/) | Testes dos modelos, persistência, execução, estatísticas e interface. |

As setas de seletores e as marcações de check usam SVGs em
[ui/resources](src/http_tester/ui/resources/), embutidos no módulo Python
`icons_rc.py`. Assim, o tema não depende de imagens no diretório de trabalho.
Após alterar os SVGs, regenere o módulo com o ambiente virtual ativado:

```text
pyside6-rcc src/http_tester/ui/resources/icons.qrc -o src/http_tester/ui/icons_rc.py
```

### Testes automatizados

Depois da instalação com `.[dev]`, execute na raiz do projeto:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Em Linux ou macOS, use `.venv/bin/python -m pytest`. Para um checkout com
instalação editável desatualizada e erro `ModuleNotFoundError: http_tester`,
refaça a instalação editável ou, no PowerShell, indique o código-fonte:

```powershell
$env:PYTHONPATH = "$PWD/src"
.\.venv\Scripts\python.exe -m pytest
```

A suíte usa executores simulados, transporte HTTP simulado, servidor HTTP local
e criação de widgets em modo offscreen. Ela cobre, entre outros pontos,
concorrência, ondas, identificação dos casos, cancelamento, isolamento de erros,
persistência, timeouts e resumos. Não valida a capacidade de carga em produção,
o comportamento de um servidor externo nem todos os caminhos de uso manual.

Na validação de 15/12/2026, a suíte apresentou **67 testes aprovados**. O teste de
fallback do tema foi atualizado para o nome atual `GRAFITE_DARK`. A cobertura
inclui importação/exportação do contexto completo, conflitos de identificadores,
rejeição de arquivos inválidos, preservação do cadastro em falhas e disponibilidade
dos ícones embutidos nos dois temas.

## Gerar executáveis

Execute o script na plataforma de destino, com Python 3.11 ou superior,
`venv`, `pip` e acesso às dependências. Os scripts criam ambientes de build em
`build/`, instalam o projeto e o PyInstaller e geram um executável de arquivo
único:

| Plataforma | Comando na raiz do projeto | Executável gerado |
| --- | --- | --- |
| Linux | `./build.sh` | `dist/http-tester` |
| Windows | `.\build.bat` | `dist\http-tester.exe` |

O [workflow de release](.github/workflows/release.yml) empacota Linux x64 e
Windows x64 ao receber uma tag `v*` ou uma execução manual.

### Ícone do aplicativo

O ícone representa um servidor com duas setas paralelas, em azul e grafite.
O SVG original e os formatos de distribuição ficam em [assets](assets/):

- `http-tester.ico`: múltiplas resoluções de 16 a 256 pixels, embutidas no `.exe`
  pelo build Windows.
- `http-tester.png`: imagem de 512 pixels para a integração com o Linux.
- `http-tester.icns`: recurso disponível para um futuro empacotamento macOS;
  o workflow atual continua gerando somente Windows e Linux.
- `http-tester.desktop`: entrada do menu de aplicativos Linux.

A janela usa o SVG embutido nos recursos Qt. Para regenerar os arquivos após
alterar o desenho, execute `python scripts/generate_icons.py` com o ambiente
virtual ativado e depois regenere `icons_rc.py` conforme descrito anteriormente.

O arquivo Linux `.tar.gz` inclui o executável, o PNG e a entrada `.desktop`.
Após extrair o pacote, a instalação por usuário pode ser feita assim:

```bash
install -Dm755 http-tester "$HOME/.local/bin/http-tester"
install -Dm644 http-tester.png "$HOME/.local/share/icons/hicolor/512x512/apps/http-tester.png"
install -Dm644 http-tester.desktop "$HOME/.local/share/applications/http-tester.desktop"
```

A entrada de menu usa `Exec=http-tester`, portanto `~/.local/bin` precisa estar
no `PATH` da sessão gráfica. O PNG e o arquivo `.desktop` fornecem o ícone para
o menu do sistema; o executável ELF isolado não possui um ícone de arquivo
padronizado equivalente ao recurso de um `.exe` Windows.

### Criação automática da próxima tag

Em **Actions → Build and publish release → Run workflow**:

1. Selecione a branch com o código que deseja publicar.
2. Deixe o campo **tag** vazio para gerar automaticamente a próxima versão patch.
3. Execute o workflow. Os builds Windows e Linux usam o mesmo commit selecionado.
4. Após ambos os builds concluírem, o workflow cria a tag e publica os artefatos
   na release.

A seleção considera a maior versão numérica entre as tags estáveis `vX.Y.Z`,
ignorando pré-releases e outros nomes. Por exemplo, `v1.1.1` gera `v1.1.2`, e
`v1.1.9` gera `v1.1.10`. Sem tags estáveis, a primeira tag usa a versão declarada
em `pyproject.toml`. O incremento não cria commits de alteração desse arquivo.

Para republicar uma versão existente, informe sua tag no campo **tag**. O
workflow usa o commit dessa tag e não a incrementa. Um push de tag continua
publicando a versão informada. Tags existentes nunca são forçadas para outro
commit; execuções de release são serializadas para evitar que dois builds
automáticos selecionem a mesma próxima versão.

A criação usa o `GITHUB_TOKEN` com permissão `contents: write` somente no job de
publicação. A tag criada por esse token não dispara outro workflow por push;
o próprio job publica a release após criar a tag.
Esse comportamento do token é descrito na
[documentação de disparo de workflows do GitHub](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow).

## Licença

Consulte [LICENSE](LICENSE).
