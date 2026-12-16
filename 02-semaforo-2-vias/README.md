# Semáforo de Cruzamento — CLP em Ladder + IHM

Projeto de automação de um cruzamento de duas vias, com a lógica escrita em
Ladder (IEC 61131-3) no OpenPLC Editor e uma IHM web que lê as saídas do CLP
por Modbus TCP.

![Ciclo no debugger](docs/debugger-ciclo.png)

---

## O que o sistema faz

Duas vias se cruzam. O programa percorre quatro etapas em malha fechada,
garantindo que **as duas vias nunca ficam verdes ao mesmo tempo**
(intertravamento).

| Etapa | Via A | Via B | Duração |
|-------|-------|-------|---------|
| E1 | verde | vermelho | 5 s |
| E2 | amarelo | vermelho | 2 s |
| E3 | vermelho | verde | 5 s |
| E4 | vermelho | amarelo | 2 s |

Ciclo completo: **14 segundos**.

O botão `LIGA` inicia o ciclo em E1. O botão `DESLIGA` zera as quatro etapas
e apaga todas as lâmpadas.

---

## Lógica Ladder

### Variáveis

| Nome | Tipo | Endereço | Função |
|------|------|----------|--------|
| `LIGA` | BOOL | `%MX0.0` | Botão de partida |
| `DESLIGA` | BOOL | `%MX0.1` | Botão de parada |
| `VERM_A` | BOOL | `%QX0.0` | Lâmpada vermelha da via A |
| `AMAR_A` | BOOL | `%QX0.1` | Lâmpada amarela da via A |
| `VERDE_A` | BOOL | `%QX0.2` | Lâmpada verde da via A |
| `VERM_B` | BOOL | `%QX0.3` | Lâmpada vermelha da via B |
| `AMAR_B` | BOOL | `%QX0.4` | Lâmpada amarela da via B |
| `VERDE_B` | BOOL | `%QX0.5` | Lâmpada verde da via B |
| `E1` … `E4` | BOOL | — | Flags de etapa (memória interna) |
| `T_AV` | TON | — | Temporizador da via A verde (5 s) |
| `T_AA` | TON | — | Temporizador da via A amarela (2 s) |
| `T_BV` | TON | — | Temporizador da via B verde (5 s) |
| `T_BA` | TON | — | Temporizador da via B amarela (2 s) |

### Estrutura das 23 rungs

O programa usa o padrão **SET/RESET de etapas**: cada etapa é uma flag
retentiva, um temporizador conta o tempo dela, e o fim do temporizador
seta a próxima etapa e reseta a atual. As lâmpadas são apenas o reflexo
das flags.

**Partida (rung 1)** — só parte se nenhuma etapa estiver ativa:

```
|--] [ LIGA --]/[ E1 --]/[ E2 --]/[ E3 --]/[ E4 ----(S) E1 --|
```

**Temporizadores (rungs 2 a 5)** — um por etapa:

```
rung 2  |--] [ E1 --[ TON T_AV  PT=T#5s ]--|
rung 3  |--] [ E2 --[ TON T_AA  PT=T#2s ]--|
rung 4  |--] [ E3 --[ TON T_BV  PT=T#5s ]--|
rung 5  |--] [ E4 --[ TON T_BA  PT=T#2s ]--|
```

**Transições (rungs 6 a 13)** — cada temporizador avança a etapa:

```
rung  6  |--] [ T_AV.Q ----(S) E2 --|      rung  7  |--] [ T_AV.Q ----(R) E1 --|
rung  8  |--] [ T_AA.Q ----(S) E3 --|      rung  9  |--] [ T_AA.Q ----(R) E2 --|
rung 10  |--] [ T_BV.Q ----(S) E4 --|      rung 11  |--] [ T_BV.Q ----(R) E3 --|
rung 12  |--] [ T_BA.Q ----(S) E1 --|      rung 13  |--] [ T_BA.Q ----(R) E4 --|
```

A rung 12 fecha a malha: ao terminar E4, volta para E1.

**Parada (rungs 14 a 17)** — reseta as quatro etapas:

