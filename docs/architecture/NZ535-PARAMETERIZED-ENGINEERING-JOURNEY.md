# NZ535 — Calcul ingineresc parametrizat în conversația selectată

**GO_DESIGN_SCOPED / HOLD_NOT_IMPLEMENTED.** Primul traseu util cu parametri aleși explicit de operator: necesarul hidraulic al unei instalații ipotetice, nu ISA cu alte valori, nu o altă aplicație de sine stătătoare și nu agent generativ. Un capability fix, două seturi distincte, același calculator real. Numai date sintetice, CPU local, 0 modele, 0 rețea, fără START. Sursa este calificată portabil pe Linux, nu în acest traseu. Toate etapele de implementare și testare de mai jos: PLANNED NOT_RUN. Learning OFF / Restricted / Free-only / Decision2 OFF.

## 1. De ce nu este deja disponibil

Baza exactă de citire: `b7d796eb8b61546f6b78f204f747afad34155c44`; pini sursă în §7. Nu se modifică nimic în afară de acest document.

1. `autonomous_ready.fixture_goal/fixture_checkpoint` (47–84) alege text literal ISA, SOFTWARE, RESEARCH sau aritmetică model; fallback-ul vechi este ISA. `project_goal_preflight.preview` (257–277) citește două ori draftul selectat și întoarce tipuri DATA_ONLY, niciodată parametri executabili sau grant. GET-ul aferent (74–95) verifică exact pair/category înainte de owner/IO. Handoff-ul verifică literal hash-ul textului (247–264), _selected, _file și prepare_ready (334–349,393–475) scriu/recitesc numai acea literală. Schema handoff claim_fields, selected, payloads, association (106–163) reconstruiește checkpointul și fișierul de aceeași lungime/literală. Nu poate accepta alt draft prin simpla editare a UI-ului.
2. ISA selectat (ex.schema 129–153,164–238,289–327) are picătura 1/0, altitudini fixe, dependență de dovadă și hash-uri fixe ISA, trei receipt-uri. Nu permite nici parametri arbitrar diferiți, nici o reetichetare hidraulică. SOFTWARE/RESEARCH folosesc exact recipe, sursă, inventar/size/SHA prestabilit, două evenimente la claim și șapte la cutoff; nu se pot transforma într-un publisher arbitrar.
3. `calculate` din autonomous_tools 183–210 & 446–448 e AST numeric sigur dar o singură expresie și etichetă de unitate *neverificată*, fără tabel/grafic/raport parametrizat. `isa` 449–450 este altă fizică, iar demo `ae.validate` 599–685 permite doar calculate/isa/finish/stop în vechea politică. Nu extindem calculate la fișiere sau ecuații introduse ca text. `engineering_suite` are exercițiul E02, dar este benchmark cu prompt/referință, nu capability de execuție pentru proiect.
4. Există contract numeric bun în engineering_specs 6–40 (șabloane cu unități/range, normalize, uneori completează default); **nu există model pump**. Catalogul conține CAD, mesh, bară FEM, RC, ODE, volum și difuzie. `engineering_execution.validate/run/_run_impl` (27–31,142–203) folosește simulate, native registry, discover, Runner, scratch și publicare nativă. `engineering_runtime.Runner.call` (187–206) cere Windows + native grant + argv fix; Restricted refuză înainte de lansare. Adăugarea unui element în MODELS sau a unei comenzi Python în Runner ar lărgi o autoritate nativă și nu rezolvă izolarea existentă. **Nu folosim simulate/lab, engineering_models, subprocess, shell sau code generation.** Reutilizăm ideea numerică exactă, nu calea nativă.
5. CAPABILITIES / POLICY.identity din SecurityControl 26–46,136–155 nu includ noua acțiune. Schemă de grante, reserve, lease și receipt e reutilizabilă numai prin identitate distinctă, owner înainte de bootstrap, exact policy/phase/current checks, ca SOFTWARE/RESEARCH. Nu accepți capability necunoscut sub identitatea precedentă. Fără nouă BD, nou engine, reanchor sau mutarea unui profil existent.

## 2. Un singur tip de obiectiv și o singură capabilitate

Propun `PROJECT_MISSION_PUMP_DEMAND_V1`, capability `pump_publish_v1`, recipe `PUMP_SYSTEM_DEMAND_V1`. EXACT LOCAL numeric, nu user instructions, nu modele, nu API extern. `mode=demo`, director local inert, local_model fixture-inert, engineering_models=[], routes=[], cloud_confirmed/public_network/lab/require_review false. Mission limits (4,0,0,1,180), one action / calls0 / tokens0 / 180s; op 1..5s, TTL≤5s, acțiunea unică de calcul+publicare, cap 6 fișiere, 16384 B fiecare, 65536 B total. Nu se acceptă un al doilea tool/finish/delegate. Model fizic asumat, nu validat pe instalație.

### 2.1 Contract numeric, canonical bytes și draft

Reutilizăm RANGES NZ533 9–13, _check 40–50, dar limităm punctele **2–21** în primul scope pentru rezultat mic. Amplitudinea numerică nu certifică plauzibilitate fizică. UI arată unitățile normale, wire este exact JSON cu întregi scalați (fără ambiguitate zecimală sau alias float/bool). `input_limits[key]=[min,max,scale]` în descriptor. SI/valoarea în Parameters = integer / scale, points rămâne int. Eșantion zero acceptat matematic, nu afirmație de consum real la debit zero.

