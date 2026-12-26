"""NZ414 parser-only qualification; no Gitleaks binary, process or Git scan.

For the exact official config oracle, supply the already retrieved, byte-pinned
public v8.30.1 TOML using NZ414_TAGGED_TOML in the isolated test environment.
This is a test-only source file read, not a manifest runtime path or downloader.
Absent bytes => exact-config-dependent cases explicitly SKIP, never fabricated.
"""
from dataclasses import asdict,replace,FrozenInstanceError
import hashlib
import json
import os
from pathlib import Path
import tomllib
import unittest

import gitleaks_effective_rules as g

CONFIG_SHA="e163e53b9e7e8a8511e77271e2b323ed057759542a6d988258afe3a1fa329caf"
RULE_SHA="a9658f4a8415de198728c0acf252261fc5f86f59e6992e5f9321fc79c0a4a9cf"
DESC_SHA="76d54dd44f6db50c0ae0e032730a032c0bb976c9b11b6f56f8bc74575f4443df"
EXE_SHA="17157e2ee8b76fc8b1d8bee607a250e34b8a8023c8bc81822d4b5ee4d78fcb7c"
PRIVATE="SYNTHETIC_PRIVATE_SENTINEL_DO_NOT_ECHO"


def h(label):return hashlib.sha256(label.encode("ascii")).hexdigest()


def object_digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,separators=(",",":"),
                         allow_nan=False).encode("utf-8")).hexdigest()


def encode(value):
    return json.dumps(value,ensure_ascii=True,separators=(",",":")).encode("utf-8")


