"""Read-only Romanian display for NZ653/NZ656 measurement JSON on stdin.

This is NOT a verifier/gate, does not run probes or start the application.
Only exact known report fields and fixed labels are shown. Supplied JSON
is not authenticated evidence; source pins refer to historical packages.
"""
import argparse
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import current_start_measurement as linux
import current_windows_target_preflight as windows

MAX_INPUT=8192
COMMON={
 "operational_authority":False,"source_signature":"NOT_VERIFIED",
 "listener":"NOT_CREATED","expiry":"NO_LIVE_SESSION_ISSUED","consent":"NO_LIVE_START_CONSENT"}
LINUX_BASE={**COMMON,"source_commit":linux.PIN,"source_tree":linux.TREE,
 "source_manifest_sha256":linux.MANIFEST_SHA256,"live_product":"NOT_STARTED",
 "windows":"NATIVE_DACL_CONSOLE_STORAGE_NOT_MEASURED"}
WINDOWS_BASE={**COMMON,"source_commit":windows.PIN,"source_tree":windows.TREE,
 "source_manifest_sha256":windows.MANIFEST_SHA256,"startup":"NOT_STARTED",
 "profile_access":"NO_REAL_OR_FRESH_PRODUCT_PROFILE_ACCESSED",
 "r2_lifecycle":"HISTORICAL_R1_SOCKETLESS_EXACT_SERVER_LIVE_R2_NOT_AUTHORIZED",
 "stop":"LIVE_STOP_MARKER_LEDGER_NOT_MEASURED"}
L_NEXT={
 "REVIEW_EXACT_R2_LIFECYCLE_AND_QUALIFY_LOCAL_LOOPBACK_BROWSER_IN_SAME_ISOLATED_HOST":
   "Califică separat R2, mediul fără egress, loopback funcțional și browserul din același mediu.",
 "USE_EXACT_REVIEWED_SOURCE_ONLY_VERIFIER":"Folosește verificatorul exact revizuit, fără cache Python.",
 "PROVIDE_EXACT_PINNED_773_FILE_SOURCE_PACKAGE_AND_MANIFEST":"Furnizează pachetul istoric exact de 773 fișiere și manifestul lui.",
 "SEPARATELY_QUALIFY_REUSABLE_NO_EGRESS_HOST_WITH_CONFIGURED_LOOPBACK_AND_CLEAN_BROWSER":
   "Califică separat un mediu reutilizabil fără egress, loopback configurat și browser curat."}
W_NEXT={
 "QUALIFY_WINDOWS_NATIVE_TARGET_READ_ONLY_THEN_SEPARATELY_APPROVE_FRESH_PROFILE_AND_NO_EGRESS_LIFECYCLE":
   "Verifică întâi ținta Windows read-only, apoi aprobă separat profilul nou și ciclul fără egress.",
 "USE_SEPARATE_LOCAL_SOURCE_PACKAGE_AND_MANIFEST_OUTSIDE_PROFILE":"Separă pachetul sursă și manifestul de orice profil real.",
 "PROVIDE_EXACT_PINNED_782_FILE_SOURCE_AND_MANIFEST":"Furnizează pachetul istoric exact de 782 fișiere și manifestul lui.",
 "RUN_SAME_READ_ONLY_COMMAND_IN_NON_ELEVATED_WINDOWS_CMD":"Rulează verificarea NZ656 în CMD obișnuit, fără administrator, pe Windows."}
