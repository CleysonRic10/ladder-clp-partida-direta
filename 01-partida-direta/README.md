# Projeto 01 – Partida de motor elétrico

Partida direta de um motor trifásico com botoeira liga/desliga, selo de acionamento, parada de emergência e sinalização, programada em **Ladder (IEC 61131-3)** no **OpenPLC Editor**.

![Ladder do Projeto 01](images/ladder.png)

### Simulação no OpenPLC Editor

![Simulação no OpenPLC Editor](images/simulacao.gif)

## O que o programa faz

- **LIGA** (pulso) energiza o contator do motor, e o **selo** mantém o motor ligado depois que o botão é solto.
- **DESLIGA** desenergiza o motor e tem prioridade sobre o LIGA.
- **EMERGÊNCIA** desliga o motor a qualquer momento e impede a partida enquanto estiver acionada.
- Ao liberar a emergência, o motor **não religa sozinho**: é preciso apertar LIGA de novo (proteção contra partida inesperada).
- **Sinalização:** lâmpada verde "motor funcionando" e lâmpada vermelha "emergência acionada".

## Entradas e saídas

| Endereço | Tag | Tipo | Descrição |
|---|---|---|---|
| %IX0.0 | BT_LIGA | entrada NA | Botão liga (1 quando apertado) |
| %IX0.1 | BT_DESLIGA | entrada NA | Botão desliga (1 quando apertado) |
| %IX0.2 | EMERG | entrada NA | Botão de emergência (1 quando acionado) |
| %QX0.0 | M1 | saída | Contator do motor |
| %QX0.1 | LAMP_RODANDO | saída | Lâmpada verde: motor funcionando |
| %QX0.2 | LAMP_EMERG | saída | Lâmpada vermelha: emergência acionada |

Todas as variáveis são do tipo `BOOL`.

## Lógica

Os três botões são **NA**: em repouso a entrada vale 0 e, apertado, vale 1. Por isso, no ladder, BT_DESLIGA e EMERG entram como **contatos negados** (`]/[`), que só conduzem com o botão solto.

| Rung | Lógica |
|---|---|
| 1 | `EMERG` negado → `BT_DESLIGA` negado → (`BT_LIGA` em paralelo com `M1`, o selo) → bobina `M1` |
| 2 | `M1` → bobina `LAMP_RODANDO` |
| 3 | `EMERG` → bobina `LAMP_EMERG` |

Em Texto Estruturado (arquivo [`codigo/partida_motor.st`](codigo/partida_motor.st)):

```
M1 := (BT_LIGA OR M1) AND NOT BT_DESLIGA AND NOT EMERG;
LAMP_RODANDO := M1;
LAMP_EMERG := EMERG;
```

**BT_LIGA e BT_DESLIGA:** nenhum dos dois é retentivo, pois os botões só emitem pulso. Quem "lembra" que o motor está ligado é o contato `M1` do selo. O LIGA fica em paralelo com o selo (fecha o caminho) e o DESLIGA fica em série com tudo (abre o caminho), por isso o DESLIGA vence o LIGA.

## Roteiro de testes

| # | Ação | Resultado esperado |
|---|---|---|
| 1 | Nada acionado | Tudo desligado |
| 2 | Pulso em LIGA | M1 e lâmpada verde ligam e permanecem (selo) |
| 3 | Acionar DESLIGA | M1 e lâmpada verde desligam; não religam sozinhos |
| 4 | Ligar e acionar EMERGÊNCIA | Motor desliga e a lâmpada vermelha acende |
| 5 | Liberar EMERGÊNCIA | Lâmpada vermelha apaga; motor continua desligado |
| 6 | Apertar LIGA com EMERGÊNCIA acionada | Nada acontece |
| 7 | LIGA e DESLIGA juntos | Motor desligado (DESLIGA tem prioridade) |

O script [`testes/sim_test.py`](testes/sim_test.py) simula a lógica ciclo a ciclo e verifica os 7 casos:

```
python3 testes/sim_test.py
```

### Como testar no simulador do OpenPLC Editor

No simulador as entradas começam em 0, que já é o repouso dos três botões NA. Para "apertar" um botão, clique no valor da variável no painel Debugger e escolha **Force True**; para soltar, **Force False**.

## Como abrir o projeto

1. Instalar o [OpenPLC Editor](https://github.com/Autonomy-Logic/openplc-editor) (no macOS: `brew install --cask openplc-editor`).
2. Abrir esta pasta pelo editor (File > Open Project); o `project.json` está na raiz dela.

## Observação sobre segurança

Neste projeto simulado, DESLIGA e EMERGÊNCIA são botões NA com contato negado. Numa instalação real, parada e emergência usam contato **NF**, de modo que um fio rompido seja interpretado como acionamento e o motor pare (segurança positiva), e a emergência também corta a alimentação da bobina por fiação, sem depender só do CLP. Além disso, a lâmpada verde acompanha o **comando** (bobina M1), não o estado real do contator, que seria confirmado por um contato auxiliar.

## Próximas melhorias

- Relé térmico (falha por sobrecarga) com lâmpada de falha e reset.
- Partida estrela-triângulo com temporizador.
- Contador de horas de funcionamento.
