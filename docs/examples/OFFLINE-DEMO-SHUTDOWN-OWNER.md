# Închidere demonstrație offline — candidat dezactivat

`offline_demo_shutdown_owner.py` oferă un port intern, nu o rută sau un
launcher. App-ul actual rămâne neschimbat, inclusiv pinul R2. În
`app.LocalServer`, firele HTTP sunt daemon și firul STOP rezervat este creat
separat; `start_pair_console` returnează doar bool, iar `_serve` deține local
watcher-ul. `close_server` nu returnează dovada încetării acestor fire.
`execution_authority.finish_stop` confirmă persistența istorică, nu
`cleanup_errors == 0` sau încetarea tuturor workerilor.

Portul nou păstrează identitatea fiecărui Thread înaintea pornirii (maxim
128 într-o demonstrație, watcher și consolă obligatorii), refuză înregistrări
după sigilare și schimbarea identității STOP/COMPLETE/FLIGHT înainte de
înregistrare sau start (refuzul rămâne sticky), folosește un singur termen monoton de maximum 2 secunde pentru
join, verifică același listener și ieșirea buclei serve, separat de STOP,
zborul STOP finalizat, persistența istorică, erori și pending. Nici lipsa
erorilor, nici persistența nu implică încetarea proceselor externe. Nu
recitește/inițializează profilul sau ledgerul. Nicio decizie nu acordă
autoritate de pornire/restart sau ștergere profil.

Integrarea viitoare necesită contractul de constructor exact (markerul
`FreshListenerCreation` înainte de creare, clasa cu versiunea, captură
originală, înainte de serve sau orice worker), rutarea tuturor spawn-urilor
prin port, apoi sigilare înainte de închiderea listenerului și observație după
închidere. App-ul pin-uit de astăzi nu are aceste hook-uri și este refuzat:
nu se poate reconstrui retrospectiv o listă completă de fire. Închiderea
listenerului rămâne în host; observatorul nu cheamă `server_close()` care
poate bloca. Un supervisor viitor trebuie să dețină și timpul/rezultatul
acestei operații, precum și identitatea nativă, browserul și procesele, și să
verifice STOP/ledger curent înainte de orice restart.

Testele folosesc un listener explicit inert (fără socket) și fire reale Python,
plus fixture-ul SQLite STOP existent. Rezultatul pozitiv este strict
`SYNTHETIC_OWNED_CESSATION_OBSERVED`, nu probă Windows, rețea sau execuție
completă. Într-un host viitor, chiar observația pozitivă a handle-urilor
rămâne `OWNED_CESSATION_OBSERVED_REVIEW_REQUIRED`, nu acceptare de release.
