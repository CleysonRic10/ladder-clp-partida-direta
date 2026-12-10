PROGRAM partida_motor
  VAR
    BT_LIGA      AT %IX0.0 : BOOL; (* NA - botao liga: 1 quando apertado *)
    BT_DESLIGA   AT %IX0.1 : BOOL; (* NA - botao desliga: 1 quando apertado *)
    EMERG        AT %IX0.2 : BOOL; (* NA - emergencia: 1 quando acionada *)
    M1           AT %QX0.0 : BOOL; (* contator do motor *)
    LAMP_RODANDO AT %QX0.1 : BOOL; (* sinalizacao: motor funcionando *)
    LAMP_EMERG   AT %QX0.2 : BOOL; (* sinalizacao: emergencia acionada *)
  END_VAR

  M1 := (BT_LIGA OR M1) AND NOT BT_DESLIGA AND NOT EMERG;
  LAMP_RODANDO := M1;
  LAMP_EMERG := EMERG;
END_PROGRAM

CONFIGURATION Config0
  RESOURCE Res0 ON PLC
    TASK task0(INTERVAL := T#20ms, PRIORITY := 0);
    PROGRAM inst0 WITH task0 : partida_motor;
  END_RESOURCE
END_CONFIGURATION
