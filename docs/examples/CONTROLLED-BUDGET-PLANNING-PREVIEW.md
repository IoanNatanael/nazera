# Buget adaptiv în UI · fixture NZ690

Preview vizual autonom din registrele SQLite sintetice reale NZ677/680
și estimatorul istoric NZ684. Nu înlocuiește sumarul live existent și
nu încarcă nimic în indexul obișnuit. Fără server, AI, furnizor, tarif,
cotă reală, proiect real sau admitere în producție.

Din checkout-ul verificat, POSIX, utilizator obișnuit:

```sh
python -I -S -B tools/operator_rehearsal/controlled_budget_planning_preview.py > nazera-budget.html
```

Dacă rezultatul comenzii este zero, deschide HTML-ul autonom (și pe
Windows după copiere). Alege scenariul și **Verifică sumarul selectat**.

- +3: specialist de la 2 la 5, Director de la 2 la 5; total 10/10
  apeluri, 327680 tokeni rezervați / 1000 observați sintetic.
- +4: specialist de la 2 la 6, Director de la 2 la 6; total 12/12,
  393216 rezervați / 1200 observați sintetic.
- Plafonul inițial global rămâne fix. +4 sub plafon 10 refuză extensia;
  rămân cele patru rezervări inițiale. V1 SOFT_LIMIT, V2 calificat
  exclusiv în fixture; următorul apel și STOP refuzate efectiv.
- Estimare istorică separată: 5 joburi sintetice similare, 3 excluse;
  P90 observat vs rezervat, propunere și plafon existent neschimbat.
  Suma timeout-urilor rezervate nu este deadline.

Generatorul execută typed consent/receipt/reserve/finalize și
estimarea reală din registrele in-memory, verifică hard cap/STOP
și închide toate registrele înainte de a emite strict agregatele
bounded. Nu exportă payload-uri, receipt-uri, identități de cont,
modele sau chei. Identitățile proiectelor/misiunilor sintetice sunt
folosite doar pentru delimitarea snapshotului, nu sunt afișate.
Schimbările de selecție/generație și vizibilitate invalidează sumarul;
STOP local nu permite reluarea în acea pagină. Nu este STOP nativ
persistent și separarea afișajului nu este izolare de securitate.

Test:

```sh
node --test tests/test_controlled_budget_planning_preview.cjs
```

Testul generează HTML din fixture-urile reale și execută scriptul exact
în DOM simulat. Nu este calificare browser Windows, runtime ori
măsurare de cote/prețuri live.
