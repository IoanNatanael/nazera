# Probă completă de operator NAZERA

Comanda de mai jos rulează probele existente dintr-un checkout de încredere, în terminal POSIX, Python 3.12+, ca utilizator ne-root:

```bash
python -I -S -B tools/operator_rehearsal/complete_operator_trial.py
```

Consola prezintă cinci etape și durata efectivă a fiecăreia:

1. Suita de bază: șase probe (proiecte, memorie, corecții, dovezi, buget V1 și exemple software/inginerie/research).
2. Director LOCAL V2: context exact în cererea pregătită (NOT_SENT), răspuns sintetic, calcul pur 4.0, registru SQLite, STOP și UNCERTAIN.
3. Router modele FREE: selecție și cotă pe date sintetice, inclusiv ferestre comune și plafon global.
4. Plan Director cu istoric: estimare consultativă pe cinci lucrări sintetice, cu plafon neschimbat.
5. Buget adaptiv V2: extensii +3/+4 în fixture, sub plafoanele 10/12. V1 rămâne limitat; V2 nu este admis în producție.

Marcaj final așteptat:

```text
PASS_COMPLETE_OPERATOR_TRIAL | 5/5 | OPERATIONAL_AUTHORITY_FALSE | HOLD_CURRENT_START
```

Fiecare etapă folosește un proces cu argumente fixe, mediu curățat, director temporar privat și limite de timp/ieșire. Versiunile scripturilor, codurile de ieșire, marcajele și observațiile așteptate sunt verificate. În caz de eroare, următoarele etape nu se execută și nu există reluare automată. Ieșirea brută a copiilor nu este afișată. La întrerupere sau timeout nu se pretinde cleanup complet dacă nu poate fi confirmat.

Acestea sunt exemple sintetice, nu teste cu clienți reali. Comanda nu pornește produsul, nu transmite cereri unui model, nu verifică facturarea sau eligibilitatea reală Free, nu instalează și nu califică Windows. Verificarea research validează integritatea citărilor, nu autenticitatea surselor. Un checkout ostil nu este izolat de acest runner POSIX.