LABELS={
 "LINUX_NONROOT_CPYTHON_ISOLATED_FLAGS_MATCH":"Sistem Linux, Python izolat, non-root: observat.",
 "HOLD_NEED_NONROOT_LINUX_ISOLATED_CPYTHON_NO_PROFILE":"Necesită Linux non-root și CPython 3.12–3.14 cu -I -S -B, fără profil.",
 "FOUR_PINNED_LOCAL_VERIFIER_FILES_MATCH":"Patru fișiere ale verificatorului coincid cu pinul.",
 "HOLD_LOCAL_VERIFIER_SOURCE_OR_CACHE_DRIFT":"Verificator local sau cache diferit; HOLD.",
 "MATCH_PINNED_773_FILES":"773/773 fișiere ale pachetului istoric coincid.",
 "MATCH_PINNED_782_FILES":"782/782 fișiere ale pachetului istoric coincid.",
 "HOLD_EXACT_PACKAGE_BYTES":"Octeții pachetului nu coincid cu pinul; HOLD.",
 "HOLD_MANIFEST_METADATA":"Metadatele manifestului nu coincid; HOLD.",
 "RESTRICTED_SNAPSHOT_NO_OFFLINE_ARM":"Politica Restricted observată; fără armare offline.",
 "HOLD_UNEXPECTED_PROCESS_POLICY":"Politica procesului diferă; HOLD.",
 "8773_EMPTY_PROC_SNAPSHOT":"TCP 8773 absent în snapshot procfs; nu s-a deschis portul.",
 "HOLD_8773_OCCUPIED_PROC_SNAPSHOT":"TCP 8773 apare ocupat în snapshot; HOLD.",
 "HOLD_HOST_PORT_SNAPSHOT_UNAVAILABLE":"Snapshot port indisponibil; HOLD.",
 "CPYTHON_RANGE_FLAGS_RESTRICTED_ENV_MATCH_NO_ARM":"CPython/flaguri/Restricted observate; fără armare.",
 "HOLD_REQUIRE_CPYTHON_3_12_TO_3_14_ISOLATED_FLAGS_NO_PROFILE_OVERRIDE_RESTRICTED":"Necesită CPython 3.12–3.14, -I -S -B, Restricted și fără profil.",
 "SEVEN_PINNED_LOCAL_FILES_MATCH":"Șapte fișiere ale verificatorului coincid cu pinul.",
 "HOLD_LOCAL_SOURCE_OR_CACHE_DRIFT":"Verificator local sau cache diferit; HOLD.",
 "HOLD_SOURCE_PATH_OVERLAPS_OR_CANNOT_EXCLUDE_REAL_PROFILE":"Separarea față de profilul real nu este confirmată; HOLD.",
 "HOLD_SOURCE_CHANGED_DURING_NATIVE_OBSERVATION":"Pachetul s-a schimbat în timpul observației; HOLD.",
 "NOT_RUN_WINDOWS_NATIVE_TARGET_REQUIRED":"NOT_RUN: necesită Windows fizic/nativ; cloud Linux nu califică.",
 "HOLD_WINDOWS_NATIVE_OBSERVATION_REFUSED":"Observația nativă Windows a fost refuzată; HOLD.",
 "NOT_MEASURED":"NOT_RUN / nemăsurat.",
 "CURRENT_PROCESS_NOT_ELEVATED":"Token Windows curent neelevat: observat.",
 "HOLD_ELEVATED_PROCESS":"Proces elevat; HOLD. Folosește CMD obișnuit.",
 "HOLD_TOKEN_ELEVATION_UNAVAILABLE":"Starea de elevare necunoscută; HOLD.",
 "ACTUAL_CONSOLE_HANDLES_MATCH":"Handle-uri consolă actuale coincid.",
 "HOLD_INTERACTIVE_CONSOLE_REQUIRED":"Este necesară o consolă interactivă; HOLD.",
 "HOLD_CONSOLE_OBSERVATION_UNAVAILABLE":"Consolă neconfirmată; HOLD.",
 "EXACT_OWNER_PRIVATE_DACL_ON_SOURCE_ONLY":"DACL/owner exact ale directorului sursă, nu ale profilului viitor.",
 "SOURCE_DACL_NOT_EXACT_PRIVATE_PROFILE_NOT_MEASURED":"DACL sursă necorespunzător; profil viitor nemăsurat.",
 "HOLD_SOURCE_DIRECTORY_HANDLE_OR_DACL_UNAVAILABLE":"Handle/DACL sursă neconfirmate; HOLD.",
 "TCP_8773_NOT_PRESENT_NUMERIC_SNAPSHOT":"TCP 8773 absent în snapshot numeric; niciun bind.",
 "HOLD_TCP_8773_OCCUPIED":"TCP 8773 ocupat; HOLD.",
 "HOLD_TCP_TABLE_UNREADABLE":"Tabel TCP neinterpretabil; HOLD.",
 "HOLD_NUMERIC_TCP_SNAPSHOT_UNAVAILABLE":"Snapshot TCP indisponibil; HOLD."}
