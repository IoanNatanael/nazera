"""Illustrative ISA power sweep. No observed wind data."""
import csv, math, sys,io
import safe_artifacts as safe
from pathlib import Path

def simulate(path):
    rows=[]
    for h,v in [(100,7),(500,8),(1500,10),(2500,12),(4500,14),(6000,16),(10000,20)]:
        T=288.15-0.0065*h; p=101325*(T/288.15)**5.25588; rho=p/(287.05*T)
        rows.append(dict(altitude_m=h,synthetic_wind_ms=v,density_kg_m3=round(rho,6),gross_power_kw=round(.5*rho*100*v**3*.4/1000,6),data_type='synthetic'))
    f=io.StringIO(newline='');w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    p=Path(path);safe.write_text(p.parent,p.name,f.getvalue())
    return rows

def verify(path,*,digest=None):
    p=Path(path);rows=list(csv.DictReader(io.StringIO(safe.read_snapshot(p.parent,p.name,safe.MAX_TEXT,digest=digest).decode('utf-8'))))
    if len(rows)!=7: raise ValueError('Număr de scenarii greșit')
    last=2
    for r in rows:
        rho=float(r['density_kg_m3']); v=float(r['synthetic_wind_ms']); p=float(r['gross_power_kw'])
        if not 0<rho<last or not math.isclose(p,.5*rho*100*v**3*.4/1000,abs_tol=.0002) or r['data_type']!='synthetic': raise ValueError('Test numeric eșuat')
        last=rho
    return '7/7 scenarii trec verificarea densității, etichetei și puterii'
if __name__=='__main__':
    p=Path(sys.argv[1] if len(sys.argv)>1 else 'wind.csv'); simulate(p); print(verify(p))