| Etichetă UI | Câmp exact wire | Domeniu inclusiv (wire) | Conversie |
|---|---|---:|---|
| Diferență de nivel Hstatic (m) | hstatic_mm | 0..1000000 | /1000 m |
| Diametru interior D (m) | diameter_um | 1000..5000000 | /1000000 m |
| Lungime L (m) | length_mm | 0..10000000 | /1000 m |
| Factor Darcy f (1) | friction_ppm | 0..1000000 | /1000000 |
| Pierderi locale ΣK (1) | sum_k_milli | 0..1000000 | /1000 |
| Randament pompă η (fracție) | efficiency_ppm | 10000..1000000 | /1000000 |
| Densitate ρ (kg/m³) | density_g_m3 | 900000..1100000 | /1000 kg/m³ |
| Debit maxim Q (m³/h) | qmax_l_h | 0..1000000 | /1000 m³/h |
| Puncte | points | 2..21 | int |

Toate **nouă** obligatorii; fără default server, extra, unități text, expresie, path, model, input file, URL, text liber sau instrucțiune. UI poate completa valorile exemplului doar la click, confirmate vizibil. Conversie zecimală lexicală cu cifre ASCII, precizie maximă din scale, fără rotunjire; respinge exponent, minus, NaN, Inf, gol, virgulă/whitespace/Unicode ambiguu și overflow (un mesaj clar pentru utilizator). Server: cap UTF8 ASCII 512 B pentru goal, cap body 2048 B, parse object_pairs_hook duplicate deny, parse_constant deny, int token bounded (max 8 cifre), refuz float/bool/null/string/list/extra și întreg negativ, require type exact; canonical serialize sorted keys, separators compact, ensure_ascii=True, allow_nan=False; byte equality la boundary, respinge -0, alternative whitespace/ordini/escape. Valori în domeniu înainte de orice owner/root/DB. Nu accepta parser tolerant care completează lipsuri.

Draft **este** textul strict `PUMP_SYSTEM_DEMAND_V1` + LF + JSON canonic al celor nouă întregi (fără LF final), nu prompt natural sau serializare de obiect JS din request. Autoritatea înscrie o dată inputul în draft-ul existent prin actual Store.save_draft (CAS) după explicită salvare; nu append message, nu create alt store. Cu root preaprobat, folosește create_project/create_conversation actual; pentru test două profiluri noi cu p/c/MID distincte și peer-uri sintetice. Se refuză suprascrierea unui draft non-pump/neconfirmat; în v1 pornim de la chat gol sau draft pump exact confirmat, fără istoric modificat. Verifică perechea înainte de root, read actual draft/revision (goal._read) după commit pozitiv, generația/session. CAS lost = incert, manual GET original target numai; nu resalva automat. Actual goal._current/_read rămân baza owner/pin/session/P; _template ENGINEERING rămâne DATA_ONLY, nu permit.

Exemplul A (exact bytes JSON ASCII):
```json
{"density_g_m3":998000,"diameter_um":25000,"efficiency_ppm":650000,"friction_ppm":25000,"hstatic_mm":8000,"length_mm":30000,"points":5,"qmax_l_h":2000,"sum_k_milli":5000}
```
Setul B: aceeași reprezentare, numai diameter_um=32000. SHA256 pentru JSON A/B, fără LF: `f913a662f01fc8779402e00e2422ab257ae76a28beb86dc268fac7c1bc7a58a7` / `30acf9684fd5230267c0bf497f315872f47e0c004b0127fb30c7bb0abee27bb7`. Pentru draft complet (prefix + LF + JSON, fără LF final): A `ae9392d4bf825cbac3c6f0534c99df5850315f3984791890290f6046061dbec6`, B `7fd5804854d381f142dc743430b372b3de308c12caf2596686c753515e4282b4`. Digesturi documentare compute pe literale, nu măsurători ale execuției. Nu sunt whitelist de seturi: validarea se bazează pe schema și aprobarea exactă per selecție, nu pe potrivire cu A/B.

### 2.2 Identitate policy exact propusă

Canonical descriptor (ASCII compact sorted keys, fără LF final, fără substituții, hash SHA256 `58e9a67b31db24efd6a77b1bdcdc72403b031baa2790fd75d623967bf848b79a`, 922 B). Câmpurile input_limits includ și scale; source hash fixează interpretarea:

```json
{"argument_bytes":2048,"artifact_limits":[6,16384,65536],"capabilities":["pump_publish_v1"],"classes":["LOCAL"],"cloud_data":[],"external":[],"goal_bytes":512,"goal_prefix":"PUMP_SYSTEM_DEMAND_V1\n","input_encoding":"SCALED_INTEGER_CANONICAL_JSON_V1","input_limits":{"density_g_m3":[900000,1100000,1000],"diameter_um":[1000,5000000,1000000],"efficiency_ppm":[10000,1000000,1000000],"friction_ppm":[0,1000000,1000000],"hstatic_mm":[0,1000000,1000],"length_mm":[0,10000000,1000],"points":[2,21,1],"qmax_l_h":[0,1000000,1000],"sum_k_milli":[0,1000000,1000]},"limits":[1,0,0,180],"metadata_policy":"PROJECT_MISSION_PUMP_DEMAND_V1","mission_limits":[4,0,0,1,180],"model_calls":[],"operation_limits":[5,0,5],"recipe":"PUMP_SYSTEM_DEMAND_V1","references":0,"routes":[],"scope":"P_RESTRICTED_SYNTHETIC","tool_sha256":"cca14c9f0e9d1ff2329eca117478fdb4958adacd6cc5a5f9119a73861c0de742","version":"execution/pump-demand-fixture/1.0"}
```

Acest hash este **propunere documentară** verificabilă independent înainte de implementare; nu se pune sub POLICY.identity vechi. Legacy `a164bafd949c42a2ae158f144c63dab18b6084456ddd611f1606cd949e7f7225`, SOFTWARE `6fb1e1ec044e1e1bab630d3709d691fb5c890e6cc0ad2deebc9ada649ff36aa9`, RESEARCH `e6037041f36e03b1d1656de3949fc7d7cccaafdeefadf97914ade11e45aab570` rămân bit-exact. No generic policy factory, no arbitrary SQL/DDL callback, no legacy override. Grant/requests valid only for exact new registered pin, domain, run/pair and canonical typed args; legacy negative even if caller supplies capability + correct hash without owner.

