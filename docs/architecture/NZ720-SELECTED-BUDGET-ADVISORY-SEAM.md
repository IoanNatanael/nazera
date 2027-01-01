# NZ720 — Bugetul adaptiv în misiunea selectată: frontieră măsurată

**HOLD pentru integrarea actuală V2/history în P**; V1 C și candidații separați
rămân valizi. Bază exactă `48a4dee604f637e184efd5ad99cc55ea3fb3e9cb`, tree
`99847a2ec4da2741c72c0c5def3f25f655ea743a`. Numai acest document și regresii
noi de integrare; niciun modul produs/HTTP/UI nu a fost modificat.

## De ce nu este sigur să adăugăm doar câmpuri pe card

| Frontieră reală | Ce permite acum | Ce lipsește pentru rezultatul cerut |
|---|---|---|
| `app.py:1518–1561`, `adaptive_budget_preview_http.fixture_preview` | GET privat C, un MID, agregate V1, fără autoritate; exclude explicit P/handoff. | Asocierea autorizată p/c/MID din P; co-enablement C/P este refuzat. |
| `initial_director_budget_preview._inputs/_positive` | C_INITIAL strict local, `accounts=()`, o rută local, cloud mission=0, zero execuții. | Proof de cont/model cloud și orice istoric cloud actual. |
| `continuation_history_projection._authority_inputs/project` | C continuare cu 1–2 parțiale independente, verificări reale ale receipt/artifact, 3 read-uri ancorate; un next Director. | Receipt cloud specialist calificate, owner P, V2, job history same scope. |
| `autonomous_engine._continuation_action` și `_continuation_admit_in_writer` | local-only pentru delegate/review și destination `local`/gol, LOCAL data class. V1 ordinale 3/4 calificare HOLD. | Nici grant cloud nonzero nu autorizează aici delegate cloud. |
| `adaptive_extension_plan_fixture.evaluate_extension_plan` | Candidat de plan +3/+4, local Director ordinal3, exact 2 receipt Gemini deja calificate, cont/config/ferestre și hard caps suficiente. | Nicio calificare reală Gemini delegate în C, niciun P adapter. NZ677 V2 ledger este separat, nu runtime. |
| `adaptive_history_planning_bridge_fixture._check/plan` | Director exclusiv cloud, cont/config și model/source independent, snapshot/proposal actual pin, istoric aprobat; forecast advisory. | Nu acceptă local Director și nu permite un alias local drept cont/model verificat. |
| `project_mission_execution_http.isolated`, `app.render_index` | P selectat are browserul/rutele sale private, fără genericul C. | O proiecție P nouă, bound la claim/association actual, nu reutilizarea C endpoint prin co-enable. |

Cele două candidate V2 și history nu au nici măcar același Director în aceeași
propunere: primul cere local, al doilea cloud. Nu este suficient un
`project_id` comun și nici un ID/model text. Acest lucru nu înseamnă că
istoricul nu poate ajuta ulterior specialiștii; trebuie un contract pentru
rolul/ruta potrivită, nu reinterpretarea preview-ului current Director.
`adaptive_history_estimator_fixture._schema` acceptă exclusiv ledger in-memory
query-only sintetic, nu profil existent persistent. `project_selected_local_history`
are deja exemplu de binding selectat terminal + one-shot read permit,
nu este sursă de quota/istoric job general și nu poate furniza acest proof.

UI-ul existent cere exact cele cinci câmpuri top-level și cinci câmpuri din
preview, plus caps numerice. Extinderea JSON V1 ar încălca acest contract,
nu ar crea autoritate P și ar putea face cardul să refuze toate răspunsurile.
C_INITIAL are și fence curent server/session după export; C continuare are
altă cale. Nu se extinde niciuna fără contract de owner/current readback
corespunzător. Nu s-au adăugat marker, câmp, buton sau nou GET.

## Dovada practică în regresiile noi

1. `test_actual_c_preview_cannot_inherit_detached_v2_or_history`: actual C
   HTTP socketless cu două parțiale reale calificate; 200 V1,
   ADVISORY_CONTINUE/soft0, Director local, ambele delegate local, zero
   cont/rută cloud. Două planuri versionate exacte +3/+4, cu snapshot/proposal
   și aceleași receipt pins, refuzate de evaluatorul real `HOLD ACCOUNT_OR_ROUTE`
   înainte de claim. Separat, 5 job-uri locale cu aliases sintetice, ledger
   real read-only, rezultat estimator `ADVISORY_ONLY`: P90 măsurat
   4 apeluri / 16.000 tokeni / 80 s, rezervat 4 / 131.072 / 720 s (suma timeout,
   **nu** timp real). Cu binding explicit pe proiectul/ruta actuală și acele
   aliases independente, bridge refuză `HOLD SCOPE` înainte de claim sau
   istoric read. Nicio mutație în DB-uri, V1 rezultatul neschimbat.
