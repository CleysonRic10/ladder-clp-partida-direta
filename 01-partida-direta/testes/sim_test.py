"""Simula a logica de codigo/partida_motor.st (um ciclo de varredura por passo)
e valida o comportamento descrito no roteiro de testes do README.

Convencao: todos os botoes sao NA (0 = repouso, 1 = apertado).
Uso: python3 sim_test.py
"""


class Plc:
    def __init__(self):
        self.liga = 0
        self.desliga = 0
        self.emerg = 0
        self.m1 = False
        self.rodando = False
        self.lamp_emerg = False

    def scan(self):
        self.m1 = bool((self.liga or self.m1) and not self.desliga and not self.emerg)
        self.rodando = self.m1
        self.lamp_emerg = bool(self.emerg)


p = Plc()

# 1) repouso: tudo desligado
p.scan()
assert not p.m1 and not p.rodando and not p.lamp_emerg

# 2) pulso em LIGA: liga e sela
p.liga = 1; p.scan(); assert p.m1 and p.rodando
p.liga = 0; p.scan(); assert p.m1, "o selo deve manter o motor ligado"
p.scan(); assert p.m1

# 3) DESLIGA para o motor e ele nao religa sozinho
p.desliga = 1; p.scan(); assert not p.m1 and not p.rodando
p.desliga = 0; p.scan(); assert not p.m1, "nao pode religar sozinho"

# 4) EMERGENCIA com o motor ligado: desliga e acende a lampada vermelha
p.liga = 1; p.scan(); p.liga = 0; p.scan(); assert p.m1
p.emerg = 1; p.scan()
assert not p.m1 and not p.rodando and p.lamp_emerg

# 5) liberar a emergencia: lampada apaga e o motor continua desligado
p.emerg = 0; p.scan()
assert not p.lamp_emerg and not p.m1, "nao pode religar sozinho apos a emergencia"

# 6) LIGA com emergencia acionada e ignorado
p.emerg = 1; p.liga = 1; p.scan(); assert not p.m1
p.liga = 0; p.emerg = 0; p.scan(); assert not p.m1

# 7) LIGA e DESLIGA juntos: DESLIGA tem prioridade
p.liga = 1; p.desliga = 1; p.scan(); assert not p.m1
p.liga = 0; p.desliga = 0; p.scan(); assert not p.m1

print("TODOS OS TESTES PASSARAM")