## 3. Traseul backend minimal, aceeași bază, aceleași primitive

### A. Identitate și prepared goal (prima implementare, fără dispatch)

Pe profil proaspăt POSIX nonroot, inode exclusiv gol, file/parent/held locks, owner independent observat înainte de primul SQL. Reuse A0 SOFTWARE/RESEARCH contract (security_state bootstrap_* / _*_catalog / _*_current; actual SecurityControl.in_transaction(install=True)), nou pin policy registered sticky înainte de consume, exact CLASSIC catalogue incl result_binding și control identity, zero mission/grant/activity/exec, scalar anchor-before-commit+same-pin readback. Mode1 → 2 numai explicit independent EnableApproval, host.enable_project_metadata + project_native_transaction_owner.enable_fixture, același SCHEMA, mh.DDL, ex.DDL, ex.FULL, fără coloane noi și aceeași ledger_v1; domain metadata nou `NAZERA/project-mission-pump-demand/1\n` + canonical policy identity. P metadate secvențiale actual create_project/create_conversation/save_draft în aceeași studio.sqlite, allowed root slot, independent verifier/exclusions. Schema nu este modificată; nu preaproba un caller path sau root live. Sticky denial pe pin chiar fără marker, ambient/default/aliases/C/D/legacy/other policies, engine.create/db/workspace/start/list, experience/admission, app serve/raw pairing/prior routes; latch-first STOP neschimbat. Nu adopta pin vechi. A0 failure toxic: pin.poison, fără repair/replay.

**Corecția parametrizării, nu un obiectiv arbitrar:** nou tip exact _PumpBinding și typed approval care conține Params canonical+draft digest, policy/tool pins, selected p/c/revision/generation/session, owner, root identity/exclusion, MID, expiry/consent. Independent GoalBinding/goal approval selectat ENGINEERING, actual _read confirmă canonical goal egal cu input approval. În `hand._common/_approval/_claim/_selected/_file/prepare_ready` și `mh.claim_fields/selected/payloads/association/state`, adaugă nou branch **numai** la acest pin/site, fără fallback; păstrează vechile repr/bytes/fixed goals. Reuse `ready.checkpoint` cu literalul **din schema validată** și title fix „Inginerie · necesar hidraulic sintetic”, nu din text liber. Parametri informaționali în goal canonical; `ready.fixture_checkpoint` pentru noua politică cere explicit typed data (lipsă/necunoscut = refuz; nu ISA), alte apeluri intacte.

Durabilitatea fără DDL nou: deja claim row are draft_sha256, selected revision/pin/consent; association are checkpoint_sha256 + file hash/bytes + inode; checkpoint păstrează goal exact canonic. La claim-only handoff înainte de fișier, schema validează draftul exact din SELECT composite+revision în aceeași tranzacție, digestul și prefixul; nu citesc root înainte de composite. La payload/association pozitiv, reconstruiește ready din checkpoint.goal parse strict și c.draft_sha256, verifică m.id, bytes și event literal. La orice writer/reader ulterior cere current exact draft; nu accepta istoric schimbat în acest prim scope. `_file` pentru nou policy rederive expected bytes doar din typed approved input/draft-anchored goal (exclude orice caller content, niciodată lua ca adevăr fișierul citit) și verifică exact file inode, byte/hash. Claim consent digest separă policy/source/input sha și session hash față de vechiul claim digest; store actual claim row și check independent approval. Nu introduce input prin câmpuri neancorate. `prepare_ready` păstrează ordinea claim one-use → exclusive mission.md/fsync → atomic checkpoint/created/association → positive scoped readback. Niciun efect de calcul la pregătire. A test poate observa două READY (fresh fixtures A/B), zero grant/execution, toate celelalte căi deny. Nu se reutilizează acestea pentru execuția următoarei misiuni.

### B. Claim + o singură execuție deterministă + cutoff (următoarea implementare)

Cel mai scurt traseu util: modelul NZ526 full publication, nu o nouă mașină de stări. **Nu adăuga un API claim-only pentru PUMP** care ulterior poate fi adoptat: noul PumpClaimApproval obligatoriu conține hashul aprobat PumpRunApproval înainte de consume, separat goal/handoff/bootstrap owners și independent run/claim owners. Run owner issues explicit one-use consent bound recipe/tool SHA/input canonical/goal digest, selected p,c,MID, original ReadPermit, association, pin/locks/workspace/session, ready pair + raw anchor hash, expiry, unconsumed claim+run handles. Digests au domeniu PUMP; nu se deduc din marker sau parametri. Preflight cross-mode/foreign pair înainte de owner IO. Dacă este necesară calificarea între READY și dispatch, test STOP la efectul real claim cu fixture nou; apoi dispose, nu relua. Fiecare pozitiv ulterior pornește din A0 proaspăt, cară același MID în B fără recreare de misiune.