2. `test_actual_native_continuation_does_not_admit_cloud_even_when_granted`:
   real fixture cu grant/rută cloud și cloud cap4 din bootstrap; local Director
   acceptat sintetic, apoi exact approval pentru delegate Gemini la acea
   frontieră este refuzat înainte de reserve, actual DB+anchor neschimbate.
   Nu se folosește un fake receipt sau un bypass al gate-ului.
3. `test_actual_selected_p_mission_c_binding_refused_before_any_projection`:
   actual P Gemini misiune selectată cu claim `CLAIMED/HOLD_NO_DISPATCH`,
   plus un C initial separat cu proiecție validă; GET P MID și C MID pe
   serverul P co-enabler returnează 403, niciun projector intrat, render
   generic P refuzat. Ambele DB/anchor neschimbate, fără quota. Oracolul
   original P claim separat confirmă grantul `[calculate,director]`, PUBLIC,
   1 apel/32.768 tokeni, zero execution rows/quota; nu poate servi plan +3/+4.

Campania focalizată: **3/3 noi PASS**, 10/10 oracole existente PASS (10 =
3 HTTP C, 2 V2 planning, 2 V2 admission, 2 history bridge, 1 actual P claim),
zero audit denials. V2 detached efectuează real 5/6 specialty-call ledger în
fixture-ul său și STOP/UNCERTAIN, history detached oferă actual raport numeric;
acestea nu sunt rezultate P. Loguri locale nepublicate, SHA256:
- nou: `817fdfc5d27ded3c87b11b65504366edc0d31d9f29258ea692c65ad04b8c285d`
- regresie: `51799bd1e58a7146dc5e0a5176624924180bb867b35fa6a964286c006163f5de`
- P original: `4ba820cb5878947d238cd796cdc729957bc847a4e76efa29e1c7c9b8ec253cc9`

Rulare din checkout Linux nonroot cu `umask 077`, `python -I -S -B`,
env nou `HOME/TMPDIR/RSA_DATA` private per selector, `NAZERA_SESSION_POLICY=restricted`.
Import path absolut al checkout-ului și `tests/`; execută fiecare metodă
`test_selected_budget_advisory_seam.SelectedBudgetSeamTests.<numele_de_mai_sus>`
printr-un `unittest` selector per proces. În campania executată am blocat
socket/urllib.Request/process/fork/exec și SQLite în afara disposable root/
in-memory, modulul real credentials interzis și stub `load=None`/save/forget
interzise. Niciun app entrypoint, provider/model, native, network sau plăți.
Guard Python de test, nu kernel sandbox.

## Prerechizitul minim pentru un viitor card util, fără autoritate nouă

- Un port P read-only separat versionat, explicit fixture injection și
  current independent approval pentru `(server, session, project, conversation,
  MID, revision, claim/association digest, owner generation, SnapshotPair,
  checkpoint/journal/inventory, proposal, role, work, expiry)`. Exclusiv
  selected mission actual, scoped GET bodyless, fără path/model param din
  request și fără P/C co-enable. Fence current la intrare, readback ancorat,
  după export și înainte de release; STOP/UNCERTAIN/stale/foreign = no forecast.
- Pentru estimare istorică: sursă separată de job receipts validate, same
  project/objective/role/route/model/account independent, exact cap și timp.
  Local Director necesită contract explicit pentru local model/config (fără
  alias de cont inventat) sau forecast separat pentru specialistul cloud cu
  own proof. Read-only ledger istoric actual independent/persistent trebuie
  calificat separat față de estimatorul in-memory. Arată p90 măsurat versus
  rezervat și full per-call liability; nicio reducere a hard caps.
- Pentru +3/+4: nou fixture P calificat, cu două receipt Gemini specialist
  reale sintetic, aceleași work/account/route, grant preaprobat suficient și
  ferestre independente actuale, explicit Director local. Necesită policy
  version separat pentru V2 fixture, nu relaxare a V1 continuation gate.
  Exact plan advisory nou, `operational_authority=false`, zero admission.
- Abia apoi se poate adăuga versiune/advisory separat UI cu bounded aggregate
  counts/status și fixed HOLD reason; păstrează răspunsul V1 și vechiul
  checkpoint fence. Fără account/route secret, receipt/document literal sau
  serii brute. Test real socketless + DOM pe noul port P, no negative authority
  regression, foreign/STOP/expiry/drift/cap/UNCERTAIN/readback. Nu transforma
  lipsa dovezii într-o estimare sau într-un grant nou.
