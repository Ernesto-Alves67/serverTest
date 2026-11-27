# Testador de Concorrência HTTP

Aplicação desktop em Python e PySide6 para salvar testes HTTP independentes e
executá-los simultaneamente, observando concorrência tanto entre rotas quanto
entre as requisições internas de cada teste.

## Requisitos

- Python 3.11 ou superior
- Windows, Linux ou macOS com suporte ao PySide6

## Instalação

No PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

## Execução

```powershell
python -m http_tester
```

Ou, depois da instalação:

```powershell
http-tester
```

## Gerar executáveis

Execute cada script na plataforma de destino, com Python 3.11 ou superior
e suporte a `venv` e `pip`. Os scripts instalam as dependências de build
em ambientes virtuais dentro de `build/`.

| Plataforma | Comando na raiz do projeto | Executável gerado |
| --- | --- | --- |
| Linux | `./build.sh` | `dist/http-tester` |
| Windows | `.\build.bat` | `dist\http-tester.exe` |

## Uso

1. Clique em **Novo** e configure os valores padrão da requisição.
2. Na aba **Casos**, adicione uma entrada para cada arquivo ou variação.
3. Configure a concorrência e salve o teste.
4. Crie quantos testes independentes forem necessários.
5. Marque a coluna **Executar** dos testes desejados.
6. Se necessário, habilite **Sincronizar início dos testes**.
7. Clique em **Executar testes selecionados**.

Os testes são persistidos localmente em `data/tests.json`. Selecionar uma linha
para edição não altera seu checkbox de execução.

## Aparência

Na aba superior **Preferências**, o seletor **Tema da interface** permite
alternar a interface inteira em tempo real entre:

- **Codex escuro:** tons neutros, contraste suave e realces azuis discretos.
- **JetBrains escuro:** fundo preto, painéis `#19191C` e realces em azul, roxo
  e rosa inspirados na identidade visual da JetBrains.

A escolha fica salva nas preferências locais da aplicação e é restaurada na
próxima execução.

## Casos de requisição

Cada caso produz exatamente uma requisição por repetição. O total não é um campo
livre: ele é sempre igual à quantidade de casos. Assim, cinco casos e uma
repetição geram cinco requisições; cinco casos e duas repetições geram dez.

Um caso possui nome e pode definir body, URL e headers próprios. Campos não
sobrescritos usam a configuração padrão do teste. O resultado registra o nome e
o identificador do caso, facilitando descobrir qual arquivo falhou.

Exemplo de persistência:

```json
{
  "name": "Gravar arquivo",
  "method": "POST",
  "url": "http://localhost:5978/gravarArquivo",
  "cases": [
    {
      "id": "uuid-1",
      "name": "arquivo-1",
      "url": null,
      "headers": {},
      "body": "{\"arquivo\":\"arquivo-1.xml\"}"
    }
  ]
}
```

## Os dois níveis de sincronização

- **Sincronizar início dos testes:** todos os testes marcados criam seus
  clientes HTTP, aguardam uma barreira global e começam juntos.
- **Disparar requisições internas simultaneamente:** dentro de cada teste, as
  chamadas são divididas em ondas limitadas pela concorrência daquele teste.

As opções são independentes. Um teste pode começar junto com os demais e ainda
usar execução interna normal, ou pode também liberar cada onda interna por uma
barreira própria.

O cancelamento é cooperativo: tarefas pendentes ou em andamento são canceladas,
resultados concluídos são mantidos e a thread de trabalho termina normalmente.

## Repetição contínua

Na aba **Execução** de um teste, habilite **Repetir continuamente até
interromper** e informe o **Intervalo entre repetições** em segundos. Cada ciclo
executa todos os casos configurados; depois do intervalo, um novo ciclo começa.
A execução continua até o botão **Parar execução** ser acionado.

O intervalo entre repetições é independente do campo **Intervalo entre
disparos/ondas**, que continua controlando o espaçamento das requisições dentro
de cada ciclo.

## Cenário de validação

Cadastre os dois testes abaixo e marque ambos para execução:

```text
Teste 1: Gravar arquivo — 5 casos com bodies distintos
POST http://localhost:5978/gravarArquivo
Total derivado: 5 | Concorrência: 5 | Disparo interno simultâneo: Sim

Teste 2: Recuperar arquivo — 5 casos com URLs ou bodies correspondentes
GET http://localhost:5978/coletarArquivo
Total derivado: 5 | Concorrência: 5 | Disparo interno simultâneo: Sim
```

Habilite **Sincronizar início dos testes**. No log do servidor, as primeiras
chamadas das duas rotas devem aparecer intercaladas no mesmo intervalo de tempo,
e não como dois blocos sequenciais. Na aplicação, filtre o resumo por teste para
comparar média, percentis, falhas e distribuição de status.

## Testes automatizados

```powershell
pytest
```

A suíte inclui um servidor HTTP local e valida que duas rotas recebem chamadas
concorrentes depois da liberação da barreira global.