Actual `_claim_selected` + `host.selected_claim` + `ae._claim_body` ca A1 SOFTWARE/RESEARCH, `SecurityControl.register_grant + acquire_activity` (nu _insert_grant direct). Durable ex.ExecutionClaim (șase câmpuri existente) binds canonical hash approval+run consent incl input/source/association; exact policy, 1 grant, 1 slot, 2 events, 0 exec. `_PUMP_PENDING` separat only during one wrapper, _RUN_SPENT + _SPENT și volatile claim proof, fără adoption/replay. După claim pozitiv ancorat, active `PumpRun` exact type în _RUNS; reuse _run_current/_run_root/_run_connect/_phase_writer/_reader/_capture*. No run_loop/thread/decide model, no new coordinator. Exact acțiunea reconstructibilă din pinned goal (nu model, nu raw browser):
```text
kind = pump_publish_v1
reason = Fixed parameterized hydraulic demand calculation
args = {recipe: PUMP_SYSTEM_DEMAND_V1, parameters: <canonical typed nine integers>, goal_sha256: <approved draft digest>}
evidence = []
route = None
fingerprint = sha256(ready.dump({kind,args,evidence:[]}))
```
Acțiunea se validează complet înainte de lease; la schema.phase reconstruction derivă același canon din durabil m.goal/claim, nu din rezultat sau mutable _RUNS. ExecutionRequest LOCAL dest="" refs=() calls=0 tokens=0 exact seconds≤5; fingerprint și binding existente includ args și seconds. Journal action_summary actual omite args necunoscute dar păstrează fingerprint/omitted_args; nu extinde journal global. Numeric params în goal și verification.json, journal capture exact serialized summary, nu minciună că action.json conține toți parametrii. `cle_budget.record_action` 255–262 nu emite pentru acest kind; nu purta experimentul în CLE/training.

Faze exact patru, folosind **aceleași** writer+anchor primitive și același catalog. Ordinea (PLANNED):
| Component | State înainte→după | Efect și delta |
|---|---|---|
| pump_claim | ready→claimed | actual grant/slot/started + append-only execution_claim, 2 events, 0 exec |
| pump_decision | claimed→decision | ae.begin_decision; 3 events, step1, zero execution/model |
| pump_action | decision→action | ae.validate exact PumpRun/action, ae.begin_action usage={}; events decision_accepted/action_started = 5, tool1 |
| pump_dispatch | action→tool | at.execute → ae.admit_action → authority.request → SC.reserve(ttl=5), dispatch, bind_autonomous_action, one EID; păstrează 5 events; un joined writer înainte de calcul |
| pump_close | tool→closed | verified capture → ae.finish_action → SC.finalize/seal → paused event + revoke + release, atomic, 7 events, one succeeded EID |

`HostConnection._fixture_guard` trebuie să permită numai DML precedentul research: update payload, events insert except dispatch, execution insert/dispatch updates state, deadline,result_binding; close state, cleanup,observed_calls,observed_tokens,result_binding + grant.revoked + execution_activity delete. Nu grant/SQLite writes din producer, niciun DML of other scope. _fixture_commit verifică project/peer byte parity, immutable claim/association/execution_claim, old/new phase exact, event prefix, original row invariants și ledger delta numai claim/dispatch/close. Same anchor-before-commit+positive post-readback. Preserve policy-specific old behavior. Model/bootstrap/source identity guards before _policy; _tx/register_grant/_check/reserve/dispatch/check_running/finalize/seal/result_receipt au exact binding & phase scope; niciun `POLICY.capabilities` global addition. Count source data_class LOCAL, actual no transport/model/effect binding/quota (NULL), no tool_sink since existing pure publication lanes have no extra external effect; **one charged dispatch is the sole effect authorization**. active.scope + recheck exact same current EID/AID, expiry, owner, no effect/model/transport flags before, between generation and every file write, and after. Additional I/O means no additional effects/native calls, not denial of necessary anchored readbacks. No widening route/native/generic write authorization.

### B.1 Producător și inventar dinamic real

Promovează o singură dată **bytes identici** ai fișierului NZ533 în modulul stabil repository-owned `pump_curve.py` (Git blob 8441b6588a65e7168dc294683cba2d1655fc98ad, 11047 B, SHA256 cca14c9f0e9d1ff2329eca117478fdb4958adacd6cc5a5f9119a73861c0de742). Acel exemplar istoric din docs rămâne neschimbat/read-only, nu întreții două implementări; root module identic testat este singurul runtime import. Motiv: path-ul exemplului include director cu hyphen, CLI/main nu este runtime API, iar încărcarea arbitrară de cod din dosarul de proiect e interzisă. Nu duplica formule, nu modifica `main`, nu importa fișiere din proiect, nu eval/exec/compile din request, nu CLI/subprocess. Pin both source copy and tool origin/read-only module path before first import, exact loader trusted import scope no sys.path/current-directory shadow or stale sys.modules; verify source inode/hash and known callables before/after. Dacă nu se poate pin încărcarea/dep, HOLD. Alege modulul prin literal de cod, nu din request.

`pump_delivery_fixture` (nume propus) wrapper narrow cu one-shot producer_started înaintea funcției; actual Parameters convertit din integers după _check, apel actual `curve` pentru puncte, `csv_text, svg_text, report_text` fiecare o dată asupra aceluiași obiect imutabil (aceste funcții apelează intern curve/sensitivity; nu pretindem un singur call matematic intern, **o singură acțiune**). Exact source output bytes UTF-8 LF, fără copy din exemple. Recompute independent *closed form* ca verificator pur al fiecărei valori, nu ca generator substitut. Validează CSV actual schema exact q_m3_h, velocity_m_s, friction_head_m, minor_head_m, head_m, hydraulic_w, shaft_w, număr puncte/order/endpoints, finite nonbool; verifică H/Ph/Pshaft la fiecare rând și 6 sensitivity rows actuale din raport pentru același Qmax, separate assumptions. Raport conține input exact afișat, limitări și numai URL-urile tehnice fixe din sursă ca text, fără fetch. SVG static verificat structural și numeric (două polyline, 2×points circles, coord. fiecărui punct conform scale CSV în toleranță de rotunjire 0.001px, title labels/units, exact namespace, whitelist explicit tag/attribute/value/size; fără event/href/foreignObject/script/CSS/url/DOCTYPE/PI/entity injection). Verificare înainte de a scrie output files.

