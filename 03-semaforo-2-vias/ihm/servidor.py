#!/usr/bin/env python3
"""
Servidor da IHM do semaforo de 2 vias.

Le as lampadas do CLP (OpenPLC Runtime v4) por Modbus TCP, publica o
estado em JSON e repassa os comandos dos botoes para o CLP.

Mapa Modbus (coils, confirmado no Address Mapping Reference do Editor):

    coil 0 -> %QX0.0 -> VERM_A     leitura
    coil 1 -> %QX0.1 -> AMAR_A     leitura
    coil 2 -> %QX0.2 -> VERDE_A    leitura
    coil 3 -> %QX0.3 -> VERM_B     leitura
    coil 4 -> %QX0.4 -> AMAR_B     leitura
    coil 5 -> %QX0.5 -> VERDE_B    leitura
    coil 8 -> %MX0.0 -> LIGA       leitura e escrita
    coil 9 -> %MX0.1 -> DESLIGA    leitura e escrita

A porta padrao e 1503, publicada pelo servico modbus-bridge do
docker-compose: o runtime v4 liga o servidor Modbus ao loopback do
container, fora do alcance da porta publicada. Veja o comentario no
docker-compose.yml.

LIGA e DESLIGA usam %MX (memoria) em vez de %IX (entrada) porque o
Runtime v4 nao tem pinos fisicos: nada produz %IX nesse alvo. A memoria
e dimensionada pelo Buffer Mapping do servidor Modbus, e coils aceitam
escrita, o que permite acionar os botoes pela IHM.

Os botoes enviam um pulso (liga, espera, desliga). Se LIGA ficasse
permanentemente em TRUE, o ciclo reiniciaria sozinho logo apos o
DESLIGA, porque a rung 1 voltaria a setar E1 no scan seguinte.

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

# lampadas: coils 0 a 5, na ordem em que aparecem no buffer
LAMPADAS = ["VERM_A", "AMAR_A", "VERDE_A", "VERM_B", "AMAR_B", "VERDE_B"]

COIL_LIGA = 8
COIL_DESLIGA = 9
TOTAL_COILS = 10

# duracao do pulso do botao, em segundos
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

        bits = list(resposta.bits)[:TOTAL_COILS]
        lampadas = dict(zip(LAMPADAS, (bool(b) for b in bits[:6])))

        return {
            "lampadas": lampadas,
            "liga": bool(bits[COIL_LIGA]),
            "desliga": bool(bits[COIL_DESLIGA]),
        }, None

    except SemConexao as erro:
        return None, str(erro)
    except ModbusException as erro:
        return None, "falha Modbus na leitura: %s" % erro
    except OSError as erro:
        return None, "sem conexao com %s:%s (%s)" % (PLC_HOST, PLC_PORT, erro)


def pulsar(coil):
    """Liga a coil, espera e desliga, simulando o aperto de um botao."""
    try:
        with _trava:
            cliente = conectar()
            cliente.write_coil(coil, True, slave=PLC_UNIT)
        time.sleep(PULSO)
        with _trava:
            cliente = conectar()
            cliente.write_coil(coil, False, slave=PLC_UNIT)
        return None
    except SemConexao as erro:
        return str(erro)
    except ModbusException as erro:
        return "falha Modbus na escrita: %s" % erro
    except OSError as erro:
        return "sem conexao com %s:%s (%s)" % (PLC_HOST, PLC_PORT, erro)


def etapa_atual(lamp):
    """Deduz a etapa E1..E4 a partir das lampadas acesas."""
    if lamp["VERDE_A"]:
        return 1
    if lamp["AMAR_A"]:
        return 2
    if lamp["VERDE_B"]:
        return 3
    if lamp["AMAR_B"]:
        return 4
    return 0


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
                self._json(200, {"conectado": False, "erro": erro})
            else:
                estado["conectado"] = True
                estado["etapa"] = etapa_atual(estado["lampadas"])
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
            coil = COIL_LIGA
        elif acao == "desliga":
            coil = COIL_DESLIGA
        else:
            self._json(400, {"ok": False, "erro": "acao deve ser liga ou desliga"})
            return

        erro = pulsar(coil)
        if erro:
            self._json(200, {"ok": False, "erro": erro})
        else:
            self._json(200, {"ok": True, "acao": acao, "coil": coil})

    def log_message(self, formato, *args):
        pass  # silencia o log de cada requisicao


def main():
    print("IHM do semaforo de 2 vias")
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
