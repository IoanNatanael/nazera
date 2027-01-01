"""Diagnostic-only synthetic log benchmark; standard-library, offline.

This does not simulate G3-PLC, physical signals, transport, firmware or packet
delivery. Values are dimensionless abstract observations, with independently
preassigned generator regime labels. Design/thresholds/splits are fixed in
this source before evaluation. No training against the holdout. One run is
one independent 12-observation trace; the unit of analysis is a run, not tick.
"""
from dataclasses import asdict, dataclass
import hashlib
import json
import random
from statistics import mean

LABELS = ("curat", "selectiv-persistent", "degradare-temporară", "congestie",
          "schimbare-rută", "ambiguu")
KNOWN = LABELS[:-1]
ANOMALIES = KNOWN[1:]
ABSTAIN = "ABȚINERE"
PREDICTIONS = KNOWN + (ABSTAIN,)
TICKS = 12
CALIBRATION_SEEDS = tuple(range(11000, 11020))
HOLDOUT_SEEDS = tuple(range(21000, 21040))
BOOTSTRAP_SEED = 31000
BOOTSTRAP_REPS = 1000
MIN_QUALITY = 6
# Predeclared toy diagnostic acceptance screen (not a deployment criterion):
# exact-cause accuracy uplift >= 5 percentage points, paired 95% interval
# above zero, clean false-alarm <=10%, coverage known >=70% and no lower
# binary anomaly recall than baseline. Thresholds not fitted on holdout.
MIN_UPLIFT = .05
MAX_FPR = .10
MIN_COVERAGE = .70


@dataclass(frozen=True)
class Tick:
    retry_index: float
    quality_index: float | None
    queue_index: float
    route_event: bool


@dataclass(frozen=True)
class Run:
    id: str
    label: str
    observations: tuple[Tick, ...]


def bounded(value):
    return round(min(1., max(0., value)), 4)


def generate(seeds):
    """Labels come from preassigned regime, never threshold/classifier output."""
    runs = []
    for group, label in enumerate(LABELS):
        for seed in seeds:
            # Distinct exact seeds per class and split; no global RNG state.
            rng = random.Random(seed*10+group)
            start = rng.randrange(2,7)
            duration = rng.randrange(2,5)
            severity = rng.uniform(.72,1.22)
            quality_bias = rng.uniform(-.10,.10)
            retry_bias = rng.uniform(-.06,.08)
            queue_bias = rng.uniform(-.08,.12)
            missing_rate = rng.choice((.03,.08,.15,.25))
            observations = []
            for t in range(TICKS):
                retry = .13 + retry_bias + rng.uniform(-.08,.12)
                quality = .80 + quality_bias + rng.uniform(-.14,.12)
                queue = .19 + queue_bias + rng.uniform(-.12,.15)
                route = rng.random() < .05
                if label == "selectiv-persistent" and t>=1:
                    retry += .40*severity
                    quality -= .43*severity
                elif label == "degradare-temporară" and start<=t<start+duration:
                    retry += .53*severity
                    quality -= .50*severity
                elif label == "congestie" and t>=2:
                    retry += .43*severity
                    queue += .47*severity
                    quality -= .07*severity
                elif label == "schimbare-rută" and start<=t<start+duration:
                    route = rng.random()<.84
                    retry += .44*severity
                    queue += .12*severity
                elif label == "ambiguu" and t>=2:
                    retry += .36*severity
                    quality -= .35*severity
                    queue += .38*severity
                    missing_rate = max(missing_rate,.40)
                # Independent nuisance spikes across all classes, not just
                # positive regimes. A missing quality observation stays None.
                if rng.random()<.07:
                    retry += .20
                    queue += .12
                    quality -= .14
                missing = rng.random()<missing_rate
                observations.append(Tick(bounded(retry),None if missing else bounded(quality),
                                         bounded(queue),route))
            runs.append(Run(f"{seed}-{group}",label,tuple(observations)))
    return tuple(runs)


def summarize(observations):
    quality=tuple(t.quality_index for t in observations if t.quality_index is not None)
    if len(quality)<MIN_QUALITY:
        return None
    return (mean(t.retry_index for t in observations),mean(quality),
            mean(t.queue_index for t in observations),sum(t.route_event for t in observations))


def baseline(observations):
    """Same inputs, fixed whole-run means and event count, no temporal alignment."""
    summary=summarize(observations)
    if summary is None:
        return ABSTAIN
    retry,quality,queue,route=summary
    if retry<.28 and quality>=.60 and queue<.45 and route<3:
        return "curat"
    if retry>=.28 and quality<.58 and queue>=.48:
        return ABSTAIN
    if retry>=.28 and queue>=.48 and quality>=.58:
        return "congestie"
    if retry>=.28 and quality<.58:
        return "selectiv-persistent"
    if retry>=.28 and route>=3:
        return "schimbare-rută"
    # This transparent baseline has a transient hypothesis for borderline
    # run-level degradation, but cannot distinguish duration reliably.
    if .28<=retry<.45 and .58<=quality<.72:
        return "degradare-temporară"
    return ABSTAIN