6 fișiere fixe în `steps/<AID>/`: action.json (journal summary, rol action), curve.csv, curve.svg, report.md, verification.json, result.txt (restul rol evidence). Nu mai adăuga parameters.json; canonical input cu unități și SHA în verification.json. Result.txt și summary literale scurte „Pump system demand verified using assumed parameters; not measured”; report.md rămâne evidence, m.report=None. Manifest verificare canonic strict JSON UTF8: schema/recipe/tool_sha256, goal/input_sha256, toți nouă întregi canonici, fixed units/scales/g=9.81, points, max numeric deltas și tolerance, last H/Ph/Pshaft, trei file lengths+SHA din bytes generate, status MODEL_ASSUMPTIONS_NOT_MEASURED, measured=false, operational_authority=false. Fără timestamp/scope IDs/absolute paths/consent în fișiere portabile; receipt binding intern păstrează identitățile. Nu auto-hash verification.json în sine (circularitate); ledger seal acoperă inclusiv verification.json, action.json și result.txt. Strict numeric format/UTF8, aggregate bounds înainte de publicare. Dacă depășește cap, HOLD după claim, fără trunchiere sau rollback optimist. 

**Punct critic dinamic:** state validators SOFTWARE/RESEARCH au expected FILES prestabilite; PUMP nu poate copia acele hash-uri și nici valida un receipt doar din hash-uri declarate de producător. Reuse actual `safe.capture_result` exclusive folder + bind_result_execution; action.json exact summary before dispatch ca precedentul; celelalte cinci numai exact bundle din run owner rechecked după dispatch și independent oracle. `_capture_write` match exact bytes per name+phase și recheck authority; write_snapshot exclusive, fsync descriptors/directories; capture.rows verify inventory/inodes/hash. Rulează oracle pe actual snapshots read-back, compară byte-for-byte cu bundle în RAM, verifică fixed six. Fixează **o singură** immutable PumpResultWitness pe registered pin, din actual capture (input/tool hash, EID/AID, folder/steps identities, exact sorted entries+record digest, verification hash); independent verifier confirmă witness în pre-close run, nu caller/DB reconstruiește witness. Existent run.report_pin rămâne actual buffer; witness leagă aceleași date pentru closed state/readback și read independent ulterior, fără păstrarea autorității _RUNS. New schema.state reconstruiește ready, action/journal, exact rows și record din metadata/ledger; în close verifică toate receipt entries și record digest față de frozen per-run witness, **nu** hash assets generic. Nu face calcule pump sau file I/O în SQL state validator, nicio rerulare a producerului pentru verificare. Witness e volatile, nu a doua bază, și **nu** înlocuiește receipt ancorat; dacă se pierde (restart), HOLD, nu reconstruire din ledger. Pre-close pinned source/owner/draft/grant/lease/STOP și post-close actual verified_record/readback obligatorii. Success only exact state: paused reason fixed, 1step/1tool/local0/cloud0, 7 events, 1 EID succeeded/cleanup1/observed0/0, slot released, grant revoked, uncertainty empty, role evidence, no further execution. Return PUMP_ARTIFACTS_VERIFIED/PAUSED_NO_FURTHER_DISPATCH, operational_authority=false. 

### B.2 C — citirea istorică independentă (poate urma în aceeași etapă dacă bounded)

Reuse _HistoricalResearch approach, nu _RUNS sau spent execution permit: exact typed PumpArtifactReadPermit/Owner separately issued postclosed, original hand.ReadPermit, pin, p/c/MID, exact current draft/revision+goal/params/tool identity, terminal pair/raw anchor, execution_claim digest, original volatile result witness, record digest, EID/AID/steps identity, expiry/read ID/session și source inode/pin. Before owner/DB/root reject foreign pair, arbitrary name or traversal. _HistoricalPump only in transient _HISTORICAL_PUMP, not executable, no resume/restart. query_only SC.result_receipt only in read scope after checked closed state. actual `at.verified_record`, `evidence_rows`, `ae._download_records(m,exact path,control,_run=scope)` returns bytes of selected receipt from same file/inode; all six sealed files, witness/verification/inventory check **even nondownloaded artifact**, parse verification + numeric tables and structural SVG read-only without producer rerun. No extra DB write. Positive reader exit, actual checked_bytes/permitted with known synthetic session/read/consent secrets; recheck all six/source/draft/owner/anchor/STOP across export and fresh second protected read. Refusal/tamper/read exit drift: no bytes, no positive counts. Result: status counts + canonical numeric last H/Ph/Pshaft only after verification, actual tokens0, no private paths/ID. Explicit four literal names curve.csv, curve.svg, report.md, verification.json. 

**SVG blocker for wire:** export_guard.downloadable L90–97 permits only txt/md/csv/json; SVG currently denied. Private backend read may return only exact sealed *trusted* SVG after strict structural check and actual checked_bytes, not via generic downloader. Later HTTP narrowly approve a distinct typed exact historical capture/permit+length/sha/name and strict serializer SVG check before attachment with existing no-store/nosniff/DOWNLOAD_CSP sandbox; no generic SVG allow, inline rendering, href or external content. If no narrowly qualified SVG export, UI labels SVG HOLD while other three exports explicit allowed; never silently rename to bypass. Existing software fixture guard is not a general exception. All file bytes read through canonical scoped path, never arbitrary browser path.

### B.3 STOP / failure

STOP latch first; check before owner/claim, before each independent call, before dispatch, before/after each pure function/capture write, lease/operation deadline, before/after seal/commit/readback/export. Python pure functions cooperative bounded 21 points, no forced termination claim. No graceful "success" after failed scope/export/timeout; poison exact pin after attempted consume/phase ambiguity; retain raw partial and state/anchor as-is. No generic reconcile/adopt/reset, no replay even if zero visible evidence. Local policy denies STOP-pending new reads/effects; actual global STOP endpoint remains available. Negative foreign/malformed scope before owner/IO, stale/mixed/unknown before root or mutation; later tamper/STOP necessarily allows bounded verification read but never extra write/effect/dispatch. Distinguish requested STOP from persistence/termination unknown. First failure stops campaign; no retry on disposed fixture.

