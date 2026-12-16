#!/usr/bin/env python3
"""
Servidor da IHM da partida de motor com pre-alarme e creditos.

Le as lampadas do CLP (OpenPLC Runtime v4) por Modbus TCP, publica o
estado em JSON e repassa os comandos dos botoes e da chave do termico.

Mapa Modbus (conferido no Address Mapping Reference do Editor):

    holding 0 -> %MW0 -> CREDITOS    leitura (buffer: %MW = 1)

    coil 0  -> %QX0.0 -> SIRENE      leitura
    coil 1  -> %QX0.1 -> GIROFLEX    leitura
    coil 2  -> %QX0.2 -> K1          leitura
    coil 8  -> %MX0.0 -> BT_LIGA     leitura e escrita (pulso)
    coil 9  -> %MX0.1 -> BT_DESLIGA  leitura e escrita (segurado)
    coil 10 -> %MX0.2 -> TERMICO_OK  leitura e escrita (segurado)

Entradas ficam em %MX porque o Runtime v4 nao tem pinos fisicos: nada
produz %IX nesse alvo. A memoria e dimensionada pelo Buffer Mapping do
servidor Modbus (mxBits = 3), e coils aceitam escrita.

A porta padrao e 1503, publicada pelo servico modbus-bridge do
docker-compose: o runtime v4 liga o servidor Modbus ao loopback do
container, fora do alcance da porta publicada.

Uso:
    pip install -r requirements.txt
    python3 ihm/servidor.py
    # abre http://localhost:8000

Variaveis de ambiente:
    PLC_HOST     endereco do CLP            (padrao 127.0.0.1)
    PLC_PORT     porta Modbus TCP           (padrao 1503)
    PLC_UNIT     unit id do escravo         (padrao 1)
    IHM_PORT     porta da pagina da IHM     (padrao 8000)
"""

import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from pymodbus.client import ModbusTcpClient
from pymodbus.exceptions import ModbusException

PLC_HOST = os.environ.get("PLC_HOST", "127.0.0.1")
PLC_PORT = int(os.environ.get("PLC_PORT", "1503"))
PLC_UNIT = int(os.environ.get("PLC_UNIT", "1"))
IHM_PORT = int(os.environ.get("IHM_PORT", "8000"))

# saidas (lampadas): coils 0 a 2
LAMPADAS = ["SIRENE", "GIROFLEX", "K1"]

COIL_LIGA = 8
COIL_DESLIGA = 9
COIL_TERMICO = 10
TOTAL_COILS = 11

# CREDITOS fica em %MW0 (holding register 0)
HR_CREDITOS = 0

# duracao do pulso do botao LIGA, em segundos
PULSO = 0.25

PASTA = Path(__file__).resolve().parent

_cliente = None
_trava = threading.Lock()


class SemConexao(Exception):
    """O CLP nao aceitou a conexao TCP."""


def conectar():
    """Devolve um cliente Modbus conectado, reaproveitando a conexao."""
    global _cliente
    if _cliente is None or not _cliente.connected:
        _cliente = ModbusTcpClient(PLC_HOST, port=PLC_PORT, timeout=1.0)
        if not _cliente.connect():
            raise SemConexao(
                "nada atende em %s:%s. O runtime esta rodando e o PLC em "
                "RUNNING? A porta do servidor Modbus no Editor bate com a "
                "ponte do docker-compose?" % (PLC_HOST, PLC_PORT)
            )
    return _cliente


