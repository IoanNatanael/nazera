# Curba unei instalații hidraulice ipotetice

Utilitar portabil pentru evaluarea **necesarului** de înălțime și putere la arbore, nu pentru alegerea unei pompe. Exemplu artificial: apă între două rezervoare mari, deschise, diferență statică 8 m, conductă interioară 25 mm × 30 m, factor Darcy 0.025, ΣK=5, η=0.65, ρ=998 kg/m³. Nicio măsurătoare fizică.

## Utilizare

Din acest director, Python 3.10+ fără pachete externe:

```sh
python -I -S -B pump_curve.py csv
python -I -S -B pump_curve.py svg > curve-local.svg
python -I -S -B pump_curve.py report > report-local.md
python -I -S -B pump_curve.py csv --diameter .032 --qmax 2 --points 11
python -B test_pump_curve.py
```

Fișierele `curve.csv`, `curve.svg` și `report.md` publicate sunt capturi efective ale stdout cu parametrii impliciți. Redirecționarea este alegerea explicită a utilizatorului, nu o funcție de scriere a scriptului. Ultimul test CLI din campania de mai jos folosește 2 puncte (nu 11).

Sintaxă: un mod exact `csv|svg|report`, urmat de perechi opțiune valoare, fiecare opțiune cel mult o dată. Numere zecimale ASCII fără exponent, max. 32 caractere per argument, punct zecimal. Fără argument de cale, fără opțiuni abreviate, fără configurări ambientale. Cod 0: stdout UTF-8 cu LF; cod 2: stdout gol și mesaj fix pe stderr. Nu există importuri de rețea, subprocess, credențiale sau operații de fișiere ale utilitarului (încărcarea normală a codului și bibliotecii standard de către Python rămâne necesară).

| Opțiune | Unitate | Implicit | Domeniu numeric inclusiv |
|---|---|---:|---|
| --hstatic | m | 8 | 0–1000 |
| --diameter | m | 0.025 | 0.001–5 |
| --length | m | 30 | 0–10000 |
| --friction | Darcy, adimensional | 0.025 | 0–1 |
| --sum-k | adimensional | 5 | 0–1000 |
| --efficiency | fracție, nu % | 0.65 | 0.01–1 |
| --density | kg/m³ | 998 | 900–1100 |
| --qmax | m³/h | 2 | 0–1000 |
| --points | întreg | 5 | 2–101 |

Domeniile sunt limite de calcul, nu intervale garantate fizic. API reutilizabil: `curve(Parameters(...))` întoarce un tuplu de puncte imutabile, fără I/O. Celelalte funcții produc text determinist; rezultatul CLI este limitat la 65536 octeți. Pentru debit maxim zero, graficul configurează o axă de prezentare 0–1, toate punctele fiind la zero debit, fără extrapolare. Legendă/axe separate pentru înălțime și putere la arbore. SVG static fără scripturi, resurse externe sau linkuri.

## Dovezi observate

**GO_PORTABLE_PUMP_ENGINEERING_SYNTHETIC_LINUX_ONLY / MODEL_ASSUMPTIONS_NOT_MEASURED.** 18 teste unitare reale, 17 invocări CLI reale distincte (7 cu succes, 10 refuzuri corecte), 1 preflight de izolare. 3/3 regenerări byte-for-byte; nicio eroare/skip în campania finală. Verificarea independentă a ecuației echivalente și a celor cinci valori literale, inclusiv compararea CSV efectiv, are abatere absolută maximă după serializare H=2.877e-11 m, Ph=3.057e-11 W, Pshaft=4.162e-11 W. Toleranță CSV <1e-9; unit tests rel/abs 1e-12 pentru calculele neformatate. Sensibilitatea 2×3 este verificată independent. La Q=2 m³/h H=10.2849896312 m, Ph=55.9410871032 W, Pshaft=86.063210928 W. La D=.032 și f=.025: H=8.69162028856 m, Pshaft=72.7301414023 W. Acestea sunt comparații ale ipotezelor constante, nu performanțe empirice.

