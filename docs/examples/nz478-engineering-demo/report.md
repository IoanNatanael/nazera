# Demo ISA · recuperare după eroare

## Obiectiv

DEMO offline: calculează densitatea ISA la 0, 1000 și 2000 m; demonstrează recuperarea după o operație numerică invalidă. Nu sunt date măsurate.

## Concluzie propusă

Exemplu ingineresc sintetic: trei scenarii ISA cu viteze de vânt presupuse; estimare de putere brută, nu măsurători, performanță reală sau recomandare de turbină. În acest fixture s-au executat numai calculul ISA și raportul selectat, nu recuperarea după eroare.

## Dovezi cu hash verificat

- f86df3cfa5cc4ffca2db150c9fd7f483 · isa · instrument determinist

  - steps/f86df3cfa5cc4ffca2db150c9fd7f483/action.json · SHA-256 2402993f3a5c931b4caf58ef6d9236eacbc7e7c55efd670e59572e8827ceeda8

  - steps/f86df3cfa5cc4ffca2db150c9fd7f483/parameters.json · SHA-256 99969ef4b45d0bace9b6fbdce8e82d49c9bebe4c9dd6b353d58755024ffa1edb

  - steps/f86df3cfa5cc4ffca2db150c9fd7f483/result.txt · SHA-256 0416f8debc42c955e537063b8a4216940a4ca88996d7178f2caa6b9bec3f2fe7

  - steps/f86df3cfa5cc4ffca2db150c9fd7f483/wind.csv · SHA-256 bf7c845b875dfc2a85c12d1dc076fcbc794b60e76cbac720f19e005699ed6f27

## Sinteză ISA — MODEL_ASSUMPTIONS_NOT_MEASURED

Altitudine geopotențială ISA (nu AGL). Consistență cu același model determinist, nu verificare independentă, măsurători sau performanță reală. Putere eoliană brută în kW, fără pierderi sau randament suplimentar presupus.

Evidență f86df3cfa5cc4ffca2db150c9fd7f483 · MODEL_ASSUMPTIONS_NOT_MEASURED

parameters.json · SHA-256 99969ef4b45d0bace9b6fbdce8e82d49c9bebe4c9dd6b353d58755024ffa1edb

wind.csv · SHA-256 bf7c845b875dfc2a85c12d1dc076fcbc794b60e76cbac720f19e005699ed6f27

Vânt presupus · Arie (m²): 10 · Cp: 0.4

| Altitudine (m) | T (K) | Presiune (Pa) | Densitate (kg/m³) | Vânt (m/s) | Putere brută (kW) |
|---:|---:|---:|---:|---:|---:|
| 0 | 288.15 | 101325.0 | 1.225000018124288 | 5 | 0.306250004531072 |
| 1000 | 281.65 | 89874.56291621955 | 1.1116425003060326 | 7 | 0.7625867552099383 |
| 2000 | 275.15 | 79495.20193405099 | 1.0064900974626037 | 9 | 1.4674625621004762 |

Rânduri totale: 3 · afișate: 3 · omise: 0

## Review

UNCONFIRMED. Fără verdict pass eligibil.

## Limite

Integritatea fișierelor nu demonstrează corectitudinea științifică. Review AI nu este validare experimentală. Calculele depind de date și ipoteze.

Acțiuni incerte anterioare: 0. Resurse rezervate: {"cloud": 0, "local": 0, "steps": 2, "tool": 1}