NEXUS RC2 + NICE 1.2 — Brain Interface Compact
Bază: RC2 FULL, cu patch-ul Chat PC Access aplicat. Nu include date sau configurații.

Instalare: închide Autopilot și NEXUS, realizează backup, extrage fișierele
DIRECT în rădăcina instalării (unde se află START_NEXUS_10.bat).
Nu există folder exterior. Acceptă suprascrierea fișierelor incluse.
Nu este necesar reload al extensiei Brave. Nu modifica SQLite manual.

Interfață: inspector ascuns implicit; selectează un eveniment pentru a-l deschide.
Un singur meniu contextual Acțiuni afișează acțiunile eligibile deja existente.
Date tehnice (JSON) afișează diagnosticul brut. Stările sunt explicate în română.
Brain Direct: 12.000 caractere pe mesaj, multiline, Enter pentru rând nou,
Ctrl+Enter sau Trimite pentru trimitere. Mesajele peste limită nu sunt trunchiate,
ci rămân în editor. Mesajele lungi apar ca previzualizare în flux; textul integral
se poate citi în inspector. Ultimele 48 intrări sunt păstrate local, iar contextul
istoric transmis modelului rămâne limitat pentru consum controlat.

AML: buget de răspuns 768 tokeni, context 4096/8192/12288 în funcție de intrare,
cerere think=false pentru analiza operațională scurtă, timeout maxim 120s.
Răspunsurile HTTP/JSON invalide, goale sau trunchiate sunt respinse explicit.
Nu se modifică autoritatea, protecțiile sau logica de trimitere în browser.
JSON lipit în Brain Direct este text de analizat, nu import de mandate.

Validare offline: 63 teste, 59 PASS, 4 SKIP (PySide6 indisponibil).
Nu a fost verificat Ollama real, Brave sau aspectul Qt real în Windows.
Cauza exactă a erorii din captura utilizatorului nu este confirmată; patch-ul
tratează explicit căile de eroare observabile și ajustările de buget.