def candidate(observations):
    """Fixed temporal co-occurrence and duration; conflicting cues abstain."""
    if summarize(observations) is None:
        return ABSTAIN
    degraded=[]; congested=[]; rerouted=[]
    for i,t in enumerate(observations):
        if t.quality_index is not None:
            if t.retry_index>=.40 and t.quality_index<.54:
                degraded.append(i)
            if t.retry_index>=.40 and t.queue_index>=.50 and t.quality_index>=.60:
                congested.append(i)
        if t.route_event and t.retry_index>=.38:
            rerouted.append(i)
    hypotheses=[]
    if len(degraded)>=5:
        hypotheses.append("selectiv-persistent")
    elif len(degraded)>=2 and degraded[-1]-degraded[0]<=4:
        hypotheses.append("degradare-temporară")
    if len(congested)>=4:
        hypotheses.append("congestie")
    if len(rerouted)>=2:
        hypotheses.append("schimbare-rută")
    # Low-quality and high-queue co-occurrence is intentionally unresolved.
    mixed=sum(t.quality_index is not None and t.quality_index<.60 and
              t.retry_index>=.36 and t.queue_index>=.43 for t in observations)
    if mixed>=2 or len(hypotheses)>1:
        return ABSTAIN
    if hypotheses:
        return hypotheses[0]
    summary=summarize(observations)
    if summary[0]<.28 and summary[1]>=.68 and summary[2]<.40 and summary[3]<3 and not degraded:
        return "curat"
    return ABSTAIN


def digest(runs):
    data=json.dumps([asdict(r) for r in runs],ensure_ascii=False,sort_keys=True,
                    separators=(",",":"),allow_nan=False).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def predict_pair(runs):
    # Both arms receive the exact same immutable observation tuple, never ID,
    # label, random seed or ground-truth regime. Labels read after predictions.
    return tuple((baseline(r.observations),candidate(r.observations)) for r in runs)


def divide(n,d):
    return n/d if d else None


def metrics(runs,predicted):
    if len(runs)!=len(predicted) or any(p not in PREDICTIONS for p in predicted):
        raise ValueError("invalid predictions")
    matrix={label:{p:0 for p in PREDICTIONS} for label in LABELS}
    missing=0; missing_abstain=0
    for run,p in zip(runs,predicted):
        matrix[run.label][p]+=1
        if sum(t.quality_index is not None for t in run.observations)<MIN_QUALITY:
            missing+=1
            missing_abstain+=int(p==ABSTAIN)
    known=sum(sum(matrix[label].values()) for label in KNOWN)
    anomalies=sum(sum(matrix[label].values()) for label in ANOMALIES)
    clean=sum(matrix["curat"].values())
    tp=sum(matrix[label][p] for label in ANOMALIES for p in ANOMALIES)
    fp=sum(matrix["curat"][p] for p in ANOMALIES)
    correct=sum(matrix[label][label] for label in KNOWN)
    abstain=sum(matrix[l][ABSTAIN] for l in KNOWN)
    return dict(matrix=matrix,known=known,correct=correct,anomalies=anomalies,tp=tp,fp=fp,
                clean=clean,known_abstain=abstain,
                ambiguous=sum(matrix["ambiguu"].values()),ambiguous_abstain=matrix["ambiguu"][ABSTAIN],
                missing=missing,missing_abstain=missing_abstain,
                precision=divide(tp,tp+fp),recall=divide(tp,anomalies),
                fpr=divide(fp,clean),accuracy=divide(correct,known),coverage=divide(known-abstain,known),
                per_class={l:dict(precision=divide(matrix[l][l],sum(matrix[x][l] for x in KNOWN)),
                                  recall=divide(matrix[l][l],sum(matrix[l].values()))) for l in KNOWN})


def paired_ci(runs,pairs):
    """Stratified paired bootstrap at independent trace/seed level."""
    groups=tuple(tuple(int(b==r.label)-int(a==r.label)
                       for r,(a,b) in zip(runs,pairs) if r.label==label)
                 for label in KNOWN)
    if not all(groups):
        raise ValueError("empty stratum")
    rng=random.Random(BOOTSTRAP_SEED)
    values=[]
    for _ in range(BOOTSTRAP_REPS):
        values.append(sum(rng.choice(g) for g in groups for _ in g)/sum(map(len,groups)))
    values.sort()
    return (values[24],values[974])


def pct(value):
    return "N/A" if value is None else f"{100*value:.1f}%"