def ler_estado():
    """Le as coils e devolve (estado, mensagem de erro)."""
    try:
        with _trava:
            cliente = conectar()
            resposta = cliente.read_coils(0, count=TOTAL_COILS, slave=PLC_UNIT)

        if resposta.isError():
            return None, "o CLP recusou a leitura das coils 0 a %d: %s" % (
                TOTAL_COILS - 1, resposta)

        with _trava:
            cliente = conectar()
            registros = cliente.read_holding_registers(
                HR_CREDITOS, count=1, slave=PLC_UNIT)

        if registros.isError():
            return None, "o CLP recusou a leitura de %%MW%d (CREDITOS): %s" % (
                HR_CREDITOS, registros)

        bits = [bool(b) for b in list(resposta.bits)[:TOTAL_COILS]]
        return {
            "lampadas": dict(zip(LAMPADAS, bits[0:3])),
            "liga": bits[COIL_LIGA],
            "desliga": bits[COIL_DESLIGA],
            "termico": bits[COIL_TERMICO],
            "creditos": int(registros.registers[0]),
        }, None

    except SemConexao as erro:
        return None, str(erro)
    except ModbusException as erro:
        return None, "falha Modbus na leitura: %s" % erro
    except OSError as erro:
        return None, "sem conexao com %s:%s (%s)" % (PLC_HOST, PLC_PORT, erro)


def escrever(coil, valor):
    """Escreve uma coil. Devolve mensagem de erro ou None."""
    try:
        with _trava:
            cliente = conectar()
            cliente.write_coil(coil, valor, slave=PLC_UNIT)
        return None
    except SemConexao as erro:
        return str(erro)
    except ModbusException as erro:
        return "falha Modbus na escrita: %s" % erro
    except OSError as erro:
        return "sem conexao com %s:%s (%s)" % (PLC_HOST, PLC_PORT, erro)


def pulsar(coil):
    """Liga a coil, espera e desliga: aperto rapido de um botao."""
    erro = escrever(coil, True)
    if erro:
        return erro
    time.sleep(PULSO)
    return escrever(coil, False)


class Handler(BaseHTTPRequestHandler):

    def _responder(self, codigo, corpo, tipo):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corpo)

    def _json(self, codigo, dados):
        self._responder(codigo, json.dumps(dados).encode(), "application/json")

    def do_GET(self):
        if self.path.startswith("/api/estado"):
            estado, erro = ler_estado()
            if erro:
                self._json(200, {"conectado": False, "erro": erro,
                                 "plc": "%s:%s" % (PLC_HOST, PLC_PORT)})
            else:
                estado["conectado"] = True
                estado["plc"] = "%s:%s" % (PLC_HOST, PLC_PORT)
                self._json(200, estado)
            return

        if self.path in ("/", "/index.html"):
            pagina = PASTA / "index.html"
            if pagina.exists():
                self._responder(200, pagina.read_bytes(), "text/html; charset=utf-8")
            else:
                self._responder(404, b"index.html nao encontrado", "text/plain")
            return

        self._responder(404, b"nao encontrado", "text/plain")

    def do_POST(self):
        if not self.path.startswith("/api/comando"):
            self._responder(404, b"nao encontrado", "text/plain")
            return

        tamanho = int(self.headers.get("Content-Length", "0") or 0)
        try:
            pedido = json.loads(self.rfile.read(tamanho) or b"{}")
        except ValueError:
            self._json(400, {"ok": False, "erro": "corpo invalido"})
            return

        acao = pedido.get("acao")
        if acao == "liga":
            erro = pulsar(COIL_LIGA)
        elif acao == "desliga":
            erro = pulsar(COIL_DESLIGA)
        elif acao == "termico":
            valor = bool(pedido.get("valor"))
            erro = escrever(COIL_TERMICO, valor)
        else:
            self._json(400, {"ok": False,
                             "erro": "acao deve ser liga, desliga ou termico"})
            return

        if erro:
            self._json(200, {"ok": False, "erro": erro})
        else:
            self._json(200, {"ok": True, "acao": acao})

    def log_message(self, formato, *args):
        pass  # silencia o log de cada requisicao


def main():
    print("IHM da partida de motor com pre-alarme e creditos")
    print("  CLP     %s:%s (unit %s)" % (PLC_HOST, PLC_PORT, PLC_UNIT))
    print("  pagina  http://localhost:%s" % IHM_PORT)
    print("  Ctrl+C para parar")

    servidor = ThreadingHTTPServer(("127.0.0.1", IHM_PORT), Handler)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nencerrando")
    finally:
        servidor.server_close()
        if _cliente is not None:
            _cliente.close()


if __name__ == "__main__":
    main()