L_FIELDS={
 "prerequisites":("LINUX_NONROOT_CPYTHON_ISOLATED_FLAGS_MATCH","HOLD_NEED_NONROOT_LINUX_ISOLATED_CPYTHON_NO_PROFILE"),
 "verifier":("FOUR_PINNED_LOCAL_VERIFIER_FILES_MATCH","HOLD_LOCAL_VERIFIER_SOURCE_OR_CACHE_DRIFT"),
 "source":("MATCH_PINNED_773_FILES","HOLD_EXACT_PACKAGE_BYTES","HOLD_MANIFEST_METADATA"),
 "policy":("RESTRICTED_SNAPSHOT_NO_OFFLINE_ARM","HOLD_UNEXPECTED_PROCESS_POLICY"),
 "host_port":("8773_EMPTY_PROC_SNAPSHOT","HOLD_8773_OCCUPIED_PROC_SNAPSHOT","HOLD_HOST_PORT_SNAPSHOT_UNAVAILABLE")}
W_FIELDS={
 "runtime":("CPYTHON_RANGE_FLAGS_RESTRICTED_ENV_MATCH_NO_ARM","HOLD_REQUIRE_CPYTHON_3_12_TO_3_14_ISOLATED_FLAGS_NO_PROFILE_OVERRIDE_RESTRICTED"),
 "verifier":("SEVEN_PINNED_LOCAL_FILES_MATCH","HOLD_LOCAL_SOURCE_OR_CACHE_DRIFT"),
 "source":("MATCH_PINNED_782_FILES","HOLD_EXACT_PACKAGE_BYTES","HOLD_MANIFEST_METADATA",
           "HOLD_SOURCE_PATH_OVERLAPS_OR_CANNOT_EXCLUDE_REAL_PROFILE","HOLD_SOURCE_CHANGED_DURING_NATIVE_OBSERVATION")}
NATIVE_FIELDS={
 "token_elevation":("NOT_MEASURED","CURRENT_PROCESS_NOT_ELEVATED","HOLD_ELEVATED_PROCESS","HOLD_TOKEN_ELEVATION_UNAVAILABLE"),
 "interactive_console":("NOT_MEASURED","ACTUAL_CONSOLE_HANDLES_MATCH","HOLD_INTERACTIVE_CONSOLE_REQUIRED","HOLD_CONSOLE_OBSERVATION_UNAVAILABLE"),
 "source_handle_dacl":("NOT_MEASURED","EXACT_OWNER_PRIVATE_DACL_ON_SOURCE_ONLY","SOURCE_DACL_NOT_EXACT_PRIVATE_PROFILE_NOT_MEASURED","HOLD_SOURCE_DIRECTORY_HANDLE_OR_DACL_UNAVAILABLE"),
 "port":("NOT_MEASURED","TCP_8773_NOT_PRESENT_NUMERIC_SNAPSHOT","HOLD_TCP_8773_OCCUPIED","HOLD_TCP_TABLE_UNREADABLE","HOLD_NUMERIC_TCP_SNAPSHOT_UNAVAILABLE")}
NATIVE_FIXED={"fresh_profile_dacl_owner_lock":"NOT_CREATED_NOT_MEASURED","egress_and_loopback":"NOT_PROVEN","clean_browser":"NOT_STARTED_NOT_MEASURED"}
PROFILE_OK={"profile":"FRESH_PRIVATE_DISPOSABLE_DIRECTORY","owner":"POSIX_NONROOT_UID_IDENTITIES_VERIFIED",
 "locks":"TWO_LOCKS_HELD_COMPETING_PROCESS_REFUSED","stop":"FRESH_FIXTURE_MARKER_ABSENT_NO_LIVE_LEDGER_PROOF","cleanup":"VERIFIED_REMOVED"}
PROFILE_HOLD={"status":"HOLD_OWNER_LOCK_OR_CLEANUP_UNCONFIRMED"}
ISO_OK={"namespace":"ISOLATED_TRANSIENT_SNAPSHOT","egress":"ONLY_LOOPBACK_NO_EXTERNAL_ROUTE_ZERO_COUNTERS_SNAPSHOT",
 "port":"8773_EMPTY_NAMESPACE_SNAPSHOT","capabilities":"SAME_NONROOT_UID_ZERO_EFFECTIVE_CAPABILITIES_NO_NEW_PRIVS","lifetime":"CHILD_EXITED_NOT_REUSABLE"}
