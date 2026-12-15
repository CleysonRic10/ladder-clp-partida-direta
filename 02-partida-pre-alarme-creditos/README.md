# 02 – Partida de motor com pré-alarme e créditos

Partida direta de motor trifásico com **pré-alarme de 10 s** (sirene e giroflex) e **limite de 5 acionamentos**, com recarga temporizada. Feito em Ladder (IEC 61131-3) no OpenPLC Editor.

## Funcionamento

1. Ao pressionar **Liga**, a sirene e o giroflex disparam na hora.
2. Após **10 s**, o contator `K1` parte o motor, que se mantém ligado por selo.
3. Cada partida consome **1 crédito**. O programa começa com **5 créditos**.
4. Com **0 créditos**, novas partidas ficam bloqueadas. Após **1 min 30 s**, os 5 créditos são restaurados.
5. **Desliga** ou **atuação do relé térmico** cancelam o pré-alarme e param o motor.

A sirene toca apenas nos 10 s de pré-alarme. O giroflex fica ativo no pré-alarme e enquanto o motor estiver ligado.

## Esquema elétrico

![Esquema elétrico](images/esquema.png)

## Entradas e saídas

| Tipo | Variável | Endereço | Função |
|---|---|---|---|
| Entrada | `BT_LIGA` | %IX0.0 | Botoeira liga, NA, não retentiva |
| Entrada | `BT_DESLIGA` | %IX0.1 | Botoeira desliga, NA (contato negado `]/[` no ladder) |
| Entrada | `TERMICO_OK` | %IX0.2 | Contato NA do relé térmico, lido com `]/[` (TRUE = térmico atuado) |
| Saída | `SIRENE` | %QX0.0 | Sirene (pré-alarme) |
| Saída | `GIROFLEX` | %QX0.1 | Giroflex (pré-alarme e motor ligado) |
| Saída | `K1` | %QX0.2 | Bobina do contator do motor |

Variáveis internas: `LIBERA`, `SEM_CREDITO`, `PRE_ALARME`, `PRE_FIM`, `MOTOR`, `RECARGA`, `CREDITOS` (INT, inicia em 5) e os temporizadores `TON`.

## Lógica (11 rungs)

| Rung | Função |
|---|---|
| 1 | `LIBERA`: Desliga solto e térmico normal |
| 2 | `SEM_CREDITO`: `CREDITOS <= 0` |
| 3 | `PRE_ALARME`: liga com crédito e motor parado, com selo |
| 4 | Temporizador de 10 s (`PRE_FIM`) |
| 5 | `MOTOR`: liga ao fim dos 10 s e se mantém selado |
| 6 | Gasta 1 crédito a cada partida (borda de subida de `MOTOR`) |
| 7 | Temporizador de recarga de 1 min 30 s |
| 8 | Recarrega `CREDITOS` com 5 |
| 9 | `SIRENE` |
| 10 | `GIROFLEX` |
| 11 | `K1` |

![Rungs 1 a 4](images/ladder-1.png)
![Rungs 5 a 8](images/ladder-2.png)
![Rungs 8 a 11](images/ladder-3.png)

## Simulação no OpenPLC Editor

![Simulação](images/simulacao.gif)

| Pré-alarme (sirene + giroflex) | Motor ligado (K1) | Sem créditos |
|---|---|---|
| ![](images/sim-pre-alarme.png) | ![](images/sim-motor-ligado.png) | ![](images/sim-sem-creditos.png) |

## Roteiro de testes (simulador)

No Debugger, force `BT_DESLIGA` e `TERMICO_OK` em False (repouso). Para testes rápidos, reduza os tempos dos temporizadores e depois restaure.

1. **Partida:** pulso em `BT_LIGA`. Sirene e giroflex ligam. Ao fim do pré-alarme, `MOTOR` e `K1` ligam, a sirene apaga e `CREDITOS` cai para 4.
2. **Desligar:** pulso em `BT_DESLIGA`. `MOTOR`, `K1` e giroflex desligam.
3. **Cancelar no pré-alarme:** pulso em `BT_DESLIGA` antes do fim. Tudo apaga e `CREDITOS` não muda.
4. **Térmico:** com o motor ligado, force `TERMICO_OK` em True. O motor desliga.
5. **Créditos:** repita partidas até `CREDITOS = 0`. `BT_LIGA` é ignorado. Ao fim da contagem, `CREDITOS` volta a 5.

## Código equivalente (Texto Estruturado)

[`codigo/partida_motor_creditos.st`](codigo/partida_motor_creditos.st)

## Conceitos aplicados

Contato de borda de subida `]P[`, selo, temporizador TON, aritmética (SUB e MOVE), comparação (LE), intertravamento e bloqueio por contagem.

## Como abrir

Abra esta pasta no OpenPLC Editor (File > Open Project); o `project.json` está na raiz dela.