Calificare 2026-12-29: Linux 6.18.64 x86_64, glibc 2.41, Python 3.12.16; UID/GID 1000, umask 0077. Procese distincte, `-I -S -B`, cwd gol read-only, mediul gol exceptând LC_ALL/PWD, bubblewrap namespace user/PID/IPC/UTS fără capabilități, numai runtime/lib și sursa montate read-only, rădăcina read-only; fără home, workspace, etc, proc în namespace. Filtrul seccomp BPF extern refuză socket, conectare, send/recv, io_uring, fork/clone, ptrace, mount/setns și acces prin handle. Preflight inert a verificat NO_NEW_PRIVS=1, SECCOMP=2, AF_UNIX socket EPERM, montări read-only și UID/GID. Nicio încercare de conexiune, niciun provider/model; nu se pretinde network namespace separat, calificare nativă sau securitate împotriva codului arbitrar. Timeout 5 s/proces, plafon 180 s/campanie, durată efectivă 0.864283 s; source inode/mode/mtime/ctime/size/hash și cwd gol identice înainte și după fiecare invocare. Capturile sunt realizate exclusiv de harness extern. Nicio scriere din codul evaluat.

Test runner: `python -I -S -B -c "import sys,runpy; sys.path.insert(0,'/source'); runpy.run_path('/source/test_pump_curve.py',run_name='__main__')"` în mediul izolat. CLI efectiv: `python -I -S -B /source/pump_curve.py` urmat exact de argumentele din tabel. `/source` este un mount artificial al harnessului. Jurnalele brute au fost capturate separat; aici sunt redate valorile exacte, ieșirile de test și digesturile. SHA-256 al jurnalului JSONL complet: `2d83e7c1aff41f9d56b8544278426910206f0439c3e229f573c7a957bfc9c054`; al mediului: `0e1107673430d2b212a21ca436e7701e2fb805b0b61af6e07f42356118695b6e`; sumar: `85af184992838e1a9d97e858c375142309997b654b1d88ee1827e0916cecd79f`; BPF: `a81597055186363ebe6e491f7ace9ad3e0bcd9cad56eb9d33ffef53d70aeccc9`.

### Octeții calificați (SHA-256)

| Fișier | Octeți | SHA-256 |
|---|---:|---|
| pump_curve.py | 11047 | `cca14c9f0e9d1ff2329eca117478fdb4958adacd6cc5a5f9119a73861c0de742` |
| test_pump_curve.py | 8207 | `149edf93316604571757f68fefccf0762f5aab9d3f664c287ded20af9f0294f3` |
| curve.csv | 446 | `8c6ee101773be01f6442927eeec1761c8de50d892086b807392bad5017bc1e3f` |
| curve.svg | 4549 | `7c6c16c7626d28f92316d3b440e84bc4d7713f95a22dd3c095da2e25077c0df4` |
| report.md | 3856 | `99b3f532116b982f460d507b5fb1c366d58d385404e22f543e2cd9dda505d8ad` |

### Invocări observate

Celula E desemnează SHA-256 pentru flux gol: `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`. R desemnează stderr exact `REFUSED: invalid arguments\n` (27 octeți), SHA-256 `9a11a9e0e79a1142e21520403fecfbcee0ac2f23caa1f68f72016f0e57d9af9b`.

