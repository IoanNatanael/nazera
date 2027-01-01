# NZ711 — Recuperare teste selected Gemini în fixture privat

Bază exactă: `af696f71131403792c0b3b1c14543fa327318f5f`, tree
`e37faab6a65211dfc135d3e0c4203c7965fafa83`. Modificare exclusiv în runner de
conformance (`tests/run_scoped_budget_guarded.py`) și această notă. Nu schimbă
nicio autoritate, nicio politică, niciun test original.

## Diagnostic reproductibil

NZ703 a raportat 16 erori de setup în două clase selected Gemini:
`SecurityDenied: security_state_reconciliation_required`. Am repetat metoda
pozitivă originală din fiecare clasă (`test_01_actual_quota_bound`,
`test_01_actual_full_turn`) cu același interpreter nonroot, source tree, env privat,
proces separat și audit network/process deny. Am schimbat numai umask.

| umask | Profile | Workspace | studio.sqlite | FixturePin | Cele două metode |
|---|---|---|---|---|---|
| `0022` | `0700` | `0700` | `0644` | HOLD | ERROR 2/2 în `setUp` |
| `0077` | `0700` | `0700` | `0600` | PASS | PASS 2/2 |

Modurile și verdictul FixturePin sunt măsurate direct prin `FreshGemini` pe
fixture-uri noi. În `tests/test_project_mission_gemini_turn.py:51–68`, setup
apelează `FreshGemini`, subclasă a `FreshLocal`. În
`tests/test_project_mission_local_turn.py:32–55`, două directoare private și
lock-uri reale preced SQLite bootstrap și `host.FixturePin`. În
`security_state.py:690–728`, pin-ul execuției sintetice verifică tip, stăpân,
identitate și mod privat (`st_mode & 0o077 == 0`) inclusiv pentru `studio.sqlite`;
la orice problemă returnează exact generic `SecurityDenied`. Baza proaspătă
SQLite sub 0022 are 0644, chiar dacă directorul are 0700. HOLD este corect,
nu trebuie relaxat. Nu este dovadă de source manifest defect sau cross-module
STOP leakage în această reproducere izolată; nu deduc toate cauzele posibile
în suite eterogene. Testele originale calificate anterior documentează chiar
precondițiile `0077`, env-i, nonroot, proces separat, 55s/selector, vezi
`SELECTED-GEMINI-DIRECTOR-TURN.md`, secțiunile Gate B1 și B2.

## Comandă de test offline

```sh
python -I -S -B tests/run_scoped_budget_guarded.py --selected-gemini
```

Extinde explicit runnerul NZ707; enumeră exact cele 8 metode `SelectedGeminiQuotaTests`
și 8 `SelectedGeminiTurnTests`, fiecare în proces nou, env privat Restricted,
umask0077, bounded timeout, root privat nou și cleanup. Modul fără argumente
rămâne cel original scoped/multi-provider. Nu rulează discover general.

Modul selected permite importarea claselor reale `app`, `autonomous_engine` și
`gemini_api` **numai pentru selectorii fixați de test**. Fixture-ul original
instalează stubs pentru servicii fără legătură, registry gol și credential
stub, interzice legacy reserve/settle, creează `LocalServer` prin `__new__` fără
listener. B1 este `QUOTA_BOUND/HOLD_NO_TRANSPORT`; B2 este strict
`_GeminiMemorySocket`, cu răspuns sintetic fix, parser real, calculator și
captură dovezi în fixture-ul privat. Nicio cerere reală, niciun credential, nicio
cheie, nicio plată, nicio inferență sau dispatch operațional. Audit-ul child
refuză socket, urllib.Request, subprocess/fork/exec, native ctypes lookup/call
(după inițializarea definițiilor Python), import real credentials și servicii
interzise, precum și open/SQLite și mutațiile auditate mkdir/remove/rmdir/rename/link/symlink
în afara root-ului.
Nu este un sandbox kernel sau o calificare de producție.

Pentru operațiile POSIX `dir_fd` folosite de capturarea sigură de fișiere,
auditul standard `open` nu transmite fd. Runnerul observă calea descriptorului
Linux `/proc/self/fd`, transmite apelul OS *neschimbat* și aplică guard-ul pe
calea reală, fără mock de rezultat sau de autoritate. Traversarea produsului
poate face real `mkdir` pentru `/tmp` existent (EEXIST), permis strict pentru
acest ancestor fix deja existent, nicidecum pentru alte mutații externe.
Orice audit denial, timeout, skip sau eșec eșuează campania; nu se modifică
rezultatele așteptate. Toate încercările sunt fixture-uri distincte, fără
replay/retry de efect incert în același DB.

Blob-urile originale neschimbate:
`tests/test_selected_gemini_quota.py` = `2967e71c0adb059a6f66228c229427064eb8524c`,
`tests/test_selected_gemini_turn.py` = `7094c0633e0ab116479b182cc75f5a6e44cc3b2e`.

Prima încercare a guard-ului extins a refuzat `mkdir` pentru ancestorul `/tmp`
deja existent, înaintea pregătirii mission. A fost corectat doar harness-ul
(observarea exactă a descriptorului și cazul EEXIST de mai sus); nu s-a
modificat produsul și nu s-a reluat nicio misiune într-un fixture anterior.

## Rezultate finale măsurate

Pe runnerul final, două campanii independente: **16/16 metode selected Gemini
PASS** și **38/38 faze scoped/multi-provider PASS** (regresie NZ707). Zero
skip și audit denial; ambele comenzi exit 0. Toate 16 ID-uri anterior ERROR în
NZ703 sunt acum PASS. Nu este acceptarea suitei Python totale.

B1 confirmă `QUOTA_BOUND/HOLD_NO_TRANSPORT`, EID real în fixture, 1 row/link,
input 1800 + total upper 5896, grant 32768, nicio transport authority.
B2 confirmă `SYNTHETIC_GEMINI_TURN_VERIFIED/PAUSED_NO_FURTHER_DISPATCH`,
calculator 4.0, ledger cu 32768 rezervat și 232 tokeni observați sintetic,
receipt, cleanup și revoked grant. STOP, tamper, răspuns incorect, EID/scope
și UNCERTAIN sunt oracolele originale, nu favorabil simulate în runner.

SHA256 log stdout/stderr final local (nepublicat):
- selected: `3ab312784bf18db0e76d219d80a20fcdca5af0872e12a5e39f5f652371c0e775`
- scoped regression: `dbb5b56ba7ad1a6cba2f07941dffd9d25044c7d5c1f0dfd7109f4a9a9b3983bf`