```
|--] [ DESLIGA ----(R) E1 --|     (idem para E2, E3 e E4)
```

**Saídas (rungs 18 a 23)** — as lâmpadas seguem as etapas:

```
rung 18  |--] [ E1 ----( ) VERDE_A --|
rung 19  |--] [ E2 ----( ) AMAR_A  --|
rung 20  +--] [ E3 --+--( ) VERM_A  --|      (E3 OU E4)
         +--] [ E4 --+
rung 21  |--] [ E3 ----( ) VERDE_B --|
rung 22  |--] [ E4 ----( ) AMAR_B  --|
rung 23  +--] [ E1 --+--( ) VERM_B  --|      (E1 OU E2)
         +--] [ E2 --+
```

O intertravamento é estrutural: `VERDE_A` depende de `E1` e `VERDE_B` depende
de `E3`, e as etapas são mutuamente exclusivas por construção.

![Rungs das lâmpadas](docs/rungs-lampadas.png)

---

## Endereçamento Modbus

Tudo que a IHM acessa está na tabela de **coils**, que é leitura e escrita
para o mestre. O Buffer Mapping do servidor Modbus expõe dois segmentos em
sequência: primeiro os 8 bits de `%QX`, depois os 2 bits de `%MX`.

| Coil | Endereço IEC | Variável | Acesso | Função |
|------|--------------|----------|--------|--------|
| 0 | `%QX0.0` | `VERM_A` | leitura | 01 |
| 1 | `%QX0.1` | `AMAR_A` | leitura | 01 |
| 2 | `%QX0.2` | `VERDE_A` | leitura | 01 |
| 3 | `%QX0.3` | `VERM_B` | leitura | 01 |
| 4 | `%QX0.4` | `AMAR_B` | leitura | 01 |
| 5 | `%QX0.5` | `VERDE_B` | leitura | 01 |
| 8 | `%MX0.0` | `LIGA` | leitura e escrita | 01 / 05 |
| 9 | `%MX0.1` | `DESLIGA` | leitura e escrita | 01 / 05 |

As coils 6 e 7 existem no buffer (`%QX0.6` e `%QX0.7`) mas não são usadas.

A configuração correspondente fica em **Servers → Modbus → Buffer Mapping**:
`%QX` = 8, `%MX` = 2, `%IX` = 0. O acordeão **Address Mapping Reference**,
logo abaixo, confirma os números calculados pelo próprio Editor.

### Por que os botões usam `%MX` e não `%IX`

A escolha natural para um botão seria `%IX` (entrada digital). Mas o
Runtime v4 roda em container, sem pinos físicos, e o compilador rejeita o
projeto com `Nothing produces %IX on this target`. Entradas precisam de um
**produtor**: um mapa de pinos de placa, um dispositivo remoto Modbus mestre
ou um canal EtherCAT. O servidor Modbus não serve como produtor de `%IX`.

A memória (`%MX`) é diferente: ela é dimensionada justamente pelo Buffer
Mapping do servidor. E como `%MX` cai na tabela de coils, que aceita escrita,
os botões ficam acessíveis à IHM. O resultado é melhor que o plano original:
em vez de entradas simuladas, LIGA e DESLIGA são comandos reais enviados ao
CLP.

### Divisão de responsabilidade

A IHM lê as lâmpadas e envia dois pulsos de comando. **Nenhuma lógica do
semáforo vive fora do CLP**: sequência, temporização e intertravamento estão
todos nas 23 rungs. Desligar a IHM não afeta o funcionamento do cruzamento.

---

## Como rodar

### 1. Suba o runtime

```bash
docker compose up -d
docker ps          # openplc-runtime deve aparecer como Up (healthy)
```

> O **OpenPLC Simulator não serve**: ele ignora a configuração do servidor
> Modbus na compilação. É preciso o Runtime v4.

### 2. Envie o programa

No OpenPLC Editor:

1. **Device → Configuration**: escolha `OpenPLC Runtime v4`, digite
   `127.0.0.1` em IP Address e clique em **Connect**.
2. Na primeira conexão o runtime pede a criação do usuário inicial, já que
   não existe login padrão.