| Invocare | Argumente după script | Exit | stdout B / SHA-256 | stderr B / SHA-256 | s |
|---|---|---:|---|---|---:|
| preflight | `preflight` | 0 | 44 / `87a977d0858eeea9773c6a51bd75b202f926c577181763eed74dbce591b25a80` | 0 / E | 0.092328 |
| unit | `unit` | 0 | 0 / E | 1655 / `59c8fc6761257979661500f2e75cec7f3673711e2855d8e97f6c7d6cbdd49bf7` | 0.082270 |
| csv_generate | `csv` | 0 | 446 / `8c6ee101773be01f6442927eeec1761c8de50d892086b807392bad5017bc1e3f` | 0 / E | 0.034648 |
| csv_regenerate | `csv` | 0 | 446 / `8c6ee101773be01f6442927eeec1761c8de50d892086b807392bad5017bc1e3f` | 0 / E | 0.028914 |
| svg_generate | `svg` | 0 | 4549 / `7c6c16c7626d28f92316d3b440e84bc4d7713f95a22dd3c095da2e25077c0df4` | 0 / E | 0.041812 |
| svg_regenerate | `svg` | 0 | 4549 / `7c6c16c7626d28f92316d3b440e84bc4d7713f95a22dd3c095da2e25077c0df4` | 0 / E | 0.035887 |
| report_generate | `report` | 0 | 3856 / `99b3f532116b982f460d507b5fb1c366d58d385404e22f543e2cd9dda505d8ad` | 0 / E | 0.040011 |
| report_regenerate | `report` | 0 | 3856 / `99b3f532116b982f460d507b5fb1c366d58d385404e22f543e2cd9dda505d8ad` | 0 / E | 0.034719 |
| refuse_01 | `(niciun argument)` | 2 | 0 / E | 27 / R | 0.034750 |
| refuse_02 | `csv --qmax NaN` | 2 | 0 / E | 27 / R | 0.077094 |
| refuse_03 | `svg --diameter 0` | 2 | 0 / E | 27 / R | 0.080333 |
| refuse_04 | `report --efficiency Inf` | 2 | 0 / E | 27 / R | 0.031812 |
| refuse_05 | `csv --qmax 1 --qmax 2` | 2 | 0 / E | 27 / R | 0.035916 |
| refuse_06 | `csv --unknown 1` | 2 | 0 / E | 27 / R | 0.033436 |
| refuse_07 | `csv /source/pump_curve.py` | 2 | 0 / E | 27 / R | 0.029108 |
| refuse_08 | `csv --points 102` | 2 | 0 / E | 27 / R | 0.032549 |
| refuse_09 | `csv --length -1` | 2 | 0 / E | 27 / R | 0.036201 |
| refuse_10 | `report --sum-k -1` | 2 | 0 / E | 27 / R | 0.032585 |
| custom | `csv --diameter .032 --qmax 2 --points 2` | 0 | 179 / `6f0d1fb26c4acee41a6529bad27c543f89e5d506e8a0c2f3ebcaa4a7499e46b4` | 0 / E | 0.032117 |

Preflight stdout exact: `NONROOT READONLY SECCOMP2 NNP1 SOCKET_EPERM\n`.

stderr brut al testelor (1655 B):

```text
test_cli_exact_parameters (__main__.PumpCurveTests.test_cli_exact_parameters) ... ok
test_cli_refusals (__main__.PumpCurveTests.test_cli_refusals) ... ok
test_csv_schema_and_numbers (__main__.PumpCurveTests.test_csv_schema_and_numbers) ... ok
test_density_only_changes_power (__main__.PumpCurveTests.test_density_only_changes_power) ... ok
test_efficiency_only_changes_shaft (__main__.PumpCurveTests.test_efficiency_only_changes_shaft) ... ok
test_independent_closed_form (__main__.PumpCurveTests.test_independent_closed_form) ... ok
test_invalid_finite_ranges (__main__.PumpCurveTests.test_invalid_finite_ranges) ... ok
test_literal_five_points (__main__.PumpCurveTests.test_literal_five_points) ... ok
test_monotonic_loss_and_power (__main__.PumpCurveTests.test_monotonic_loss_and_power) ... ok
test_nan_inf_bool_and_wrong_type (__main__.PumpCurveTests.test_nan_inf_bool_and_wrong_type) ... ok
test_output_bound_and_degenerate_plot (__main__.PumpCurveTests.test_output_bound_and_degenerate_plot) ... ok
test_points_bounds (__main__.PumpCurveTests.test_points_bounds) ... ok
test_quadratic_losses (__main__.PumpCurveTests.test_quadratic_losses) ... ok
test_report_and_sensitivity (__main__.PumpCurveTests.test_report_and_sensitivity) ... ok
test_six_sensitivity_cases (__main__.PumpCurveTests.test_six_sensitivity_cases) ... ok
test_svg_safe_geometry_and_axes (__main__.PumpCurveTests.test_svg_safe_geometry_and_axes) ... ok
test_zero_flow (__main__.PumpCurveTests.test_zero_flow) ... ok
test_zero_losses (__main__.PumpCurveTests.test_zero_losses) ... ok

----------------------------------------------------------------------
Ran 18 tests in 0.005s

OK
```

## Limite

Vezi raportul generat și sursele USBR/DOE verificate. Nu există curba H-Q a unui produs, NPSH, transienți, consum la debit închis, temperatură, control, randament motor sau dimensionare electrică evaluate. Nu există validare pe Windows, pe echipament ori într-o aplicație autonomă. Pentru orice alegere tehnică reală sunt necesare datele producătorului și măsurători adecvate.
