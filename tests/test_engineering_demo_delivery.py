"""NZ478 portable actual ISA receipt fixture, not operational authority.

The explicit capture flag is set only by a separate disposable test harness.
Normal tests never write or replace the checked-in sample.
"""
from contextlib import ExitStack
from copy import deepcopy
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
import unittest
from unittest.mock import patch

import execution_authority as auth
import safe_artifacts as safe
import security_control as sc
import test_isa_report_evidence as prior

EXAMPLE = Path(__file__).resolve().parents[1] / "docs/examples/nz478-engineering-demo"
CAPTURE_SAMPLE = False
NAMES = ("parameters.json", "wind.csv", "report.md")
PARAMS = {"altitudes_m":[0,1000,2000],"wind_ms":[5,7,9],"area_m2":10,"cp":.4}
EXPECTED = (
    {"altitude_m":0,"wind_ms":5,"temperature_k":288.15,"pressure_pa":101325,"density_kg_m3":1.22500,"gross_power_kw":.30625},
    {"altitude_m":1000,"wind_ms":7,"temperature_k":281.65,"pressure_pa":89874.56,"density_kg_m3":1.11164,"gross_power_kw":.76259},
    {"altitude_m":2000,"wind_ms":9,"temperature_k":275.15,"pressure_pa":79495.20,"density_kg_m3":1.00649,"gross_power_kw":1.46746},
)
TOLERANCES = {"temperature_k":.02,"pressure_pa":1,"density_kg_m3":.00002,"gross_power_kw":.0001}
HEADER = ("altitude_m","temperature_k","pressure_pa","density_kg_m3","wind_ms","gross_power_kw","data_type")
CLAIM = ("Exemplu ingineresc sintetic: trei scenarii ISA cu viteze de vânt presupuse; "
         "estimare de putere brută, nu măsurători, performanță reală sau recomandare de turbină. "
         "În acest fixture s-au executat numai calculul ISA și raportul selectat, nu recuperarea după eroare.")


def need(ok):
    if not ok: raise ValueError("portable_sample_mismatch")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact_json(raw):
    def pairs(items):
        d={}
        for k,v in items:
            need(k not in d);d[k]=v
        return d
    def bad(_):raise ValueError("nonfinite")
    return json.loads(raw.decode("utf-8","strict"),object_pairs_hook=pairs,parse_constant=bad)


def numeric_data(files):
    need(type(files) is dict and set(files)==set(NAMES))
    need(all(type(v) is bytes and 0<len(v)<=65536 for v in files.values()))
    parsed=exact_json(files["parameters.json"])
    need(type(parsed) is dict and list(parsed)==list(PARAMS)
         and files["parameters.json"]==json.dumps(PARAMS,indent=2).encode("utf-8"))
    rows=list(csv.DictReader(io.StringIO(files["wind.csv"].decode("utf-8","strict"),newline=""),strict=True))
    need(len(rows)==3 and all(tuple(r)==HEADER for r in rows))
    report=files["report.md"].decode("utf-8","strict")
    need("MODEL_ASSUMPTIONS_NOT_MEASURED" in report and "UNCONFIRMED. Fără verdict pass eligibil." in report
         and "Altitudine geopotențială ISA (nu AGL)" in report
         and "Vânt presupus · Arie (m²): 10 · Cp: 0.4" in report
         and "Rânduri totale: 3 · afișate: 3 · omise: 0" in report
         and "| Altitudine (m) | T (K) | Presiune (Pa) | Densitate (kg/m³) | Vânt (m/s) | Putere brută (kW) |" in report
         and "UNSUPPORTED_" not in report and CLAIM in report)
    observed=[];deltas=[]
    for row,reference in zip(rows,EXPECTED,strict=True):
        need(row["data_type"]=="assumed")
        actual={k:float(row[k]) for k in reference}
        need(all(math.isfinite(v) for v in actual.values()))
        need(actual["altitude_m"]==reference["altitude_m"] and actual["wind_ms"]==reference["wind_ms"])
        delta={k:actual[k]-reference[k] for k in TOLERANCES}
        need(all(abs(v)<=TOLERANCES[k] for k,v in delta.items()))
        need("| "+" | ".join(row[k] for k in HEADER[:-1])+" |" in report)
        observed.append(actual);deltas.append(delta)
    for name in ("parameters.json","wind.csv"):
        need(name+" · SHA-256 "+sha(files[name]) in report)
    return observed,deltas