## 4. Două scenarii reale viitoare și criterii independente

A și B separat fresh selected p/c/MID and peer roots, same exact tool version/hash and schema/recipe, input only D differs. Neither is hardcoded in runtime; fixtures can compare golden *after* actual run. Operator supplies typed set, independently confirmed. Formula independentă H = Hstatic + (fL/D + K) × 8 Qs²/(π²gD⁴), Qs=Q/3600, Ph=ρgQsH, Ps=Ph/η, g=9.81; v și hf/hm independent checked. All five Q=0,.5,1,1.5,2 m³/h per scenario. Oracle 1e-12 rel/abs for unformatted, serialized 1e-10 rel/1e-9 abs; for A/B last row exact absolute <1e-9. No fitting/rewrite of expected rows. At zero ideal powers0, not shutoff pump behavior.

| Param. | Scenariu A | Scenariu B |
|---|---:|---:|
| Hstatic, L, f, K, η, ρ, Qmax, points | 8 m,30 m,.025,5,.65,998 kg/m³,2 m³/h,5 | identic |
| D m | .025 | .032 |
| H la Qmax, m | 10.2849896312 | 8.69162028856 |
| Ph la Qmax, W | 55.9410871032 | 47.2745919115 |
| Pshaft la Qmax, W | 86.063210928 | 72.7301414023 |

Cifrele sunt din oracolul independent NZ533 și raportul anterior, nu rezultat NZ535. Test A compară capturile proaspete CSV/SVG/report cu mostrele NZ533 păstrate (446/4549/3856 B și SHA din README47–51) pe același runtime acceptat; B verifică numeric toate rândurile și sensitivity; **nu** copiază acele artefacte sau expected hashes din A. B output bytes/hash observate abia în execuție; last H/Ps mai mic decât A și file digests distinct. Test suplimentar un set valid diferit din cele două (ex. Hstatic=12, D=.032, L45, f=.03, K7, η=.8, ρ1000, Qmax4, points17) refolosește oracolul independent din test NZ533 39–42, poate fi pur param-validator/producer test fără autoritate; nu presupune hardware validation. No actual user data, measurement, selection/NPSH/transients/temp/motor/control, no electrical sizing or real operation.

Oracole decisive planificate (fresh isolated nonroot, files read-only, UMask0077, FS/network/process/provider guards, bounded raw reports; no favorable mocks):
1. A0 correct identity and exact catalog zero ledger rows; wrong/reused identity, alias/raw/ambient/STOP/failed anchor/readback denied. A proof independent from future B. Actual enable & two different READY proof + peer/draft parity, no grant/dispatch, wrong old policy/draft rejected.
2. B fresh A success journey, all 7 events, one EID/receipt, actual file hashes + 5 values, counts zero models/wire; cutoff+readback. 
3. B fresh B success **same binary/source/recipe** other p/c/MID, differently parameterized, actual differing captures, same independent equation. Historical returns exact bytes for each, no producer rerun, independent witness.
4. Invalid parameters, duplicate keys, NaN/Inf/bool/extra/string/float/scale/ranges/oversize; wrong pair/category/generation/consent/source/policy/C-orphan/D before I/O, no grants or effects; stale CAS/revision/draft/hash no prepare/claim/dispatch.
5. Wrong run_digest/expired/reused handle, claim-only prior READY_ONLY or SOFTWARE/RESEARCH/ISA pin cannot run, _RUNS false/missing, reserve second or wrong args/no scope, raw SQL foreign DML/anchor tamper deny.
6. STOP before consume/after claim/before dispatch, after dispatch during pure computation or capture and before/after close export, no further effect/replay, no false positive and raw uncertainty; lost final anchored readback.
7. Collision/extra/inode/size/hash/verification tamper incl action/result file, unsafe SVG, wrong receipt/owner/expiry/read exit/export and foreign scope => no bytes/history/new work; whole six inventory checked, generic SVG deny remains.
8. Old exact proof positive and targeted negatives: NZ525 bootstrap/claim, NZ526 b01..03, NZ527 h01..03, NZ520 b01..03, selected ISA closure 01..03, selected local/Gemini inert, legacy security_control unknown capability and P read/draft + STOP. Original NZ533 all18 pure tests and direct CLI regressions separate, no changes to historical oracles. All tests PLANNED NOT_RUN. If incomplete, report precise verified cutoff and HOLD. 

## 5. UX concret (viitor, după backend; fără lărgirea actuală a rutelor)

Critică NZ366: nu înlocuim chatul sau agent detail cu nou calculator global. Existing project rail + center draft/conversation, activity card existing .agent-usage/.project-draft-panel și header STOP. Actual project_read_only_http.fixture_get 143–144 / hand.project_allowed 522 refuză toate execution policies, app.render_index 236–239 deny private selected, actual offline renderer este exact ISA, software/research historical only. De aceea **nu scoatem aceste interdicții** ca să afișăm form. Ulterior private trusted in-process renderer explicit scoped PUMP owner/session/pin/selection and sticky orphan/mixed/marker denial (same pattern as NZ529). Trusted slot for exact selected p/c; initial draft read only explicit. Backend tested socketless first, no live server default. Browser does not create/read consent without independent issuer.

```text
NAZERA / Proiect demonstrativ / Conversație selectată       Restricted | STOP
Proiecte / conversații     Calcul hidraulic offline · ipoteze sintetice
                           Hstatic [8] m       D [0.025] m
                           L [30] m            f Darcy [0.025]
                           ΣK [5]              η [0.65] fracție
                           ρ [998] kg/m³       Qmax [2] m³/h
                           Puncte [5]          [Încarcă exemplul] [Anulează]
                           [Salvează parametrii ca obiectiv]
                           Revizie salvată • 0 modele | 0 cloud
                           [Pregătește misiunea]  READY · neîncepută
                           Acord preemis [••••••] □ o singură execuție sintetică
                           [Calculează și verifică]   (nu START)
                           Activitate: 1 etapă / 1 instrument / 0 modele
                           [Verifică manual rezultatul]  H … m | Ps … W
                           [CSV] [SVG] [Raport MD] [Proveniență]
```

