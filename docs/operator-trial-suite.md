# Probă de operator NAZERA, offline

Dintr-un checkout de încredere, în terminal POSIX (utilizator ne-root, Python 3.12+), rulează:

```bash
python -I -S -B tools/operator_rehearsal/operator_trial_suite.py
```

O singură comandă parcurge șase demonstrații existente, fiecare într-un proces separat:

1. Proiecte, conversații, ciorne, note, fișiere și STOP.
2. Memorie automată: propunere, redeschidere după 3 zile simulate, confirmare și izolare.
3. Corecție și uitare logică, verificate după redeschidere.
4. Reutilizarea a două dovezi sintetice și reverificarea pentru cont nou, expirare sau contradicție.
5. Plafonul adaptiv de apeluri sintetice, registrul SQLite și STOP.
6. Exemplele software (CSV), inginerie (pompă) și research (integritatea citărilor).

Consola arată rezultatul și timpul efectiv al fiecărui pas. Rezultatul final așteptat:

```text
PASS_OPERATOR_TRIAL_OFFLINE | 6/6 | OPERATIONAL_AUTHORITY_FALSE | HOLD_CURRENT_START
```

Dacă oricare script nu corespunde versiunii așteptate, depășește timpul sau volumul de ieșire permis, returnează eroare ori nu furnizează marcajul și observațiile finale exacte, proba se oprește. Restul pașilor nu sunt rulați. Nu se propagă ieșirea brută din procesele copil.

## Limite

- Doar fixture-uri și date sintetice; nu accesează proiectele reale sau cheile API.
- Nu pornește produsul, modelul AI, serverul, instalatorul sau furnizorii.
- Nu este o calificare Windows, o dovadă de eligibilitate Free-tier sau de facturare.
- Verificarea research validează integritatea citărilor; nu verifică autenticitatea surselor și nu reprezintă un experiment.
- Executarea POSIX într-un checkout de încredere nu este un sandbox împotriva codului nativ ostil. La întrerupere sau timeout nu se pretinde cleanup complet al fixture-ului copil.
