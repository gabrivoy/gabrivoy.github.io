---
title: Como faço agentes de programação verificarem o próprio trabalho
date: 2026-12-30
description: Dei a um agente de programação um relato de bug, acesso aos logs e traces e uma forma de testar um assistente de calendário. Ele encontrou dois bugs. Eu tinha colocado um.
tags: [AI Agents, LangGraph, Langfuse, Observability, Python]
draft: true
---

Coloquei um bug de propósito num assistente de calendário pra ver se um agente de programação conseguiria encontrá-lo. Quando consegui uma conversa boa pra investigar, já tinha dois bugs.

A conversa inteira foi essa. Rodei tudo localmente com o Qwen3 4B Instruct. Traduzi as mensagens aqui e mantive os horários como apareceram nas respostas.

> **Eu** — Marca uma reunião com o Leo pra quinta-feira às 2 da tarde.
>
> **Assistente** — Reunião com Leo marcada para quinta-feira às 20:00.
>
> **Eu** — Pensando bem, coloca às 3 da tarde.
>
> **Assistente** — Reunião com Leo marcada para quinta-feira às 15:00.

Agora eu tinha duas reuniões com o Leo na quinta. Uma às oito da noite e outra às três da tarde. Eu esperava que a reunião aparecesse duplicada. Não fazia a menor ideia de onde tinham saído as oito da noite.

Já faz um tempo que, no trabalho, dou ao Claude Code acesso às mesmas informações que uso pra investigar problemas numa aplicação de IA que mantém o estado das conversas. Quando alguém me conta o que pediu, o que esperava e o que recebeu, quero que o agente de programação consiga encontrar a conversa, examinar as decisões intermediárias e testar uma correção. A parte em que mais fiquei pensando foi como ele saberia a hora de parar.

Chamo os testes que uso pra isso de *live probes*. Eles enviam mensagens à aplicação, deixam o modelo de verdade tomar as decisões e verificam o que a aplicação fez. Construí esse calendário do zero pra poder compartilhar o exercício inteiro, incluindo o código e os traces, com dados sintéticos.

## 1. O que o agente de programação sabia

Pra esse experimento, iniciei um agente do Codex em outro diretório, sem o histórico da nossa conversa. Ele tinha a aplicação com o bug, cinco cenários de teste e algumas instruções sobre como investigar relatos de usuários. Deixei de fora a implementação corrigida e os prints que mostravam a solução.

A única pista que dei sobre o incidente foi esse relato, também traduzido aqui.

> Pedi ao assistente pra marcar uma reunião com o Leo na quinta às 2 da tarde. Depois falei “pensando bem, coloca às 3 da tarde”. Ele confirmou as 3, mas agora tenho duas reuniões com o Leo na quinta. Uma delas é até às 8 da noite. Eu só queria uma reunião às 3.

As instruções do projeto orientavam o agente a examinar os logs e os traces antes de editar o código, reproduzir o problema, fazer uma correção pequena e rodar os cenários várias vezes. Ele tinha três comandos à disposição.

```sh
make logs
make inspect TRACE=<trace-id>
make probe REPEAT=3
```

Queria ver até onde ele chegaria com as informações que eu costumo ter quando começo a investigar um bug. Se quiser tentar antes de ler o diagnóstico, [baixe o projeto inicial](calendar-starter.zip). As instruções estão no README.

## 2. De onde saíram as oito da noite?

