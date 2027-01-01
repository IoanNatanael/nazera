# NZ880 — worker server V2 fix, constructor inert

`offline_demo_server_v2.offline_demo_server_v2()` este OFF; enabled true
rămâne HOLD înainte de orice listener, import app sau emitere de receipt.
Clasa privată fixă nu primește socket, factory, handler ori receipt. Are
aceleași 12 sloturi HTTP + 1 rezervat STOP și înregistrează thread-urile
prin portul existent `_WorkerHooks` / `DemoShutdownOwner`.

Corpul workerului normal păstrează ordinea exactă a protocolului
`socketserver.ThreadingMixIn.process_request_thread` (finish/error/shutdown),
dar apelează corpurile fixe de clasă capturate, nu dispatch dinamic pe
instanță; drift-ul delegaților înainte/în timpul workerului produce HOLD.
Eliberează în finally slotul original reținut, nu un atribut înlocuit. Nu utilizează metoda de start neînregistrat
a mixin-ului. Workerul rezervat păstrează shutdown/finally slot și termenul
de 1s; parserul STOP autorizat este încă în app.py, fără port independent.
Nu îl reproduce și nu importă app: rezultatul inert este explicit
HOLD_STOP_PARSER_UNAVAILABLE, niciun request nu autentifică sau declanșează STOP.
Workerul normal inert nu dispune HTTP; rezultatul este HOLD_NO_HTTP_HANDLER.

Testele folosesc requesturi inert tipizate, thread-uri reale, watcherul
existent de STOP cu ledger SQLite temporar, consolă inertă cu barrier și
același shutdown owner. Confirmă ocupare 12+1, BUSY, eliberare exactă,
erori fixe fără log, drift de target, start incert fără replay și
observația strict sintetică a încetării. Nu pornesc app, port, browser,
provider, recovery sau START. Constructorul nativ, handlerul/pairingul,
parserul STOP real și supervisorul de închidere rămân calificare separată.

NZ890 integrează exclusiv fixture-uri private fixe enum în slotul rezervat:
STOP sintetic corect, token greșit, pair, JSON nevid. Fără bytes furnizați
de apelant, token real sau callback. Cererea implicită păstrează
HOLD_STOP_PARSER_UNAVAILABLE; fixture-ul pe slot normal este HOLD_RESERVED_ONLY.
Parserul NZ887 exact este apelat numai în slotul rezervat, rezultatul
FRAME_VALID_ONLY/HOLD nu modifică latch-ul sau ledgerul STOP și nu emite
răspuns. Identitatea parserului/fixture-ului este verificată înainte și după,
cu deadline absolut original al slotului înainte/după clasificare și
deadline intern inert per octet; nu este calificare a I/O nativ. Orice derivă
produce HOLD sticky, fără schimbarea constructorului public OFF/HOLD.