def report():
    calibration=generate(CALIBRATION_SEEDS)
    holdout=generate(HOLDOUT_SEEDS)
    cal=predict_pair(calibration)
    pairs=predict_pair(holdout)
    base,cand=(metrics(holdout,p) for p in zip(*pairs))
    cal_base,cal_cand=(metrics(calibration,p) for p in zip(*cal))
    interval=paired_ci(holdout,pairs)
    uplift=cand["accuracy"]-base["accuracy"]
    passed=(uplift>=MIN_UPLIFT and interval[0]>0 and cand["fpr"]<=MAX_FPR
            and cand["coverage"]>=MIN_COVERAGE and cand["recall"]>=base["recall"])
    lines=[
        "# G3-PLC — experiment diagnostic pe loguri sintetice (nu stack PLC)",
        "Subset diagnostic din [planul de referință](report.md), secțiunea 4; fără reverificarea surselor.",
        "Reproducere: `python -I -S -B docs/examples/nz532-g3-plc-reference/diagnostic_experiment.py`.",
        "Protocol: 20 run-uri/calibrare + 40 run-uri/holdout per regim; 6 regimuri; 12 observații/run.",
        "Seed-uri: calibrare 11000–11019; holdout 21000–21039; seed efectiv = seed×10 + index regim.",
        f"SHA256 calibrare: {digest(calibration)}",
        f"SHA256 holdout comun A/B (include etichete): {digest(holdout)}",
        "Praguri fixe; calibrarea este raportată descriptiv, fără ajustare după holdout.",
        f"Calibrare, cauză exactă: A {pct(cal_base['accuracy'])}, B {pct(cal_cand['accuracy'])}.",
        "",
        "| Holdout (200 run-uri etichetate; 40 ambigue separat) | A: medii | B: temporal |",
        "|---|---:|---:|",
    ]
    for name,key,numer,denom in (
            ("Precizie anomalie","precision",lambda m:m["tp"],lambda m:m["tp"]+m["fp"]),
            ("Recall anomalie","recall",lambda m:m["tp"],lambda m:m["anomalies"]),
            ("Alarme false pe curat","fpr",lambda m:m["fp"],lambda m:m["clean"]),
            ("Cauză exactă","accuracy",lambda m:m["correct"],lambda m:m["known"]),
            ("Acoperire","coverage",lambda m:m["known"]-m["known_abstain"],lambda m:m["known"])):
        cells=[f"{pct(m[key])} ({numer(m)}/{denom(m)})" for m in (base,cand)]
        lines.append(f"| {name} | {cells[0]} | {cells[1]} |")
    for name,key,den in (("Abțineri pe cunoscute","known_abstain","known"),
                         ("Abțineri pe ambigue","ambiguous_abstain","ambiguous"),
                         ("Abțineri pe date insuficiente (<6 observații calitate)","missing_abstain","missing")):
        lines.append(f"| {name} | {base[key]}/{base[den]} | {cand[key]}/{cand[den]} |")
    lines.extend(["", "| Clasă | A precizie / recall | B precizie / recall |","|---|---:|---:|"])
    for label in KNOWN:
        a,b=base["per_class"][label],cand["per_class"][label]
        lines.append(f"| {label} | {pct(a['precision'])} / {pct(a['recall'])} | {pct(b['precision'])} / {pct(b['recall'])} |")
    for title,m in (("A: medii",base),("B: temporal",cand)):
        lines.extend(["",f"Confuzie {title}: curat / persistent / temporar / congestie / rută / abținere"])
        for label in LABELS:
            lines.append(f"- {label}: "+str([m["matrix"][label][v] for v in PREDICTIONS]))
    lines.extend(["",f"Δ cauză exactă B−A: {100*uplift:+.1f} pp; IC95% bootstrap pereche stratificat "
                  f"({BOOTSTRAP_REPS} replici): [{100*interval[0]:+.1f}, {100*interval[1]:+.1f}] pp.",
                  "Ecran predeclarat: Δ≥5 pp, IC inferior>0, FPR≤10%, acoperire≥70%, recall≥A: "
                  +("PASS_SINTETIC" if passed else "NECONFIRMAT"),
                  "Cel mai slab recall de cauză B: "+min(KNOWN,key=lambda label:cand["per_class"][label]["recall"])
                  +" ("+pct(min(cand["per_class"][label]["recall"] for label in KNOWN))+"). "
                  "Mai multe abțineri și mai puține diagnostice greșite nu implică un câștig universal.",
                  "Anomalie = orice clasă de degradare cunoscută; abținerea nu este detecție. "
                  "Ambiguele nu intră în precizie/recall, ci au numitor separat.",
                  "Datele sunt abstracte, generate cu etichete prestabilite; pot favoriza regulile proiectate. "
                  "Nu există măsurători, simulare de semnal, stack G3-PLC, PDR, latență sau transmisie. "
                  "Clasificarea este pe run complet; timpul de avertizare nu a fost evaluat. "
                  "Efectul asupra comunicației și generalizarea la hardware rămân NOT_RUN / NECONFIRMATE."])
    return "\n".join(lines)+"\n"


if __name__=="__main__":
    print(report(),end="")