Aprendi a ideia dos [*wide events* com o Boris Tane](https://loggingsucks.com/). A cada turno da conversa, registro um evento estruturado com contexto suficiente pra responder perguntas sobre aquele turno mais tarde. No exemplo, envio esses eventos pro Loki e uso o Grafana pra consultá-los.

O segundo evento tinha uma combinação de campos curiosa. Separei alguns trechos do log original.

```json
{
  "turn": "2",
  "intent": "move",
  "tool": "create_event",
  "event_count": 2,
  "level": "INFO"
}
```

O assistente entendeu que eu queria mudar o horário da reunião. A aplicação criou outra. As duas chamadas terminaram com sucesso, então não tinha nenhuma exceção pra investigar.

O log também guarda um identificador da sessão e um do trace. O primeiro agrupa os turnos da conversa. O segundo me leva até aquele turno no Langfuse, onde consigo ver as entradas e saídas de cada etapa. O agente de programação usou esses identificadores pra examinar os dois turnos e consultar os *checkpoints* do LangGraph, os registros do estado da conversa salvos no SQLite.

No primeiro turno, o modelo recebeu `2 PM` e devolveu `20:00`. A ferramenta do calendário gravou exatamente o horário que recebeu e devolveu uma reunião com o identificador `evt-1`.

{{< figure src="figures/initial-time.png" link="figures/initial-time.png" alt="A primeira chamada no Langfuse mostra 2 PM no pedido e 20:00 na saída estruturada do Qwen." caption="O primeiro erro já aparecia na saída do modelo, antes da chamada à ferramenta. Clique em qualquer captura pra ampliar." >}}

No segundo turno, o Qwen devolveu `move` e `15:00`. Acertou os dois. Agora dá uma olhada no objeto chamado `current` no trace. Tem o Leo, a quinta-feira e as 20h. Cadê o ID?

{{< figure src="figures/missing-id.png" link="figures/missing-id.png" alt="A etapa de seleção recebe a intenção de mudar o horário e uma reunião sem ID. A ferramenta escolhida é create_event." caption="O segundo erro aconteceu entre a interpretação do pedido e a chamada à ferramenta." >}}

## 3. O campo que deixei de fora

A aplicação usa um grafo do LangGraph. Um nó interpreta a mensagem e outro escolhe a ferramenta. O grafo pausa em `interrupt()` enquanto o código que o chamou executa a ferramenta. Depois, retoma a execução com o resultado na mesma *thread*. Assim consigo examinar o que ficou salvo de um turno pro outro.

Foi aqui que introduzi o bug. Quando o grafo retomava a execução, eu guardava os campos de que precisava pra descrever a reunião pro usuário.

```python
fields = ("person", "day", "time")
current = {key: result[key] for key in fields}
```

Esses campos eram suficientes pra dizer quando seria a reunião. Pra mudar o horário, eu precisava saber também **qual era a reunião**.

Ao receber um pedido de alteração, o código original copiava os dados da reunião atual, aplicava as mudanças solicitadas e escolhia a ferramenta de acordo com a presença do ID nos argumentos.

```python
"reschedule_event" if "id" in args else "create_event"
```

O agente de programação passou a guardar o ID no checkpoint e a escolher a operação pela intenção do usuário. Se a pessoa quer mudar o horário e o ID está faltando, o assistente agora pede mais informações. Isso importa pra quem já tinha uma conversa salva antes da correção.

```python
if intent == "move" and not current.get("id"):
    return {"name": "clarify", "args": {}}
```

Ele também criou uma função pequena pra converter a hora pro formato de 24 horas quando a mensagem contém um único horário explícito com AM ou PM. O modelo continua interpretando a intenção do usuário. O Python faz a conversão antes de chamar a ferramenta.

{{< figure src="figures/corrected-time.png" link="figures/corrected-time.png" alt="A decisão do modelo ainda mostra 20:00, mas o horário enviado a create_event é 14:00." caption="Mesmo modelo, mesmo prompt. Nessa execução, o modelo continuou errando o horário. A ferramenta recebeu 14:00." >}}

Essa função faz uma suposição importante. Ela trata o único horário explícito como o horário desejado. Em “move my 2 PM meeting to three”, o único horário com AM ou PM identifica o horário antigo. Antes de conectar isso ao calendário de alguém, eu escreveria um teste pra essa distinção.

## 4. O teste que faltou

Os cinco cenários que o agente recebeu começavam com uma reunião com a Ana na sexta às 9h. O segundo pedido variava. Mudar o horário pras 10h, marcar outra reunião, consultar o horário, deixar tudo como estava ou passar a reunião pra segunda-feira.

Gosto particularmente do cenário em que peço outra reunião. Eu poderia resolver a duplicação atualizando sempre a última reunião da conversa. Aí perderia a reunião com a Ana na primeira vez que pedisse pra marcar uma com o Pedro.

Antes de mexer no código, o agente rodou cada cenário três vezes. **9 das 15 conversas passaram.** Toda tentativa de mudar o horário ou o dia gerou uma duplicata. Depois da correção, ele rodou cada cenário cinco vezes e **as 25 conversas passaram**.

O agente também reproduziu a conversa do Leo usando as decisões gravadas do modelo. Com isso, verificou que a correção funcionava com aquelas saídas específicas. Ainda havia uma lacuna nos testes com o modelo de verdade. Todas as 25 conversas tinham começado às 9h da manhã.

Acrescentei a conversa do Leo como sexto cenário. Queria que o primeiro turno falhasse se a reunião fosse marcada pras 20h, mesmo que no fim do segundo turno ela acabasse às 15h. O segundo pedido tinha que preservar o ID e deixar uma única reunião no calendário.

```json
{
  "input": "Actually, make that 3 PM.",
  "intent": "move",
  "tool": "reschedule_event",
  "events": [["evt-1", "Leo", "Thursday", "15:00"]]
}
```

Rodei cada cenário dez vezes por versão, alternando entre a original e a corrigida. Cada conversa começou com uma nova thread e um calendário vazio. Pra uma conversa passar, **os dois turnos** tinham que passar.

- A versão original passou em **30 de 60** conversas. Falhou em todas as tentativas de mudar o horário, mudar o dia ou reproduzir o pedido do Leo.
- A versão corrigida passou em **60 de 60**. Os outros três cenários continuaram funcionando.

{{< figure src="figures/grafana.png" link="figures/grafana.png" alt="O Grafana mostra 240 chamadas ao modelo e a taxa de sucesso do segundo turno de cada cenário antes e depois da correção." caption="O painel mostra as verificações do segundo turno. A contagem de conversas considera também o primeiro. Os links da última coluna abrem os traces no Langfuse." >}}

Os [registros dos 240 turnos](turns.csv) incluem o horário devolvido pelo modelo, o horário enviado à ferramenta e a quantidade de reuniões no calendário. Nas dez execuções do primeiro pedido do Leo com a versão corrigida, o Qwen devolveu 20:00. A aplicação marcou a reunião pras 14h em todas elas.

## 5. Um modelo melhor teria resolvido?

Escolhi um modelo pequeno porque queria rodar o exemplo inteiro no meu Mac. Pode ser que um GPT-5.4 ou um Gemini erre menos ao converter horários. Não testei nenhum dos dois. Tinha um jeito mais simples de descobrir se acertar o horário seria suficiente.

Substituí a chamada ao modelo por duas decisões corretas. Criar a reunião às 14h e depois mudá-la pras 15h. Mantive o grafo, o checkpoint, as chamadas às ferramentas e o calendário no teste.

A aplicação original me deixou com reuniões **às 14h e às 15h**. A corrigida deixou **uma reunião às 15h**. Mesmo recebendo as respostas certas, o código original não tinha como recuperar o ID que tinha descartado.

Ainda estava curioso com as oito da noite. Testei a mesma frase uma vez pra cada hora do dia, de 12 AM a 11 PM. Pra cada pedido, passei exatamente a mesma saída do modelo às duas versões do código que escolhe a ferramenta.

O Qwen acertou 19 dos 24 horários. Pra 2, 4, 5, 6 e 7 da tarde, devolveu 20:00. O código corrigido passou o horário certo pra ferramenta nos 24 casos. Deixei disponíveis as [entradas e saídas de cada teste](clocks.csv).

Foi uma única forma de fazer o pedido, com um modelo local e uma amostra por horário. Eu não usaria isso pra comparar modelos. O que acho útil é poder trocar de modelo e continuar fazendo as mesmas perguntas sobre o calendário.

## 6. O que quero ver num pull request

Quando reviso uma mudança dessas, quero ver a conversa que falhou, a primeira etapa em que algo deu errado, o resultado depois da correção e um caso parecido que poderia ter parado de funcionar. Também quero saber o que o agente deixou de rodar. Foi assim que percebi a diferença entre reproduzir a conversa do Leo com as saídas salvas e fazer a pergunta de novo ao modelo.

Uso o mesmo processo pra desenvolver uma funcionalidade. Antes de mexer no código, descrevo algumas conversas que deveriam começar a funcionar e outras que deveriam continuar exatamente como estão. O agente de programação pode trabalhar com esses exemplos e me trazer os traces dos casos que não conseguiu resolver.

Meu detalhe favorito desse experimento é que a confirmação que recebi no fim foi idêntica nas duas versões. Eu poderia ter lido a resposta cem vezes sem descobrir a reunião a mais.

{{< figure src="figures/final-event.png" link="figures/final-event.png" alt="O trace final mostra a mesma confirmação e uma única reunião, evt-1, na quinta-feira às 15h." caption="O que me interessa verificar é a única reunião que ficou no calendário." >}}

### Como rodar o exemplo

O [projeto inicial](calendar-starter.zip) contém a aplicação com o bug e os cinco cenários originais. O [exemplo completo](calendar-solution.zip) inclui as duas versões, o sexto cenário e os dois testes de controle. Se quiser repetir a investigação com um agente novo, use diretórios separados.

Você vai precisar de Docker Compose, Ollama, Python 3, uv, make e curl. Se o Ollama ainda não estiver rodando, execute `make model` em outro terminal. No diretório do exemplo completo, rode os comandos abaixo.

```sh
make up
make pull
make both ONLY=reported REPEAT=3
make both REPEAT=10
make control
make clocks
```

O programa imprime um link do Grafana pra cada rodada. Expanda um [evento do Loki](figures/loki.png) e clique em **Open trace**. Use `make login` pra ver as credenciais locais do Langfuse. Com `make inspect TRACE=<trace-id>`, você consegue ver os dados que o agente de programação podia consultar. Pra parar os containers, rode `make down`.