def metadata(files,receipts):
    observed,deltas=numeric_data(files)
    return {"schema":"nz478_portable_engineering_fixture_v1",
            "scope":"SYNTHETIC_OFFLINE_FIXTURE", "operational_authority":False,
            "scientific_validation":"UNCONFIRMED","evidence_status":"MODEL_ASSUMPTIONS_NOT_MEASURED",
            "terminal_status":"completed_unreviewed","model_calls":0,"actual_measurements":False,
            "parameters":PARAMS,
            "reference":{"method":"Independent literal standard troposphere and assumed gross wind power reference",
                         "constants":{"T0_K":288.15,"p0_Pa":101325,"g_m_s2":9.80665,
                                      "R_J_kg_K":287.05287,"lapse_K_m":.0065},
                         "rows":list(EXPECTED),"absolute_tolerances":TOLERANCES},
            "observed_rows":observed,"observed_minus_reference":deltas,
            "files":{name:{"bytes":len(files[name]),"sha256":sha(files[name])} for name in NAMES},
            "synthetic_receipts":receipts,
            "verification_scope":"Actual original fixture receipt/file identities and downloads verified at generation; portable verification checks bytes and arithmetic, not an independent persistent ledger or scientific verdict."}


def verify_bundle(files,manifest):
    """Fixed names only; manifest may not select paths or execute anything."""
    need(type(manifest) is dict and type(manifest.get("synthetic_receipts")) is dict)
    rec=manifest["synthetic_receipts"]
    need(set(rec)=={"isa","finish"})
    report=files["report.md"].decode("utf-8","strict")
    for role,expected_kind,names in (("isa","isa",("action.json","parameters.json","result.txt","wind.csv")),
                                     ("finish","finish",("action.json","report.md"))):
        receipt=rec[role]
        need(type(receipt) is dict and set(receipt)=={"action_id","execution_id","kind","role","terminal_state",
             "record_sha256","all_file_identities_verified","files","downloaded_portable_names"})
        aid=receipt["action_id"]
        need(type(aid) is str and re.fullmatch("[a-f0-9]{32}",aid) is not None
             and type(receipt["execution_id"]) is str and re.fullmatch("[a-f0-9]{32}",receipt["execution_id"]) is not None
             and type(receipt["record_sha256"]) is str and re.fullmatch("[a-f0-9]{64}",receipt["record_sha256"]) is not None
             and receipt["kind"]==expected_kind and receipt["role"]==("evidence" if role=="isa" else "report")
             and receipt["terminal_state"]=="succeeded" and receipt["all_file_identities_verified"] is True)
        portable=("parameters.json","wind.csv") if role=="isa" else ("report.md",)
        need(receipt["downloaded_portable_names"]==list(portable))
        rows=receipt["files"]
        need(type(rows) is list and len(rows)==len(names))
        seen=set()
        for row in rows:
            need(type(row) is dict and set(row)=={"path","bytes","sha256"}
                 and type(row["bytes"]) is int and 0<row["bytes"]<=65536
                 and type(row["sha256"]) is str and re.fullmatch("[a-f0-9]{64}",row["sha256"]) is not None)
            path=row["path"]
            need(type(path) is str and path in {"steps/"+aid+"/"+name for name in names} and path not in seen)
            seen.add(path);name=path.rsplit("/",1)[1]
            if name in portable:
                need(row["bytes"]==len(files[name]) and row["sha256"]==sha(files[name]))
            if role=="isa":need(path+" · SHA-256 "+row["sha256"] in report)
        need(seen=={"steps/"+aid+"/"+name for name in names})
    need(rec["isa"]["action_id"]!=rec["finish"]["action_id"]
         and rec["isa"]["execution_id"]!=rec["finish"]["execution_id"])
    need(json.dumps(manifest,sort_keys=True,allow_nan=False)==json.dumps(metadata(files,rec),sort_keys=True,allow_nan=False))


