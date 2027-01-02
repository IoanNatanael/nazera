# Repetiție owner Windows D — candidat nereulat nativ

Numai cu mandat separat, într-un proces Python preinstalat de încredere
`-I -S -B`, non-elevated, pe un arbore verificator separat și pin-uit
independent. Nu rula din distribuția verificată. Intrarea nouă:
`tools/restricted_demo/run_native_owner_rehearsal_v1.py`, opțiunea explicită
`--rehearse-native-owner` și aceiași cinci parametri de sursă/pini ca NZ847.
Nu este START; nu produce receipt de lansare.

Verificatorul exact include dependențele fixate în cod. Sursa externă
trebuie să conțină aceleași bytes pentru fiecare dependență; se execută numai
copiile verificate din arborele independent. Se folosește aceeași identitate
a clasei `_ReviewedSourceOwner` din namespace-ul privat NZ847. Issuer-ul
original NZ841 rămâne hard-disabled, fără schimbare de flag.

Consola trebuie dedicată, atașată exclusiv procesului Python (lista Win32
exact un PID și un singur thread Python). Un CMD obișnuit cu shell atașat
poate fi refuzat. Se folosește doar PeekConsoleInputW neconsumator cu max
256 records și prefix stabil; un singur snapshot cu 257 sloturi (ultimul
este control de supracapacitate) evită diferența count/peek la tastare.
Nu ReadConsole/readline/getwch, fără thread ascuns. Tastele nu se afișează;
interfața arată exclusiv numărul de caractere introduse (0–32), fără a
reproduce caracterele. Textul de intenție este afișat explicit: confirmi doar
proba owner offline, nu START. Tastează doar codul aleatoriu canonic de 32
caractere hex mici (128 biți, aceeași entropie), Backspace pentru corecție,
apoi Enter. Codul exact și reobservarea aceleiași surse sunt obligatorii,
fără acceptare automată. Expiră în aceleași 60s; nu aștepta răspuns extern.
HOLD arată un cod de motiv dintr-o listă fixă, fără date de intrare sau text
arbitrar de excepție. Schimbarea consolei/sursei produce
HOLD fără retry.
Liveness Windows și structurile consolei sunt încă NOT_RUN nativ.

După consimțământ: director nou aleatoriu lângă arborele verificator
dedicat, prin plan/reserve/fresh_profile istorice, mediu SystemRoot/RSA_DATA
proaspăt, StoragePaths și mutex real profile_guard. Se reobservă handle-urile
originale, drive mapping, final DOS/NT path, file IDs, DACL și același mutex
prin OpenMutexW/CompareObjectHandles. Se verifică identitatea și golirea
înainte de închiderea exactă a mutex-ului și handle-urilor directorului.
După eliberare nu se recitește și nu se șterge nicio cale: identitatea
curentă nu mai este calificată. Se lasă directoarele temporare pentru
inspecție, fără pretenția că obiectele inițiale sunt încă la aceleași căi.
Singleton-ul nu se resetează; procesul trebuie să se termine. Orice
incertitudine rămâne HOLD, fără retry. Operatorul poate aproba ulterior
separat cleanup sigur, cu identitate și ștergere legate de handle.

Observația nativă posibilă: DISPOSABLE_NATIVE_OWNER_OBSERVED_NO_START,
numai după închiderea confirmată a handle-urilor. Separat, cleanup rămâne
DISPOSABLE_DIRECTORIES_RETAINED_CLEANUP_NOT_QUALIFIED, exit 3 (HOLD).
Nu dovedește ledger/STOP, metadate SQLite,
izolare OS, listener, browser, pairing, START sau autoritate. Acestea rămân
necalificate. Nu importă app/engine/provider/authority; auditul refuză
rețea, procese externe, ștergere/redenumire și importurile operaționale. Nu rula încă pe laptop.
