# Probă completă offline: memoria hibridă

Din rădăcina checkoutului exact verificat, pe Linux/Python 3.12+:

```bash
python3 -I -S -B tools/operator_rehearsal/complete_memory_trial.py
```

Rulează fără argumente, fără profil RSA_DATA și fără START. Comanda verifică sursele fixate, execută suita completă anterioară și trei grupuri fixe de aserțiuni reale pe fixture-uri SQLite temporare: context hibrid V3, corecție explicită între surse și propuneri literale pending. Fiecare grup pornește într-un proces separat cu mediu privat; noile grupuri refuză rețeaua și procesele externe. Raportul afișează numai rezultate sintetice după verificarea tuturor markerilor, nu prompturi sau date brute.

`PASS_COMPLETE_MEMORY_TRIAL | 4/4` confirmă doar aceste aserțiuni offline. Nu califică instalarea Windows, modelul real, furnizorii, START sau autorizarea operațională. `HOLD_COMPLETE_MEMORY_TRIAL` oprește proba fără reluare automată.