ISO_HOLD={"egress":"NOT_PROVEN","loopback":"NOT_PROVEN","port":"NOT_PROVEN","lifetime":"NO_REUSABLE_NAMESPACE"}


def need(x):
    if not x:raise ValueError("HOLD_READINESS_INPUT")


def unique(pairs):
    out={}
    for k,v in pairs:
        need(k not in out);out[k]=v
    return out


def exact(obj, expected):
    return type(obj) is dict and obj.keys()==expected.keys() and all(type(obj[k]) is type(v) and obj[k]==v for k,v in expected.items())


def fields(obj,schema):
    need(all(k not in obj or type(obj[k]) is str and obj[k] in values for k,values in schema.items()))


def validate(kind,obj):
    base,allowed,nexts=(LINUX_BASE,L_FIELDS,L_NEXT) if kind=="linux" else (WINDOWS_BASE,W_FIELDS,W_NEXT)
    nested={"disposable_profile","isolation"} if kind=="linux" else {"windows_target"}
    status="HOLD_UNEXPECTED_MODULE_IMPORT" if kind=="linux" else "HOLD_UNEXPECTED_RUNTIME_IMPORT"
    need(type(obj) is dict and set(base)<=obj.keys()<=set(base)|set(allowed)|nested|{"status","next"}
         and exact({k:obj[k] for k in base},base) and type(obj.get("status")) is str and obj.get("status") in ("HOLD_CURRENT_START",status)
         and type(obj.get("next")) is str and obj["next"] in nexts)
    required="prerequisites" if kind=="linux" else "runtime"
    need(required in obj);fields(obj,allowed)
    # Structural provenance order, not an alternative readiness decision.
    if "source" in obj:need("verifier" in obj)
    if "verifier" in obj:need(obj[required]==allowed[required][0])
    if nested & obj.keys():need(obj.get("source") in (("MATCH_PINNED_773_FILES",) if kind=="linux" else ("MATCH_PINNED_782_FILES","HOLD_SOURCE_CHANGED_DURING_NATIVE_OBSERVATION")))
    if kind=="linux":
        if "disposable_profile" in obj:need(exact(obj["disposable_profile"],PROFILE_OK) or exact(obj["disposable_profile"],PROFILE_HOLD))
        if "isolation" in obj:
            iso=obj["isolation"]
            need(any(exact(iso,{**ISO_OK,"loopback":v}) for v in ("ADDRESS_OBSERVED_FUNCTION_NOT_TESTED","HOLD_NO_CONFIGURED_LOOPBACK_ADDRESS_OBSERVED"))
                 or any(exact(iso,{**ISO_HOLD,"namespace":v}) for v in
                   ("HOLD_UNPRIVILEGED_TRANSIENT_NAMESPACE_UNAVAILABLE","HOLD_NAMESPACE_OBSERVATION_AMBIGUOUS")))
    else:
        n=obj.get("windows_target")
        if "windows_target" in obj:
            if type(n) is str:need(n in ("NOT_RUN_WINDOWS_NATIVE_TARGET_REQUIRED","HOLD_WINDOWS_NATIVE_OBSERVATION_REFUSED"))
            else:
                need(type(n) is dict and n.keys()==set(NATIVE_FIXED)|set(NATIVE_FIELDS)
                     and exact({k:n[k] for k in NATIVE_FIXED},NATIVE_FIXED));fields(n,NATIVE_FIELDS)
    return obj


