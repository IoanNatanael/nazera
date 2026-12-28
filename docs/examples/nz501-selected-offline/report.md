# Demo ISA · recuperare după eroare

## Obiectiv

DEMO offline: calculează densitatea ISA la 0, 1000 și 2000 m; demonstrează recuperarea după o operație numerică invalidă. Nu sunt date măsurate.

## Concluzie propusă

Scenariile ISA au fost calculate fără a presupune viteze de vânt. Consultă wind.csv; nu sunt măsurători și nu demonstrează fezabilitatea.

## Dovezi cu hash verificat

- d2f3f08cdf21498d9074caa87b95873d · isa · instrument determinist

  - steps/d2f3f08cdf21498d9074caa87b95873d/action.json · SHA-256 efb492c1046f44fc2fec5ecff2cadca4b4a4739367f868d60810e67ccbba1db6

  - steps/d2f3f08cdf21498d9074caa87b95873d/parameters.json · SHA-256 f864d1c5d3eca997f8ed5349a7dc14ca4ae561fe9fbe9729f247c91e58832ae9

  - steps/d2f3f08cdf21498d9074caa87b95873d/result.txt · SHA-256 6653a93eaf51a5b04fb3302120a473e03427d2f08a12cb0c1069ff8965816feb

  - steps/d2f3f08cdf21498d9074caa87b95873d/wind.csv · SHA-256 37ac223d07192b46c1ae6256eec9eb85da1c69171f2113e689e5d0ba0a8aab15

## Sinteză ISA — MODEL_ASSUMPTIONS_NOT_MEASURED

Altitudine geopotențială ISA (nu AGL). Consistență cu același model determinist, nu verificare independentă, măsurători sau performanță reală. Putere eoliană brută în kW, fără pierderi sau randament suplimentar presupus.

Evidență d2f3f08cdf21498d9074caa87b95873d · MODEL_ASSUMPTIONS_NOT_MEASURED

parameters.json · SHA-256 f864d1c5d3eca997f8ed5349a7dc14ca4ae561fe9fbe9729f247c91e58832ae9

wind.csv · SHA-256 37ac223d07192b46c1ae6256eec9eb85da1c69171f2113e689e5d0ba0a8aab15

ISA_ONLY — vânt, arie, Cp și putere lipsă; numai atmosferă standard.

| Altitudine (m) | T (K) | Presiune (Pa) | Densitate (kg/m³) | Vânt (m/s) | Putere brută (kW) |
|---:|---:|---:|---:|---:|---:|
| 0 | 288.15 | 101325.0 | 1.225000018124288 | lipsă | lipsă |
| 1000 | 281.65 | 89874.56291621955 | 1.1116425003060326 | lipsă | lipsă |
| 2000 | 275.15 | 79495.20193405099 | 1.0064900974626037 | lipsă | lipsă |

Rânduri totale: 3 · afișate: 3 · omise: 0

## Review

UNCONFIRMED. Fără verdict pass eligibil.

## Limite

Integritatea fișierelor nu demonstrează corectitudinea științifică. Review AI nu este validare experimentală. Calculele depind de date și ipoteze.

Acțiuni incerte anterioare: 0. Resurse rezervate: {"cloud": 0, "local": 0, "steps": 3, "tool": 2}