Nu preselecta calculator/valori fără click; etichete și valoare cu unitate lângă fiecare input, eroare precisă, handle masked și unchecked consent separat pentru preparation/run. Save canonical draft explicit CAS, existing draft dirty/uncertain/busy shared, no navigation auto fetch/write. Dacă form changes, invalidate draft approval și ready/run handle; require new fresh selected revision and consent înainte de pregătire, după claim orice schimbare HOLD, nu reprepare același MID. Marker metadata only not authority, clear on selection/navigation/pair/token/DOM/pagehide/STOP, no stale result/leak, explicit cancel, no auto replay. Layout keyboard/focus/responsive Graphite/Mint, status text nu doar culoare; STOP mereu vizibil, nu blocat de request. Existing shell/class .quiet/.primary etc. 

Proposed socketless API **doar după A/B/C** (nume illustrative fixed routes, no broad mutation): dedicated POST /api/projects/{p}/conversations/{c}/pump-input exact expected_revision+ nine typed numbers, one actual draft CAS after independent input-slot permit, no raw text; GET same explicit limited current saved input for reconcile (only current permit). POST .../pump-preparation exact independent preissued handle only; POST .../missions/{mid}/pump-run exact independent preissued run consent only, binds existing prepared MID and exact current input. GET .../missions/{mid}/pump-result and /artifacts/{curve.csv,curve.svg,report.md,verification.json} independent historical permit, no mint, no writer. Preserve exact canonical authenticated host/origin/token/body framing, no encoded/query/other names, no legacy/public/ordinary / or /static exceptions; STOP existing canonical only. Positive wire releases repeat actual read-only proof+bytes after export; after any possible effect, error/loss no retry, separate manual exact GET original pair/MID only; if unknown MID no fallback/search. Display counts/H/Pshaft from strict verified response, not browser recompute for evidence; no private IDs/token in body/DOM except necessary opaque scoped marker as currently qualified. Download buttons only after positive independent GET, user click each, no inline SVG/display or implicit export, check length/MIME/disposition/digest via current pinned terminal manifest not two hardcoded hashes, exact bytes and WebCrypto then Blob attachment with post-async fences and revoke. SVG stays disabled until narrow guard independent acceptance. No real listener/browser/native/START authorized by design.

## 6. Mandat worker următor (scope minim, cu review independent)

**A0+READY actual prima livrare**: nou `pump_execution_policy.py` canonical descriptor above, `project_mission_pump_schema.py` exact ex.FULL/DDL, typed canonical input/goal helper (poate fi în același fișier), tests/test_project_mission_pump_claim.py, doc evidence. Narrow M security_state.py/security_control.py/project_native_transaction_owner.py/project_mission_handoff.py/project_mission_handoff_schema.py/autonomous_ready.py plus early deny autonomous_engine.py/engine.py/app.py doar dacă necesar. Implement identity, fresh enable, actual protected draft, two READY paths, no grant/run/CLI/UI; new owner data identifies exact input/session. Independent A0/ready review, then B from fresh profiles not reusing A. Do not define new general abstract executor/factory. No changes old schemas, policies, storage SQL tables, protect all others.

**B+C next**: ADD root `pump_curve.py` exact same source bytes, `pump_delivery_fixture.py` reviewed typed adapter+verification; tests/test_selected_pump_delivery.py and tests/test_selected_pump_historical.py, evidence doc. M only exact new PUMP schema/policy if independently approved correction, project_mission_execution.py, security_state/control, autonomous_engine, execution_authority, autonomous_tools, safe_artifacts, hand/schema only if needed exact new branch. Existing A0/ready unaffected. Claim only as internal first stage of full-run wrapper (mandatory run digest independent), actual action generation and evidence. Prioritize B and C private verified actual output two sets; if cutoff due time, report actual state, no positive missing closure or read. No HTTP/UI until reviewed. Read scope syntax and verification witness stay outside engine, no new tables, no generic phase abstraction. Review separate SVG export at UI/HTTP gate. 
Next useful success is not another preview: a selected protected conversation producing real parameterized CSV+SVG+report via one anchored action; distinct result bytes proven for two valid inputs. Physical Windows root verification/native storage antirollback/launcher/session/public UI/real pump/real inference are **HOLD**. B467 HOLD, I6 UNKNOWN/HOLD NO_REPLAY. 

## 7. Pini exacți de sursă (baza fixă; linii citite, proiectare statică)