def render(kind,obj,synthetic=False):
    validate(kind,obj)
    schema,nexts=(L_FIELDS,L_NEXT) if kind=="linux" else (W_FIELDS,W_NEXT)
    rows=["NAZERA · START_HOLD / HOLD_CURRENT_START",
          "Fără autoritate de pornire. Niciun produs pornit, listener, sesiune live sau consimțământ START.",
          "DEMO SINTETIC — NU ESTE MĂSURARE." if synthetic else "JSON furnizat: schema și pinii cunoscuți validați; autenticitatea observației nu este dovedită de afișaj.",
          "Pachet istoric fixat: "+("NZ653 · 773 fișiere · "+linux.PIN[:12] if kind=="linux" else "NZ656 · 782 fișiere · "+windows.PIN[:12]),
          "Semnătură externă: NOT_VERIFIED. Nu reprezintă versiunea curentă nefixată.","",
          "1. Sursă și verificator"]
    for key in schema:
        rows.append(" • "+LABELS[obj[key]] if key in obj else " • "+key+": NOT_RUN.")
    rows+=["","2. Prerechizite fizice / native"]
    if kind=="linux":
        p=obj.get("disposable_profile");iso=obj.get("isolation")
        rows.append(" • Profil fixture privat, owner/lock-uri și cleanup observate; STOP live nemăsurat." if exact(p,PROFILE_OK) else
                    " • Profil/lock-uri fixture: HOLD sau NOT_RUN; niciun profil live calificat.")
        if type(iso) is dict and iso.get("namespace")=="ISOLATED_TRANSIENT_SNAPSHOT":
            rows.append(" • Namespace tranzitorie: numai lo, fără rută externă și contoare zero; copilul a ieșit.")
            rows.append(" • Adresă loopback observată, funcția netestată." if iso["loopback"]=="ADDRESS_OBSERVED_FUNCTION_NOT_TESTED"
                        else " • HOLD: fără adresă loopback configurată observată.")
        else:rows.append(" • Izolare și loopback: NOT_PROVEN.")
        rows.append(" • Windows native DACL/consolă/stocare: NOT_RUN.")
    else:
        n=obj.get("windows_target")
        if type(n) is dict:
            rows.extend(" • "+LABELS[n[k]] for k in NATIVE_FIELDS)
        else:rows.append(" • "+LABELS.get(n,"Windows native: NOT_RUN (nu există observație furnizată)."))
        rows.append(" • Profil nou de produs, DACL/owner/lock-uri: NOT_RUN; nu a fost creat.")
        rows.append(" • Egress și loopback: NOT_PROVEN. Browser curat: NOT_RUN.")
    # Prefer the visible nearest blocker over a stale producer next hint.
    first="prerequisites" if kind=="linux" else "runtime"
    action=nexts[obj["next"]]
    if obj[first].startswith("HOLD_"):action=LABELS[obj[first]]
    elif obj.get("verifier","").startswith("HOLD_"):action="Folosește verificatorul exact revizuit, fără cache Python."
    elif obj.get("source","").startswith("HOLD_"):
        action=("Furnizează/reverifică pachetul istoric exact și manifestul, separat de profilul real.")
    rows+=["","3. Următorul pas (fără pornire)"," • "+action,
           " • STOP/ledger/persistență live, pairing, listener și închidere: NOT_RUN.",
           "Rezultat: HOLD_CURRENT_START | OPERATIONAL_AUTHORITY_FALSE"]
    return "\n".join(rows)


def demo_report(kind):
    if kind=='linux':
        return {**LINUX_BASE,'status':'HOLD_CURRENT_START','next':'SEPARATELY_QUALIFY_REUSABLE_NO_EGRESS_HOST_WITH_CONFIGURED_LOOPBACK_AND_CLEAN_BROWSER',
            **{k:values[0] for k,values in L_FIELDS.items()},'disposable_profile':dict(PROFILE_OK),
            'isolation':{**ISO_OK,'loopback':'HOLD_NO_CONFIGURED_LOOPBACK_ADDRESS_OBSERVED'}}
    return {**WINDOWS_BASE,'status':'HOLD_CURRENT_START','next':'RUN_SAME_READ_ONLY_COMMAND_IN_NON_ELEVATED_WINDOWS_CMD',
        **{k:values[0] for k,values in W_FIELDS.items()},'windows_target':'NOT_RUN_WINDOWS_NATIVE_TARGET_REQUIRED'}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    p.add_argument("--platform",required=True,choices=("linux","windows"))
    p.add_argument("--demo",action="store_true",help="fixed synthetic example, not a measurement")
    args=p.parse_args(argv)
    try:
        if args.demo:
            print(render(args.platform,demo_report(args.platform),synthetic=True));return 3
        raw=sys.stdin.buffer.read(MAX_INPUT+1)
        need(0<len(raw)<=MAX_INPUT)
        obj=json.loads(raw.decode("utf-8","strict"),object_pairs_hook=unique)
        print(render(args.platform,obj))
    except Exception:
        print("START_HOLD | HOLD_READINESS_INPUT | raport necunoscut sau invalid; nicio informație brută afișată.")
    return 3


if __name__=="__main__":raise SystemExit(main())