class DeliveryTests(unittest.TestCase):
    def test_fresh_actual_receipt_backed_demo_delivery(self):
        h=prior.ISAReportTests()
        self.addCleanup(h.doCleanups);h.setUp()
        f,ae,rt=h.f,h.ae,h.rt
        # The original provenance helper provisions its isolated synthetic
        # ledger. End its unused setup mission; new actual demo has zero
        # model budgets and no network/lab/engineering capability.
        ae.terminate(f.mid,"paused","fixture setup replaced by zero-model demo")
        m=ae.create("synthetic",mode="demo",limits={"steps":4,"local":0,"cloud":0,"tool":2,"seconds":600})
        f.mid=m["id"];f.root=ae.workspace(f.mid);ae.claim(f.mid)
        m=ae.get(f.mid)
        self.assertEqual((m["mode"],m["limits"]["local"],m["limits"]["cloud"],m["routes"]),("demo",0,0,[]))
        self.assertFalse(m["public_network"]);self.assertFalse(m["lab"])
        with ExitStack() as stack:
            invoke=stack.enter_context(patch.object(f.tools,"invoke",side_effect=AssertionError("model forbidden")))
            network=stack.enter_context(patch.object(rt,"urlopen",side_effect=AssertionError("network forbidden")))
            wind=stack.enter_context(patch.object(rt,"wind",wraps=rt.wind))
            render=stack.enter_context(patch.object(ae,"final_report",wraps=ae.final_report))
            args=rt.validate_wind(deepcopy(PARAMS));self.assertEqual(args,PARAMS)
            ident=h.actual(args)
            evidence=f.item();execution=evidence["execution_id"]
            finished,finish_execution,_,_=f.perform(f.action("finish",{"claim":CLAIM},[ident]))
            m=ae.get(f.mid);report=m["report"]
            self.assertEqual(m["status"],"completed_unreviewed")
            self.assertEqual(ae.detail(f.mid)["status"],"completed_unreviewed")
            self.assertEqual(report["evidence"],[ident])
            self.assertEqual([x["id"] for x in m["evidence"]],[ident])
            self.assertEqual((m["used"]["local"],m["used"]["cloud"]),(0,0))
            wind.assert_called_once();render.assert_called_once()
            invoke.assert_not_called();network.assert_not_called()
        files={};receipts={}
        for label,role,item,aid,eid,portable in (
            ("isa","evidence",evidence,ident,execution,("parameters.json","wind.csv")),
            ("finish","report",report,finished,finish_execution,("report.md",))):
            receipt=auth.control().result_receipt(f.mid,eid,aid,role)
            self.assertEqual(receipt["terminal_state"],"succeeded")
            self.assertEqual(receipt["record_sha256"],sc.result_record_digest(item))
            snapshots=f.tools.verified_record(m,item,role,f.root)
            self.assertEqual(set(snapshots),{row["path"] for row in receipt["files"]})
            rows=[]
            for row in receipt["files"]:
                path=row["path"];st=(f.root/path).lstat()
                self.assertEqual((st.st_dev,st.st_ino),(row["dev"],row["ino"]))
                raw=snapshots[path];self.assertEqual((len(raw),sha(raw)),(row["size"],row["sha256"]))
                rows.append({"path":path,"bytes":row["size"],"sha256":row["sha256"]})
            self.assertEqual(safe.result_folder_identity(f.root,"steps/"+aid),(receipt["folder_dev"],receipt["folder_ino"]))
            for name in portable:
                path="steps/"+aid+"/"+name
                delivered=ae.download(f.mid,path)
                self.assertEqual(delivered,snapshots[path])
                self.assertEqual(delivered,(f.root/path).read_bytes())
                files[name]=delivered
            receipts[label]={"action_id":aid,"execution_id":eid,"kind":receipt["kind"],"role":role,
                "terminal_state":receipt["terminal_state"],"record_sha256":receipt["record_sha256"],
                "all_file_identities_verified":True,"files":rows,"downloaded_portable_names":list(portable)}
        manifest=metadata(files,receipts);verify_bundle(files,manifest)
        if CAPTURE_SAMPLE:
            # One explicit test-only copy of already verified download bytes.
            # Never overwrite checked-in sample, select arbitrary paths, or
            # publish before all actual receipts and independent tolerance checks.
            self.assertTrue(all(not (EXAMPLE/name).exists() for name in (*NAMES,"verification.json")))
            for name in NAMES:
                with (EXAMPLE/name).open("xb") as out:out.write(files[name])
            with (EXAMPLE/"verification.json").open("xb") as out:
                out.write((json.dumps(manifest,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode("utf-8"))
        # Same-length tamper of the actual receipt file must prohibit download.
        p=f.root/"steps"/ident/"wind.csv";old=files["wind.csv"]
        tampered=old.replace(b"288.15",b"288.16",1)
        self.assertNotEqual(tampered,old);self.assertEqual(len(tampered),len(old));p.write_bytes(tampered)
        with self.assertRaises((sc.SecurityDenied,ValueError,OSError)):ae.download(f.mid,"steps/"+ident+"/wind.csv")
        with self.assertRaises((sc.SecurityDenied,ValueError,OSError)):ae.download(f.mid,report["path"])

    def test_portable_sample_independent_bytes_and_negative_tamper(self):
        files={name:(EXAMPLE/name).read_bytes() for name in NAMES}
        manifest=exact_json((EXAMPLE/"verification.json").read_bytes())
        verify_bundle(files,manifest)
        for name,old,new in (("wind.csv",b"288.15",b"288.16"),("report.md",b"288.15",b"288.16")):
            corrupt=dict(files);corrupt[name]=files[name].replace(old,new,1)
            self.assertNotEqual(corrupt[name],files[name])
            self.assertEqual(len(corrupt[name]),len(files[name]))
            with self.assertRaises(ValueError):verify_bundle(corrupt,manifest)
        bad=deepcopy(manifest);bad["files"]["wind.csv"]["sha256"]="0"*64
        with self.assertRaises(ValueError):verify_bundle(files,bad)
        bad=deepcopy(manifest);bad["synthetic_receipts"]["isa"]["files"][0]["path"]="../../outside"
        with self.assertRaises(ValueError):verify_bundle(files,bad)


if __name__=="__main__":
    unittest.main()