3. **Build options → Build and upload**.
4. Dê **Start** no PLC.

O aviso sobre licença GPLv3 no console é informativo e não impede a execução.

### 3. Rode a IHM

Com o PLC em RUNNING:

```bash
pip install -r requirements.txt
python3 ihm/servidor.py
```

Abra `http://localhost:8000`. As lâmpadas acompanham o ciclo e os botões
LIGA e DESLIGA comandam o CLP.

Para mudar host, porta ou unit id:

| Variável | Padrão | Função |
|----------|--------|--------|
| `PLC_HOST` | `127.0.0.1` | Endereço do CLP |
| `PLC_PORT` | `1503` | Porta Modbus TCP (a da ponte, veja abaixo) |
| `PLC_UNIT` | `1` | Unit ID do escravo |
| `IHM_PORT` | `8000` | Porta da página da IHM |

### A ponte Modbus

O `docker-compose.yml` sobe dois containers: o runtime e um `socat` que
compartilha a rede dele.

O motivo é que o runtime v4 liga o servidor Modbus ao **loopback do
container** (`127.0.0.1:1502`), mesmo com Network Interface em `0.0.0.0`
no Editor. O Docker encaminha para o IP do container, não para o loopback
dele, então publicar `1502:1502` leva a uma porta onde ninguém atende — a
IHM recebe conexão recusada.

O `socat` escuta em `1503` dentro da mesma pilha de rede e repassa para
`127.0.0.1:1502`, que ele alcança. Como os dois compartilham a rede, a
publicação da porta fica declarada no serviço do runtime.

Para ver onde o runtime está escutando:

```bash
docker exec openplc-runtime sh -c 'cat /proc/net/tcp | grep " 0A "'
```

Os endereços saem em hexadecimal: `05DE` é 1502, `01F6` é 502 e `20FB` é
8443. O prefixo `0100007F` significa `127.0.0.1`; `00000000` significa
todas as interfaces.

---

## Estrutura do repositório

```
.
├── pous/programs/main.ld     programa Ladder (23 rungs)
├── project.json              projeto do OpenPLC Editor
├── docker-compose.yml        OpenPLC Runtime + ponte Modbus
├── requirements.txt          dependências Python
├── ihm/
│   ├── servidor.py           cliente Modbus + servidor HTTP da IHM
│   └── index.html            interface gráfica
└── docs/                     capturas de tela
```

---

## Verificação

O ciclo foi validado no debugger do OpenPLC Editor. O gráfico mostra
`VERDE_A` e `VERDE_B` alternando sem sobreposição, com 14 s entre dois
pulsos da mesma via e 2 s de intervalo entre o fim de um verde e o início
do outro — o tempo do amarelo.

![Editor e debugger](docs/editor-debugger.png)

Com o runtime OpenPLC v4 rodando em Docker, a IHM lê o CLP real pelo socat
em `127.0.0.1:1503`. A captura abaixo mostra a etapa E3 com `VERM_A` e
`VERDE_B` ativos, o que confere com a tabela de etapas.

![IHM rodando com o CLP real](docs/ihm-rodando.png)

Antes disso, o caminho IHM → Modbus → CLP foi exercitado contra um escravo Modbus de
teste com o mesmo mapa de coils: o pulso na coil 8 parte o ciclo em E1, a
sequência percorre as quatro etapas em 14 s, o pulso na coil 9 apaga as seis
lâmpadas e um novo LIGA reinicia em E1. Com o CLP fora do ar, a IHM mostra
`SEM CONEXÃO` e a mensagem do erro, em vez de congelar exibindo o último
estado lido.

---

## Ferramentas

- **OpenPLC Editor 4.4.1** — programação Ladder, debugger e envio ao runtime
- **OpenPLC Runtime v4** — execução do programa e servidor Modbus TCP
- **Docker** e **socat** — runtime isolado e ponte para o servidor Modbus
- **Python 3** com **pymodbus** — cliente Modbus e servidor HTTP da IHM
- **HTML / CSS / JavaScript** — interface da IHM, sem dependências externas
