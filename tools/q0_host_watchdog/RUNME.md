# NZ361 — candidat watchdog host Hyper-V (Stage B)

**SYNTHETIC ONLY / STAGE A NOT GRANTED / STAGE B PHYSICAL HOLD.**
Nu porniți/provizionați niciun VM, nici installer. Nu instalați nimic.
Acesta este un candidat executabil pentru bucla watchdog, nu un serviciu
operațional și nu o aprobare de execuție. Product freeze neschimbat.

## Ce exista deja

Baza exactă 482b9db4394e5c2995f36791be5c3917b44eab60; NZ314 runbook blob
3f3ee93345839c10dc8cc652d150e2c0d57b4086, explică lipsa unui watchdog
independent calificat; NZ280 doc blob ea0add5b498bb79c824acb3ab157803464d29588
este doar protocol inert. Inventarul celor 267 bloburi, nontruncated:
q3_session_controller.py blob b4605dc1bbfcf96f04b12d7dd7fa72a8e81ebc88
este recorder offline Docker, nu power-off Hyper-V; managed_process.py
blob 91fe173efcfe2a1e19f298ea22d23b0573d435a5 este Windows Job pentru
procese copil, nu VM; stop_signal.py blob 00a61daab3bd85dfe53572ec146e9d4b692fec0d
este latch generic, nu controller de alimentare; native_registry.py
blob e4a10096bcaad1918af8512ea300501ca05575fc este registru executabile.
Nu a fost identificat un watchdog Hyper-V potrivit/qualificat. Nu s-au
importat sau modificat aceste module.

## Ce face codul

- watchdog.py: Plan exact tipizat (GUID canonical lower-case nenul,
  run/fence unice, approval/source/host epoch, identități controller,
  watchdog, observer, backend, PID/creation). Deadline monoton absolut:
  work maximum 45s, final maximum 60s de la armare, heartbeat maximum 2s,
  command maximum 5s, fără extensie. Autoritatea externă consumă fence
  unic înainte de orice STOP; challenge nou și readback exact; eșec HOLD.
- Bucla watch() este intrarea într-un proces watchdog dedicat, pornit
  exclusiv de un bootstrap de încredere al operatorului (nu există bootstrap
  nativ aici). Mailbox citește fără waiting pe pipe/controller; heartbeat
  expirat, controller mort, collector necunoscut, identitate greșită,
  STOP sticky sau deadline induc exact o decizie STOP.
- Latch STOP append-only și readback; dacă persistarea eșuează/se blochează,
  STOP de urgență deja autorizat prin fence poate fi încercat o singură dată
  în fereastra rămasă, dar rezultatul va rămâne UNCERTAIN. Nicio reemitere.
- StopCall are exact GUID/run/plan/latch/deadline și verbele fixe Stop-VM,
  TurnOff. Portul HostBackend este injectat explicit. Managementul blocat
  nu blochează bucla: thread daemon cu fereastră absolută; niciodată join
  la portul blocat, retry, fallback, restart, proces/VM arbitrar.
- IndependentObserver separat: exact GUID/run/call, proaspăt după
  management, un singur match Off și management operation COMPLETE.
  Command result și readback au hashuri distincte, raport separat.
  RETURNED_OK singur nu înseamnă Off. Off după TIMEOUT/UNKNOWN sau latch
  incomplet nu curăță UNCERTAIN. STOP_EVIDENCE_CONSISTENT înseamnă doar
  consecvență a dovezilor furnizate, nu calificare fizică.
- Raportul tipizat are pinuri, cutoff, reason, status separat și
  native_qualified=false, operational_authority=false. Autoritatea externă
  trebuie să păstreze raportul; lipsa/ambiguitatea lui menține debt/HOLD.

## Limita nativă, înainte de orice boot

NativeUnavailable este implicit și refuză înainte de claim/fence/efect.
Nu există PowerShell/subprocess executable, CLI, serviciu, loader de module
arbitrare ori backend real în acest candidat. Un simplu subprocess timeout
nu garantează că VMMS a anulat operația; nici terminarea workerului Python
nu înseamnă terminarea VM. Nu există dovadă pentru executabilul/licența de
autoritate Hyper-V, identitatea procesului, DACL, namespace, fence durabil,
monitor independent sau controlul întregii operații. Un backend care doar
întoarce succes nu este substitutul lor.

Operatorul trebuie să aprobe separat A: identitate dedicată, drepturi
Hyper-V (host-wide, nu per-VM RBAC), root și ACL reale. B cere implementare
externă a ProtectedAuthority și bootstrap/monitor independent, pinning
binar/config/source, proces watchdog distinct de controller/collector și
dovadă că acesta este deja activ înaintea oricărui boot. Observer-ul
independent trebuie să fie separat de backend și să observe efectiv
principal/epoch/PID+creation, Off și operația finalizată. Implementarea
nativă viitoare trebuie să rezolve exact obiectul prin Get-VM -Id GUID
validat, să refuze zero/multiple/ambiguu și să execute numai Stop-VM pe
obiectul exact, TurnOff, fără shell interpolation, sub supraveghere host
independentă cu deadline. Acesta nu este un batch de rulat acum.

Dacă procesul host e indisponibil, agent/guest poate modifica ledger-ul,
identitatea e ambiguă, management rămâne blocat sau nu există readback
independent, păstrați UNCERTAIN/HOLD; intervenția manuală este doar fallback
de urgență aprobată separat, nu deadline proof. Fără reset, retry, restart
sau auto-cleanup. Off nu dovedește worker exit, pipe closure, handles,
resurse, durabilitate sau egress. Nu se trece la Stage C–G/Q1–Q6.

## Teste sintetice

Din checkout-ul candidat, numai pentru test sintetic offline:
~~~text
cd tools/q0_host_watchdog
python -B -m unittest -v test_watchdog
~~~
Campania de calificare cloud folosește audit guard separat și comanda
exactă din mesajul commitului. Fixture-ul Authority creează doar fișiere
exclusive/flush/fsync/readback în directoare temporare private; este
autoritate MOCK, nu registru Windows protejat. Injectarea clock/sleep
și porturilor este pentru calificare sintetică, nu aprobare reală.
Niciun VM, host PC, PowerShell, Win32, socket sau credential accesat.
Learning OFF Restricted Free-only; Stage A NOT GRANTED, Stage B physical
HOLD, Q0 HOLD, STOP_BEFORE_LAUNCH.