class PublicConfig(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path=os.environ.get("NZ414_TAGGED_TOML")
        if not path:raise unittest.SkipTest("Exact official tagged TOML not supplied")
        with Path(path).open("rb") as stream:cls.raw=stream.read(100*1024+1)
        if len(cls.raw)!=97731 or hashlib.sha256(cls.raw).hexdigest()!=CONFIG_SHA:
            raise AssertionError("official config pin mismatch")
        cls.config=g.validate_config(cls.raw)


class Fixture:
    def __init__(self,config,positive=True):
        self.config=config
        empty=hashlib.sha256(b"").hexdigest()
        self.pins=g.TrustedPins(1,"SYNTHETIC_FIXTURE_ONLY",config,
            g.ArtifactPin(EXE_SHA,22575104,"1"*32),
            g.ArtifactPin(CONFIG_SHA,97731,"2"*32),
            g.ArtifactPin(empty,0,"3"*32),g.ArtifactPin(empty,0,"4"*32),
            g.ArtifactPin(h("synthetic git bytes"),10000,"5"*32),
            g.ArtifactPin(h("synthetic bootstrap bytes"),1000,"6"*32),
            h("synthetic dependency inventory"),h("synthetic staging identity"))
        a,b="a"*40,"b"*40
        commits=(g.CommitPin(a,"c"*40),g.CommitPin(b,"d"*40))
        files=(g.FilePin(a,"fixture/negative.txt",h("benign file one"),100,10),
               g.FilePin(a,"fixture/positive.txt",h("benign file two"),100,10),
               g.FilePin(b,"fixture/positive.txt",h("benign file three"),100,10))
        findings=(g.ExpectedFinding(a,"fixture/positive.txt",config.ordered_rules[0].rule_id,2,2,1,9),
                  g.ExpectedFinding(b,"fixture/positive.txt",config.ordered_rules[1].rule_id,4,4,2,10)) if positive else ()
        negatives=(g.NegativeSentinel(a,"fixture/negative.txt",1),
                   g.NegativeSentinel(a,"fixture/positive.txt",3),
                   g.NegativeSentinel(b,"fixture/positive.txt",3))
        self.fixture=self.pin_fixture(g.FixtureInventory(1,"SYNTHETIC_FIXTURE_ONLY","7"*32,
            "8"*32,"9"*32,"0"*64,commits,files,findings,negatives))
        self.manifest=g.build_manifest(self.pins,self.fixture) if positive else None
        self.expected=self.manifest if positive else (self.pins,self.fixture)
        self.exit_code=42 if findings else 0
        self.doc={"$schema":"https://json.schemastore.org/sarif-2.1.0.json","version":"2.1.0",
            "runs":[{"tool":{"driver":{
                "name":"gitleaks","semanticVersion":"v8.0.0",
                "informationUri":"https://github.com/gitleaks/gitleaks",
                "rules":[{"id":r.rule_id,"shortDescription":{"text":r.description}}
                         for r in config.ordered_rules]}},
                "results":[self.result(f) for f in reversed(findings)]}]}
        count=len(findings)
        terminal="WRN leaks found: "+str(count) if count else "INF no leaks found"
        self.stderr=("12:34PM INF 2 commits scanned.\n12:34PM INF scanned ~200 bytes (200 bytes) in 1.2ms\n"
                     +"12:34PM "+terminal+"\n").encode()
        self.safe=[{"local_id":object_digest([f.commit_sha,f.path,f.rule_id,f.start_line])[:32],
                    "rule_id":f.rule_id} for f in findings]
        self.witness=self.make_witness()

    @staticmethod
    def pin_fixture(f):
        obj=asdict(f);del obj["inventory_sha256"]
        return replace(f,inventory_sha256=object_digest(obj))

    @staticmethod
    def result(f):
        return {"message":{"text":PRIVATE},"ruleId":f.rule_id,
            "locations":[{"physicalLocation":{"artifactLocation":{"uri":f.path},
                "region":{"startLine":f.start_line,"endLine":f.end_line,
                          "startColumn":f.start_column,"endColumn":f.end_column,
                          "snippet":{"text":PRIVATE}}}}],
            "partialFingerprints":{"commitSha":f.commit_sha,"email":PRIVATE,
                "author":PRIVATE,"date":PRIVATE,"commitMessage":PRIVATE},
            "properties":{"tags":[PRIVATE]}}

    def safe_digest(self):
        return object_digest({"fixture_sha256":self.fixture.inventory_sha256,
                              "rule_inventory_sha256":RULE_SHA,"findings":self.safe})

    def make_witness(self,raw=None,stderr=None):
        if self.manifest is None:return None
        raw=encode(self.doc) if raw is None else raw
        stderr=self.stderr if stderr is None else stderr
        ids=tuple(x.object_id for x in (self.pins.executable,self.pins.toml,self.pins.empty_ignore,
                                      self.pins.empty_git_config,self.pins.git,self.pins.bootstrap))
        return g.HostWitness(scope="SYNTHETIC_ONLY",manifest_sha256=self.manifest.manifest_sha256,
            fixture_sha256=self.fixture.inventory_sha256,run_id=self.fixture.run_id,
            execution_evidence_sha256=h("execution witness"),cleanup_evidence_sha256=h("cleanup witness"),
            egress_evidence_sha256=h("egress witness"),coverage_evidence_sha256=h("coverage witness"),
            stdout_bytes=len(raw),stderr_bytes=len(stderr),exit_code=self.exit_code,
            sanitized_sha256=self.safe_digest(),before_exe_id=self.pins.executable.object_id,
            after_exe_id=self.pins.executable.object_id,before_artifact_ids=ids,after_artifact_ids=ids,
            before_staging_sha256=self.pins.staging_sha256,after_staging_sha256=self.pins.staging_sha256,
            effective_rules_sha256=CONFIG_SHA,immutable_inputs=True,exact_argv_environment=True,
            override_absent=True,source_ignore_absent=True,cwd_ignore_absent=True,
            baseline_absent=True,git_config_isolated=True,no_remote_or_alternates=True,
            no_hooks_submodules_attributes_external_diff=True,no_partial_or_reparse=True,
            no_credentials_or_proxy=True,full_fixture_observed=True,bounds_enforced=True,
            egress_before=True,egress_after=True,root_exit=True,descendants_idle=True,
            stdout_eof=True,stderr_eof=True,job_closed=True,stopped=False,timed_out=False)


    def report(self,**kwargs):
        raw=encode(self.doc)
        args=dict(bounded_bytes=raw,exit_code=self.exit_code,expected_inventory=self.expected,
                  expected_findings=self.fixture.findings,stderr_bytes=self.stderr,
                  host_witness=self.make_witness(raw))
        args.update(kwargs)
        return g.parse_report(**args)


class ConfigTests(PublicConfig):
    def assert_hold(self,call,*args,reason=None):
        with self.assertRaises(g.Hold) as err:call(*args)
        if reason:self.assertEqual(err.exception.reason,reason)
        self.assertNotIn(PRIVATE,str(err.exception))

    def test_exact_official_config_strict_parse_222_inventory_and_description_pins(self):
        independent=tomllib.loads(self.raw.decode("utf-8"))
        ids=[r["id"] for r in independent["rules"]]
        desc=[[r["id"],r["description"]] for r in independent["rules"]]
        self.assertEqual(len(ids),222);self.assertEqual(len(set(ids)),222)
        self.assertEqual(object_digest(ids),RULE_SHA)
        self.assertEqual(object_digest(sorted(ids)),RULE_SHA)
        self.assertEqual(object_digest(desc),DESC_SHA)
        self.assertEqual(self.config.config_sha256,CONFIG_SHA)
        self.assertEqual(self.config.ordered_ids_sha256,RULE_SHA)
        self.assertEqual(self.config.sorted_ids_sha256,RULE_SHA)
        self.assertEqual(self.config.descriptions_sha256,DESC_SHA)
        self.assertEqual([(r.rule_id,r.description) for r in self.config.ordered_rules],
                         [tuple(r) for r in desc])

    def test_pin_changed_bytes_oversize_and_invalid_type_refused(self):
        self.assert_hold(g.validate_config,self.raw[:-1],reason="CONFIG_PIN")
        self.assert_hold(g.validate_config,self.raw+b"\n",reason="CONFIG_PIN")
        self.assert_hold(g.validate_config,b"x"*(100*1024+1),reason="LIMIT")
        self.assert_hold(g.validate_config,self.raw.decode(),reason="LIMIT")

    def test_strict_toml_duplicate_key_and_malformed_utf8(self):
        raw=self.raw.replace(b'id = "1password-secret-key"',
                             b'id = "1password-secret-key"\nid = "duplicated"',1)
        self.assert_hold(g._parse_declared,raw,reason="CONFIG_SCHEMA")
        self.assert_hold(g._parse_declared,b"\xff",reason="CONFIG_SCHEMA")
        self.assert_hold(g._parse_declared,b"[[rules]\n",reason="CONFIG_SCHEMA")

    def test_duplicate_rule_ids_rejected_not_overwritten(self):
        raw=self.raw.replace(b'id = "1password-service-account-token"',
                             b'id = "1password-secret-key"',1)
        self.assert_hold(g._parse_declared,raw,reason="RULE_INVENTORY")
        self.assert_hold(g.validate_config,raw,reason="CONFIG_PIN")

    def test_extension_skipreport_baseline_unknown_suppression_refused(self):
        for insert in (b"\n[extend]\nuseDefault = true\n",b"\n[extend]\npath = 'other.toml'\n",
                       b"\n[extend]\nurl = 'https://invalid.example'\n",
                       b"\n[extends]\nuseDefault = true\n"):
            self.assert_hold(g._parse_declared,self.raw+insert,reason="CONFIG_SCHEMA")
        for field in (b"skipReport = true",b"baseline = 'x'",b"enabled = false",b"unknown = true"):
            raw=self.raw.replace(b'id = "1password-secret-key"',
                                 b'id = "1password-secret-key"\n'+field,1)
            self.assert_hold(g._parse_declared,raw,reason="CONFIG_SCHEMA")
        # A syntactically valid modification of approved allowlists still
        # cannot pass the byte pin; structural parse is not authority.
        self.assert_hold(g.validate_config,self.raw.replace(b"gitleaks config",b"gitleaks xonfig",1),
                         reason="CONFIG_PIN")


class ManifestReportTests(PublicConfig):
    def fixture(self,positive=True):return Fixture(self.config,positive)

    def assert_hold(self,f,reason=None,**changes):
        e=f.report(**changes)
        self.assertEqual(e.status,"HOLD")
        if reason:self.assertEqual(e.reason,reason)
        self.assertIsNone(e.finding_count);self.assertEqual(e.findings,())
        self.assertFalse(e.operational_authority);self.assertFalse(e.real_execution_verified)
        self.assertNotIn(PRIVATE,repr(e))
        return e

    def test_fixed_exact_argv_no_shell_environment_and_identity(self):
        f=self.fixture();m=f.manifest
        expected=("@PINNED_EXE@","git","--config","@PINNED_TOML@",
            "--gitleaks-ignore-path","@PINNED_EMPTY_IGNORE_FILE@","--ignore-gitleaks-allow",
            "--redact=100","--no-banner","--no-color","--log-level","info",
            "--report-format","sarif","--report-path","-","--exit-code","42",
            "--timeout","60","--max-target-megabytes","0","--max-decode-depth","5",
            "--max-archive-depth","0","@FIXED_REPO@")
        self.assertEqual(m.argv,expected);self.assertFalse(m.shell)
        self.assertEqual(m.cwd,"@FIXED_CWD@")
        self.assertEqual(dict(m.environment),{"PATH":"@PINNED_GIT_BIN_DIR@","HOME":"@ISOLATED_HOME@",
            "USERPROFILE":"@ISOLATED_HOME@","TEMP":"@ISOLATED_TEMP@","TMP":"@ISOLATED_TEMP@",
            "GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"@PINNED_EMPTY_GIT_GLOBAL_CONFIG@",
            "GIT_CONFIG_COUNT":"0","GIT_TERMINAL_PROMPT":"0","GIT_OPTIONAL_LOCKS":"0",
            "GIT_NO_REPLACE_OBJECTS":"1"})
        self.assertEqual((m.wall_seconds,m.job_bytes,m.processes,m.stdout_cap,m.stderr_cap),
                         (90,512*1024**2,8,1024**2,65536))
        self.assertEqual(m,g.build_manifest(f.pins,f.fixture))
        v=asdict(m);del v["manifest_sha256"]
        self.assertEqual(m.manifest_sha256,object_digest(v))
        with self.assertRaises(FrozenInstanceError):m.shell=True

    def test_manifest_no_unapproved_extra_flags_environment_path_shell(self):
        f=self.fixture();m=f.manifest
        for changes in (dict(argv=m.argv+("--baseline-path","x")),
                        dict(argv=m.argv+("--enable-rule","some-rule")),
                        dict(argv=m.argv+("--log-opts","--all")),
                        dict(argv=m.argv+("--diagnostics","http")),
                        dict(argv=("evil.exe",*m.argv[1:])),dict(cwd="C:/unapproved"),
                        dict(shell=True),dict(environment=m.environment+(("GITLEAKS_CONFIG","evil"),)),
                        dict(environment=m.environment+(("HTTP_PROXY","evil"),)),
                        dict(environment=m.environment+(("GIT_CONFIG_PARAMETERS","evil"),)),
                        dict(operational_authority=True)):
            self.assert_hold(f,"MANIFEST",expected_inventory=replace(m,**changes))
        self.assertFalse(m.operational_authority)

    def test_pins_unknown_git_bootstrap_rule_and_nonempty_ignore(self):
        f=self.fixture()
        for changes in (dict(executable=replace(f.pins.executable,size=22575105)),
                        dict(executable=replace(f.pins.executable,sha256=h("archive digest not exe"))),
                        dict(toml=replace(f.pins.toml,sha256=h("different toml"))),
                        dict(empty_ignore=replace(f.pins.empty_ignore,size=1)),
                        dict(empty_git_config=replace(f.pins.empty_git_config,sha256=h("config override"))),
                        dict(git=None),dict(bootstrap=None),dict(dependencies_sha256=None),
                        dict(scope="LIVE"),dict(staging_sha256="0"*64)):
            with self.assertRaises(g.Hold):
                g.build_manifest(replace(f.pins,**changes),f.fixture)
        changed=replace(f.config,ordered_rules=tuple(reversed(f.config.ordered_rules)))
        with self.assertRaises(g.Hold):
            g.build_manifest(replace(f.pins,config=changed),f.fixture)

    def test_fixture_inventory_bound_shape_digest_duplicate_path_and_negative(self):
        f=self.fixture();v=f.fixture
        for changes in (dict(inventory_sha256="f"*64),dict(files=(*v.files,v.files[-1])),
                        dict(files=(replace(v.files[0],path="../other.txt"),*v.files[1:])),
                        dict(files=(replace(v.files[0],path="https://invalid.example/x.txt"),*v.files[1:])),
                        dict(files=(replace(v.files[0],path="fixture/.gitleaksignore"),*v.files[1:])),
                        dict(files=(replace(v.files[0],size=1024**2+1),*v.files[1:])),
                        dict(commits=(v.commits[0],v.commits[0])),dict(commits=v.commits*5),
                        dict(negatives=()),dict(findings=()),dict(files=v.files*22)):
            candidate=replace(v,**changes)
            if "inventory_sha256" not in changes:candidate=f.pin_fixture(candidate)
            with self.assertRaises(g.Hold):g.build_manifest(f.pins,candidate)
        # Negative sentinel cannot overlap the independently expected finding.
        n=g.NegativeSentinel(v.findings[0].commit_sha,v.findings[0].path,v.findings[0].start_line)
        candidate=f.pin_fixture(replace(v,negatives=(n,)))
        with self.assertRaises(g.Hold):g.build_manifest(f.pins,candidate)

    def test_positive_report_actual_sarif_version_and_opaque_ids_only(self):
        f=self.fixture()
        e=f.report()
        self.assertEqual((e.status,e.reason,e.parser_match,e.finding_count),
                         ("SYNTHETIC_MATCH","SYNTHETIC_MATCH",True,2))
        self.assertEqual(e.rule_inventory_sha256,RULE_SHA)
        self.assertEqual([asdict(x) for x in e.findings],f.safe)
        self.assertFalse(e.operational_authority);self.assertFalse(e.real_execution_verified)
        data=encode(asdict(e))
        for x in (PRIVATE,"fixture/positive.txt","partialFingerprints","email","commitMessage","snippet"):
            self.assertNotIn(x.encode(),data)
        self.assertNotIn(("a"*40).encode(),data)
        self.assertEqual(e,f.report())

    def test_clean_negative_only_parser_exit_zero_no_host_qualification(self):
        f=self.fixture(False)
        e=self.assert_hold(f,"HOST_EVIDENCE_REQUIRED")
        self.assertTrue(e.parser_match)
        with self.assertRaises(g.Hold):g.build_manifest(f.pins,f.fixture)
        self.assert_hold(f,"EXIT_MISMATCH",exit_code=42)

    def test_missing_cleanup_egress_and_other_host_witness_hold(self):
        f=self.fixture()
        self.assertTrue(self.assert_hold(f,"HOST_EVIDENCE_REQUIRED",host_witness=None).parser_match)
        for key in ("egress_before","egress_after","descendants_idle","root_exit","job_closed",
                    "stdout_eof","stderr_eof","immutable_inputs","exact_argv_environment",
                    "override_absent","source_ignore_absent","cwd_ignore_absent","baseline_absent",
                    "git_config_isolated","no_remote_or_alternates",
                    "no_hooks_submodules_attributes_external_diff","no_partial_or_reparse",
                    "no_credentials_or_proxy","full_fixture_observed","bounds_enforced"):
            self.assertTrue(self.assert_hold(f,"HOST_UNKNOWN",
                host_witness=replace(f.witness,**{key:None})).parser_match)
        for key in ("stopped","timed_out"):
            self.assert_hold(f,"HOST_UNKNOWN",host_witness=replace(f.witness,**{key:True}))

    def test_host_witness_exact_manifest_run_identity_and_no_self_attestation(self):
        f=self.fixture()
        for change in (dict(manifest_sha256=h("other manifest")),dict(fixture_sha256=h("other fixture")),
                       dict(run_id="1"*32),dict(exit_code=0),dict(stdout_bytes=1),dict(stderr_bytes=1),
                       dict(sanitized_sha256=h("raw report hash forbidden")),
                       dict(after_exe_id="f"*32),dict(egress_evidence_sha256=None),
                       dict(egress_evidence_sha256=f.witness.cleanup_evidence_sha256),dict(scope="REAL")):
            self.assert_hold(f,"HOST_BINDING",host_witness=replace(f.witness,**change))
        self.assert_hold(f,"HOST_BINDING",host_witness={"egress_before":True,"cleanup":True})

    def test_independent_before_after_all_artifact_identity_and_effective_rules(self):
        f=self.fixture()
        ids=f.witness.before_artifact_ids
        for changes in (dict(before_artifact_ids=ids[:-1]),
                        dict(after_artifact_ids=(*ids[:-1],"a"*32)),
                        dict(before_staging_sha256=h("wrong staging")),
                        dict(after_staging_sha256=h("changed staging")),
                        dict(effective_rules_sha256=h("embedded rules not proof")),
                        dict(effective_rules_sha256=None)):
            self.assert_hold(f,"HOST_BINDING",host_witness=replace(f.witness,**changes))

    def test_unexpected_stderr_warnings_errors_partial_and_bounds(self):
        f=self.fixture()
        for stderr in (b"",f.stderr+b"12:34PM ERR synthetic failure\n",
                       f.stderr.replace(b"leaks found: 2",b"2 leaks found in partial scan"),
                       f.stderr.replace(b"leaks found: 2",b"leaks found: 3"),
                       f.stderr.replace(b"2 commits scanned.",b"1 commits scanned."),
                       f.stderr.replace(b"scanned ~200",b"partial scan ~200"),
                       f.stderr+b"x"*65536,b"\xff",f.stderr[:-1]):
            self.assert_hold(f,"STDERR",stderr_bytes=stderr)
        raw=f.stderr.replace(b"\n",b"\r\n")
        e=f.report(stderr_bytes=raw,host_witness=f.make_witness(stderr=raw))
        self.assertEqual(e.status,"SYNTHETIC_MATCH")

    def test_actual_sarif_header_single_run_and_exact_source_reporter_version(self):
        for change in ("two runs","zero runs","wrong schema","wrong version","tool version","extra key","URL"):
            f=self.fixture();driver=f.doc["runs"][0]["tool"]["driver"]
            if change=="two runs":f.doc["runs"].append(f.doc["runs"][0])
            elif change=="zero runs":f.doc["runs"]=[]
            elif change=="wrong schema":f.doc["$schema"]="https://invalid.example/schema.json"
            elif change=="wrong version":f.doc["version"]="2.0"
            elif change=="tool version":driver["semanticVersion"]="8.30.1"
            elif change=="extra key":driver["extensions"]=[]
            else:driver["informationUri"]="https://invalid.example/report"
            self.assert_hold(f)

    def test_rule_inventory_duplicate_reorder_description_unknown_and_limit(self):
        for kind in ("duplicate","reorder","description","unknown","missing","oversize"):
            f=self.fixture();rules=f.doc["runs"][0]["tool"]["driver"]["rules"]
            if kind=="duplicate":rules[1]=rules[0]
            elif kind=="reorder":rules[0],rules[1]=rules[1],rules[0]
            elif kind=="description":rules[0]["shortDescription"]["text"]=PRIVATE
            elif kind=="unknown":rules[0]["id"]="unknown-rule"
            elif kind=="missing":rules.pop()
            else:rules.extend([rules[0]]*300)
            self.assert_hold(f,"LIMIT" if kind=="oversize" else "REPORT_INVENTORY")

    def test_wrong_rule_location_commit_and_duplicate_findings(self):
        for kind in ("rule","unknown rule","path","URL","line","columns","commit","extra","missing","duplicate"):
            f=self.fixture();results=f.doc["runs"][0]["results"];r=results[0]
            loc=r["locations"][0]["physicalLocation"]
            if kind=="rule":r["ruleId"]=f.config.ordered_rules[0].rule_id
            elif kind=="unknown rule":r["ruleId"]="unknown-rule"
            elif kind=="path":loc["artifactLocation"]["uri"]="fixture/negative.txt"
            elif kind=="URL":loc["artifactLocation"]["uri"]="https://invalid.example/x.txt"
            elif kind=="line":loc["region"]["startLine"]=5
            elif kind=="columns":loc["region"]["endColumn"]=11
            elif kind=="commit":r["partialFingerprints"]["commitSha"]="f"*40
            elif kind=="extra":results.append(Fixture.result(f.fixture.findings[0]))
            elif kind=="missing":results.pop()
            else:results[1]=results[0]
            self.assert_hold(f,"REPORT_FINDINGS")

    def test_result_unknown_fields_nulls_bool_and_nested_location_limit(self):
        for kind in ("unknown","locations","bool","null","tags","snippet"):
            f=self.fixture();r=f.doc["runs"][0]["results"][0]
            region=r["locations"][0]["physicalLocation"]["region"]
            if kind=="unknown":r["fingerprint"]=PRIVATE
            elif kind=="locations":r["locations"]*=2
            elif kind=="bool":region["startLine"]=True
            elif kind=="null":r["message"]["text"]=None
            elif kind=="tags":r["properties"]["tags"]=[PRIVATE]*65
            else:region["snippet"]["text"]=PRIVATE*1000
            self.assert_hold(f)

    def test_exit_mismatch_error_nonzero_and_empty_report(self):
        f=self.fixture()
        for code in (0,1,2,-1,True,None):
            self.assert_hold(f,"EXIT_MISMATCH",exit_code=code)
        f.doc["runs"][0]["results"]=[]
        self.assert_hold(f,"EXIT_MISMATCH")

    def test_result_caps_and_oversized_raw(self):
        f=self.fixture()
        f.doc["runs"][0]["results"]*=501
        raw=encode(f.doc)
        self.assert_hold(f,"LIMIT",bounded_bytes=raw)
        self.assert_hold(f,"LIMIT",bounded_bytes=b"x"*(1024**2+1))

    def test_expected_findings_not_redefined_from_result(self):
        f=self.fixture()
        other=(replace(f.fixture.findings[0],start_line=3,end_line=3),f.fixture.findings[1])
        self.assert_hold(f,"FIXTURE",expected_findings=other)
        self.assert_hold(f,"FIXTURE",expected_findings=())
        self.assert_hold(f,"FIXTURE",expected_findings=list(f.fixture.findings))

    def test_duplicate_json_keys_invalid_unicode_nonfinite_and_depth(self):
        f=self.fixture()
        good=encode(f.doc)
        for raw in (b'{"version":"2.1.0","version":"2.1.0"}',
                    b'{"value":NaN}',b'{"value":1.5}',b'{"value":Infinity}',
                    b'\xff',good[:-1],b"["*17+b"0"+b"]"*17,
                    b'{"value":99999999999999999999999}'):
            e=self.assert_hold(f,bounded_bytes=raw)
            self.assertFalse(e.parser_match)


class StandaloneTests(unittest.TestCase):
    def test_unavailable_exact_config_not_fabricated(self):
        with self.assertRaises(g.Hold) as err:g.validate_config(b"[[rules]]\nid='synthetic'")
        self.assertEqual(err.exception.reason,"CONFIG_PIN")
        with self.assertRaises(g.Hold):g._parse_declared(b"[[rules]]\nid='synthetic'")
    def test_bad_manifest_no_observation_or_raw_echo(self):
        e=g.parse_report(PRIVATE.encode(),42,{"synthetic":PRIVATE},())
        self.assertEqual((e.status,e.reason,e.parser_match),("HOLD","MANIFEST",False))
        self.assertIsNone(e.finding_count)
        self.assertNotIn(PRIVATE,repr(e))


if __name__=="__main__":unittest.main()