| Fișier | Git blob | Linii relevante |
|---|---|---|
| autonomous_ready.py | e342159bd2f3bb572eb48faffd22ac4451603b38 | 8–42,44–84 |
| project_scope.py | 7fac127e64eda503c2ed58e23083ce447a60a7d5 | 352–376,389–420,444–460 |
| project_fixture_draft_http.py | feb82ef9fae4188fa60411e89864f16d2c31c041 | 25–52,71–107,108–143 |
| project_goal_preflight.py | 1aab74d6d562d21e63b8f0508f16e6a498ee4c54 | 27–48,102–169,190–208,230–277 |
| project_goal_preflight_http.py | 44d4dc1d3247a88648397582f5583f5ef9d5307b | 17–51,54–95 |
| project_mission_handoff.py | eae17720532ab255e10bd6c7f82dd01cea8cbfef | 28–74,79–155,208–297,334–375,393–519 |
| project_mission_handoff_schema.py | 9397c5e4d794bfa222d029959bdc4ef654e0cbf9 | 11–41,45–70,76–163,185–215 |
| project_mission_execution.py | a29295c4c38661da071b913cf00efc9340551297 | 293–369,429–479,505–584,849–911,930–1110,1756–1842,2144–2356 |
| project_mission_execution_schema.py | c35d78da7ee1e3cd66cec8fa85a8872336f50718 | 9–125,129–153,164–238,289–327 |
| project_mission_software_schema.py | ad19a82def9373c7f144cb2ffd892d226a1da7ed | 9–82,84–185 |
| project_mission_research_schema.py | 21adbb1ef4c25c76116934142bd0a5d2edc295cd | 9–62,68–162,164–198 |
| software_execution_policy.py | 29c730e26ef83f5182fa7b1447b1d8feaa7b7167 | 4–6 |
| research_execution_policy.py | 579179d9438c886a91637a9a10b25c0924cc3a4c | 4–6 |
| software_delivery_fixture.py | baea92e12811ec266f1f336589dd61a96ab24ed4 | 8–24,45–111 |
| research_delivery_fixture.py | ca9001b41f964366ca016ef50a4bdc43f42ae142 | 8–24,42–135 |
| project_native_transaction_owner.py | 018d4ea47b2ee75158b03bdbc2c9cb90f72463c0 | 138–171,250–278 |
| security_state.py | 23825b744cdc704bce8a6ef83dbb7d3c75d861e5 | 408–455,489–597,609–730,821–940,941–1150,1225–1255,1371–1495,1542–1624,1794–1920,2005–2132,2166–2227 |
| security_control.py | 35a46c6b4c698547c768cc8b9ababf0d740ff3c1 | 26–46,136–231,811–882,922–948,1008–1088,1177–1388,1507–1550,1850–1935 |
| execution_authority.py | 05b03c96d6905d13a15b64e453605fcb1d75a745 | 88–125,148–195,336–360,424–458,516–586 |
| autonomous_engine.py | 34321d5dc43aa12c2699f96dd7da0db431b704c4 | 47–91,129–151,294–338,401–493,599–685,880–935,1242–1361,1455–1472 |
| autonomous_tools.py | 88d88317a04cc72642cf0e9487d32d3e772ce3af | 32–44,183–210,247–289,382–499 |
| engineering_specs.py | 83976472131ceb08b46e7edd5cf287edd2391e6b | 6–46 |
| engineering_execution.py | ed73ebccc8ff82404b88fba5af4d35e69c0f31b7 | 19–32,92–129,142–210 |
| engineering_runtime.py | f8fb64a8fc3b75f37c7af092d10755e8ad9d592d | 20–50,175–230,254–320 |
| engineering_models.py | 4ac8de9c45a217fb67c0d30df2dd917a060198d3 | 49–73,462–470 |
| engineering_suite.py | 7b86e1a1fac076cbd2ac2fb9a958373d3319a2c2 | 5–7,18–20,30,66 |
| safe_artifacts.py | 5eec1b6bb7674c563d21b0d799ba5111b89f35b1 | 14–60,362–399,501–604 |
| experience_journal.py | 133a44b458077fae98149cc16deeaabe4c774e4c | 86–105,186–219 |
| cle_budget.py | a4eb9e978ed63dc391dc66520b90b484804f9a18 | 255–284 |
| export_guard.py | a665350e2b6be1211ba5e3d90b221a10322a11ae | 18–43,61–78,90–114 |
| engine.py | 95e06323b932aa27efdf7696648fc2d63e6ce7a4 | 91–116,292–317 |
| stop_signal.py | 00a61daab3bd85dfe53572ec146e9d4b692fec0d | 14–34 |
| project_read_only_http.py | 839772a2c099072f7136e55c6943f27782b0d815 | 40–64,126–151 |
| project_mission_handoff_http.py | 2bd04a05c17f0928d2e7a8a7212fc48e71fd5985 | 57–106,120–183 |
| project_mission_execution_http.py | ac2b5d4aaeb30c458e197c98b797977191ecf9f7 | 36–105,129–253 |
| project_mission_software_http.py | ea5a811674e9e621454ed292c5cd45fe7901f088 | 1–267 (typed historical/export/presentation precedent) |
| project_mission_research_http.py | 50616d5ca5e4da91352ed986980c508b8d88dabd | 1–301 (typed historical/release/presentation precedent) |
| app.py | b80581911d9037997b4896e498b706309d5a3586 | 217–239,362–372,429–493,756–791,1135–1150,1378–1388 |
| http_routes.py | 57cf2df52df4b0f7b69239884f8db5562604fafd | 32–56 |
| static/index.html | 16284e572e5647a48fe67a90b9cc515836c4e5ee | 26–189 (rail/header/panels/draft) |
| static/style.css | ec88565013123d9dd0f8aa4439c1d353bb656d7c | 3–20,180–194,204–213,225–243, selected cards to 324 |
| static/ui.js | 51badf4d64a4ae82062414956151f430b241d26a | 2–73,960–1042,1098–1214,1830–2100,2499–2657,2701–2858,2889–3065 |
| docs/design/NZ366-PROJECT-CONVERSATION-UX.md | 8f46828579a74b74c49bb05ce1b144beea84ad29 | 6–55,68–80 |
| docs/examples/nz533-pump-engineering/pump_curve.py | 8441b6588a65e7168dc294683cba2d1655fc98ad | 9–67,70–127,130–171,174–220 |
| docs/examples/nz533-pump-engineering/test_pump_curve.py | af3050d3dca0ab566f24cb0547920717a77ac5e8 | 11–67,128–169 |
| docs/examples/nz533-pump-engineering/report.md | 252114f16e72e456f4ab86744ff00ef4350e8d86 | 15–47 |
| docs/examples/nz533-pump-engineering/README.md | 8067df4f071f8fa11436bd03123e2aebabf3d835 | 35–51 |

**Verdict:** numai contract implementabil și pinned; actual project execution / Windows native / real client / activation HOLD. No code/tests/real effects in NZ535.
