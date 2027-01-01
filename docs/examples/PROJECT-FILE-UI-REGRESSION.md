# Reproducerea regresiilor UI pentru fișiere (NZ697)

Înainte, cele două teste Node cereau directoare de capturi actuale
ca argumente: Alpha/Beta pentru arbore și Alpha/Beta/limit pentru
preview text. Invocarea obișnuită fără argumente producea
`undefined.matchAll` / JSON undefined înainte de a testa UI-ul.
Nu era dovadă de defect de markup, handler sau STOP.

Acum, din checkout-ul de încredere, pe **Linux non-root** cu
Node 24 și CPython 3.12–3.14:

```sh
node --test tests/test_project_file_tree_ui.cjs tests/test_project_file_text_preview_ui.cjs
```

Bootstrap-ul de test pornește numai cele cinci selecții Python
existente de prezentare NZ558/NZ561, fiecare cu fixture nou,
TMPDIR/HOME privat, mediu minim, umask 077, Python -I -S -B, audit
deny-effect și timeout bounded. Utilizează Handler socketless real,
verifică rezultatele și preia exact capturile HTML/JSON produse de acele
teste. Nu generează sau reconstruiește răspunsuri pozitive artificiale,
nu pornește serverul, browserul sau produsul și nu accesează un profil
real. Capturile temporare sunt șterse la ieșirea procesului de test.

Argumentele explicite originale rămân suportate:

```sh
node tests/test_project_file_tree_ui.cjs /cale/captura-alpha /cale/captura-beta
node tests/test_project_file_text_preview_ui.cjs /cale/captura-alpha /cale/captura-beta /cale/captura-limit
```

Acestea trebuie să fie capturi actuale autorizate, nu șabloane
construite manual. Argumentele parțiale, capturile lipsă sau
fișierele prea mari produc eroare explicită, fără fallback sau skip.
Într-un mediu care nu poate genera fixture-ul POSIX, furnizează
capturile exacte dintr-o calificare compatibilă.

Testele VM originale, toate oracolele, limitele și handler-ul
de producție rămân neschimbate; numai inițializarea datelor de test
este reparată. Este o calificare socketless + DOM simulat, nu browser
Windows sau runtime live.

Regresie helper:

```sh
node --test tests/test_project_file_ui_capture.cjs
```
