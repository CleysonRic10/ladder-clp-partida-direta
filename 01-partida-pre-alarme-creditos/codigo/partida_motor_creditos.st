(* Partida de motor com pré-alarme de 10 s e 5 créditos de acionamento *)
(* Recarga: com 0 créditos, aguarda 1 min 30 s e volta para 5        *)

PROGRAM main
  VAR
    BT_LIGA    AT %MX0.0 : BOOL;   (* botoeira liga, NA, não retentiva *)
    BT_DESLIGA AT %MX0.1 : BOOL;   (* botoeira desliga, NA: TRUE = pressionada *)
    TERMICO_OK AT %MX0.2 : BOOL;   (* contato NA do relé térmico (95-98): TRUE = térmico atuado *)
    SIRENE     AT %QX0.0 : BOOL;
    GIROFLEX   AT %QX0.1 : BOOL;
    K1         AT %QX0.2 : BOOL;   (* bobina do contator do motor *)
  END_VAR
  VAR
    CREDITOS   AT %MW0 : INT := 5;   (* exposto ao Modbus para a IHM *)
    LIBERA     : BOOL;
    PRE_ALARME : BOOL;
    MOTOR      : BOOL;
    T_PRE      : TON;
    T_RECARGA  : TON;
    R_LIGA     : R_TRIG;
    R_MOTOR    : R_TRIG;
  END_VAR

  R_LIGA(CLK := BT_LIGA);
  LIBERA := (NOT BT_DESLIGA) AND (NOT TERMICO_OK);

  (* Liga: só aceita se houver crédito e o motor estiver parado *)
  IF R_LIGA.Q AND LIBERA AND (CREDITOS > 0) AND NOT PRE_ALARME AND NOT MOTOR THEN
    PRE_ALARME := TRUE;
  END_IF;

  (* 10 s de sirene e giroflex, depois liga o motor *)
  T_PRE(IN := PRE_ALARME, PT := T#10s);
  IF T_PRE.Q THEN
    MOTOR := TRUE;
    PRE_ALARME := FALSE;
  END_IF;

  (* Desliga ou térmico desarmado cancela tudo *)
  IF NOT LIBERA THEN
    PRE_ALARME := FALSE;
    MOTOR := FALSE;
  END_IF;

  (* Cada partida do motor gasta 1 crédito *)
  R_MOTOR(CLK := MOTOR);
  IF R_MOTOR.Q THEN
    CREDITOS := CREDITOS - 1;
  END_IF;

  (* Sem créditos: espera 1 min 30 s e recarrega 5 *)
  T_RECARGA(IN := (CREDITOS <= 0), PT := T#90s);
  IF T_RECARGA.Q THEN
    CREDITOS := 5;
  END_IF;

  SIRENE   := PRE_ALARME;
  GIROFLEX := PRE_ALARME OR MOTOR;
  K1       := MOTOR;
END_PROGRAM

CONFIGURATION Config0
  RESOURCE Res0 ON PLC
    TASK task0(INTERVAL := T#20ms, PRIORITY := 0);
    PROGRAM instance0 WITH task0 : main;
  END_RESOURCE
END_CONFIGURATION
