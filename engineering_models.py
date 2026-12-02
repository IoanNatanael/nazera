"""Application-owned parametric solver inputs and independent analytic checks.

No template accepts source code, commands, paths, or arbitrary identifiers from a model.
All values entering formatted source are normalized numbers from engineering_specs.
"""
import csv
import json
import math
import re
import uuid
from pathlib import Path

import engineering_runtime as rt
from engineering_specs import normalize

NUMBER=r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eEdD][-+]?\d+)?'

def numeric(value):
    try:v=float(str(value).replace('D','E').replace('d','e'))
    except (ValueError,TypeError,OverflowError):raise rt.EngineeringFailure('output') from None
    if not math.isfinite(v):raise rt.EngineeringFailure('output')
    return v

def metric(name,value,reference,unit,relative=1e-5,absolute=1e-10):
    v=numeric(value);ref=numeric(reference)
    tol=max(absolute,relative*abs(ref));error=abs(v-ref)
    return {'name':name,'value':v,'reference':ref,'unit':unit,'absolute_error':error,'tolerance':tol,'passed':error<=tol}

def write(path,text):
    path.write_text(text,encoding='utf-8',newline='\n')

def read(path,maximum=8*1024*1024):
    if not path.is_file() or path.is_symlink() or path.stat().st_size>maximum:
        raise rt.EngineeringFailure('output')
    return path.read_text(encoding='utf-8',errors='strict')

def read_json(path):
    try:return json.loads(read(path))
    except (ValueError,UnicodeError):raise rt.EngineeringFailure('output') from None

def required(path):
    if not path.is_file() or path.is_symlink() or not 0<path.stat().st_size<=8*1024*1024:
        raise rt.EngineeringFailure('output')
    return path

def result(metrics,files,limitations):
    return {'metrics':metrics,'files':files,'limitations':limitations}

def cad_box(p,r,exe,d):
    l,w,h=(p[k] for k in ('length_mm','width_mm','height_mm'))
    source=f"""import FreeCAD as App
import Part, json
from pathlib import Path
doc=App.newDocument("NAZERA_Box")
obj=doc.addObject("Part::Feature","Solid")
obj.Shape=Part.makeBox({l!r},{w!r},{h!r})
doc.recompute()
shape=obj.Shape
doc.saveAs(str(Path("box.FCStd").resolve()))
shape.exportStep(str(Path("box.step").resolve()))
data={{"volume":shape.Volume,"area":shape.Area,"solids":len(shape.Solids),"valid":bool(shape.isValid()),"version":".".join(App.Version()[:3])}}
Path("cad.json").write_text(json.dumps(data),encoding="utf-8")
App.closeDocument(doc.Name)
"""
    write(d/'model.py',source)
    # FreeCADCmd console executes only this fixed application-generated script.
    r.call(exe,['-c'],d,'freecad',stdin="exec(compile(open('model.py',encoding='utf-8').read(),'model.py','exec'))\nexit()\n",timeout=180)
    a=read_json(d/'cad.json')
    checks=[metric('volume',a['volume'],l*w*h,'mm³'),metric('surface_area',a['area'],2*(l*w+l*h+w*h),'mm²'),
            metric('solid_count',a['solids'],1,'count',0,0),metric('shape_valid',int(a['valid'] is True),1,'bool',0,0)]
    return result(checks,[d/'model.py',d/'cad.json',required(d/'box.FCStd'),required(d/'box.step')],
                  'Rectangular solid only. Geometric checks do not certify material, loads or manufacturability.')

def msh2(path):
    """Strict bounded MSH 2.2 ASCII parser. Geometry is never evaluated as code."""
    try:lines=read(path).splitlines()
    except UnicodeError:raise rt.EngineeringFailure('output') from None
    try:
        f=lines.index('$MeshFormat')
        if lines[f+1].split()!=['2.2','0','8'] or lines[f+2]!='$EndMeshFormat':raise ValueError()
        i=lines.index('$Nodes');n=int(lines[i+1])
        if not 1<=n<=20000 or lines[i+2+n]!='$EndNodes':raise ValueError()
        nodes={}
        for line in lines[i+2:i+2+n]:
            parts=line.split()
            if len(parts)!=4:raise ValueError()
            ident=int(parts[0])
            if ident<=0 or ident in nodes:raise ValueError()
            nodes[ident]=tuple(numeric(v) for v in parts[1:])
        i=lines.index('$Elements');n=int(lines[i+1])
        if not 1<=n<=40000 or lines[i+2+n]!='$EndElements':raise ValueError()
        elements=[];seen=set()
        lengths={15:1,1:2,2:3,3:4,5:8}
        for line in lines[i+2:i+2+n]:
            parts=[int(v) for v in line.split()]
            ident,kind,tags=parts[:3]
            if ident<=0 or ident in seen or kind not in lengths or tags<0 or tags>len(parts)-3:raise ValueError()
            seen.add(ident);conn=parts[3+tags:]
            if len(conn)!=lengths[kind] or len(set(conn))!=len(conn) or any(x not in nodes for x in conn):raise ValueError()
            elements.append((ident,kind,conn))
        return nodes,elements
    except (ValueError,IndexError,KeyError,OverflowError):raise rt.EngineeringFailure('output') from None

def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def dot(a,b):return math.fsum(x*y for x,y in zip(a,b))
def norm(a):return math.sqrt(dot(a,a))

def rectangle_geo(l,w,n):
    return f"""Mesh.MshFileVersion = 2.2;
Mesh.Binary = 0;
Point(1) = {{0,0,0,1}};
Point(2) = {{{l},0,0,1}};
Point(3) = {{{l},{w},0,1}};
Point(4) = {{0,{w},0,1}};
Line(1) = {{1,2}}; Line(2) = {{2,3}};
Line(3) = {{3,4}}; Line(4) = {{4,1}};
Curve Loop(1) = {{1,2,3,4}};
Plane Surface(1) = {{1}};
Transfinite Curve {{1,2,3,4}} = {n+1};
Transfinite Surface {{1}};
"""

def mesh_rectangle(p,r,exe,d):
    l,w,n=p['length_m'],p['width_m'],p['divisions']
    write(d/'mesh.geo',rectangle_geo(l,w,n))
    r.call(exe,['mesh.geo','-2','-format','msh2','-o','mesh.msh','-nt','1','-v','3'],d,'gmsh-rectangle',timeout=120)
    nodes,elements=msh2(d/'mesh.msh');areas=[];qualities=[]
    for _,kind,conn in elements:
        if kind!=2:continue
        a,b,c=(nodes[x] for x in conn)
        ab,ac,bc=sub(b,a),sub(c,a),sub(c,b)
        area=.5*norm(cross(ab,ac))
        denominator=dot(ab,ab)+dot(ac,ac)+dot(bc,bc)
        if not denominator or area<=0:raise rt.EngineeringFailure('output')
        areas.append(area);qualities.append(4*math.sqrt(3)*area/denominator)
    if not areas:raise rt.EngineeringFailure('output')
    quality=min(qualities)
    # Only geometric quality is reported; positivity is checked separately.
    checks=[metric('area',math.fsum(areas),l*w,'m²',1e-7),metric('triangles',len(areas),2*n*n,'count',0,0),
            metric('positive_quality',int(0<quality<=1+1e-9),1,'bool',0,0)]
    write(d/'mesh.json',json.dumps({'nodes':len(nodes),'triangles':len(areas),'minimum_triangle_quality':quality,'area_m2':math.fsum(areas)},indent=2))
    return result(checks,[d/'mesh.geo',d/'mesh.msh',d/'mesh.json'],'Structured planar triangular mesh; element quality is geometric, not PDE convergence.')

def box_nodes(l,w,h):
    return {i+1:v for i,v in enumerate(((0,0,0),(l,0,0),(l,w,0),(0,w,0),(0,0,h),(l,0,h),(l,w,h),(0,w,h)))},[(1,list(range(1,9)))]

def bar_geo(l,w,h,n):
    # Extrude a transfinite rectangle along x; one element across the cross section.
    # x is the bar axis, so the base is the plane x=0.
    return f"""Mesh.MshFileVersion=2.2;
Mesh.Binary=0;
Point(1)={{0,0,0,1}};
Point(2)={{0,{w},0,1}};
Point(3)={{0,{w},{h},1}};
Point(4)={{0,0,{h},1}};
Line(1)={{1,2}}; Line(2)={{2,3}}; Line(3)={{3,4}}; Line(4)={{4,1}};
Curve Loop(1)={{1,2,3,4}};
Plane Surface(1)={{1}};
Transfinite Curve {{1,2,3,4}}=2;
Transfinite Surface {{1}};
Recombine Surface {{1}};
Extrude {{{l},0,0}} {{ Surface{{1}}; Layers{{{n}}}; Recombine; }}
"""

def canonical_hex(nodes,conn):
    """C3D8 order is constructed from coordinates, not assumed from solver numbering."""
    points=[nodes[i] for i in conn]
    axes=[(min(v),max(v)) for v in zip(*points)]
    if any(b-a<=1e-10 for a,b in axes):raise rt.EngineeringFailure('output')
    by={}
    for i,point in zip(conn,points):
        key=[]
        for value,(lo,hi) in zip(point,axes):
            if math.isclose(value,lo,rel_tol=0,abs_tol=1e-7):key.append(0)
            elif math.isclose(value,hi,rel_tol=0,abs_tol=1e-7):key.append(1)
            else:raise rt.EngineeringFailure('output')
        key=tuple(key)
        if key in by:raise rt.EngineeringFailure('output')
        by[key]=i
    order=((0,0,0),(1,0,0),(1,1,0),(0,1,0),(0,0,1),(1,0,1),(1,1,1),(0,1,1))
    return [by[key] for key in order],math.prod(hi-lo for lo,hi in axes)

def bar_mesh(p,n,r,gmsh,d,label):
    l,w,h=(p[k] for k in ('length_mm','width_mm','height_mm'))
    write(d/'bar.geo',bar_geo(l,w,h,n))
    r.call(gmsh,['bar.geo','-3','-format','msh2','-o','bar.msh','-nt','1','-v','3'],d,label,timeout=120)
    nodes,elements=msh2(d/'bar.msh')
    if any(kind not in (15,1,3,5) for _,kind,_ in elements):raise rt.EngineeringFailure('output')
    hexes=[];volumes=[];used=set()
    for ident,kind,conn in elements:
        if kind!=5:continue
        ordered,volume=canonical_hex(nodes,conn)
        hexes.append((ident,ordered));volumes.append(volume);used.update(ordered)
    if len(hexes)!=n or len(used)!=4*(n+1):raise rt.EngineeringFailure('output')
    # Confirm exactly the expected structured grid (no missing/overlapping slab).
    slabs=sorted((min(nodes[i][0] for i in conn),max(nodes[i][0] for i in conn)) for _,conn in hexes)
    if any(not math.isclose(a,j*l/n,rel_tol=0,abs_tol=1e-6) or not math.isclose(b,(j+1)*l/n,rel_tol=0,abs_tol=1e-6)
           for j,(a,b) in enumerate(slabs)):raise rt.EngineeringFailure('output')
    if any(not math.isclose(nodes[i][1],v,rel_tol=0,abs_tol=1e-7) for _,conn in hexes for i,v in zip(conn,(0,0,w,w,0,0,w,w))):raise rt.EngineeringFailure('output')
    if any(not math.isclose(nodes[i][2],v,rel_tol=0,abs_tol=1e-7) for _,conn in hexes for i,v in zip(conn,(0,0,0,0,h,h,h,h))):raise rt.EngineeringFailure('output')
    return {i:nodes[i] for i in sorted(used)},hexes,metric('mesh_volume',math.fsum(volumes),l*w*h,'mm³',1e-7)

def deck(p,nodes,hexes):
    l=p['length_mm'];f=p['force_n']
    left=[i for i,v in nodes.items() if abs(v[0])<1e-7]
    tip=[i for i,v in nodes.items() if abs(v[0]-l)<1e-7]
    y0=[i for i,v in nodes.items() if abs(v[1])<1e-7]
    z0=[i for i,v in nodes.items() if abs(v[2])<1e-7]
    if len(left)!=4 or len(tip)!=4:raise rt.EngineeringFailure('output')
    def sets(name,ids):
        return ['*NSET,NSET='+name,*[','.join(map(str,ids[i:i+12])) for i in range(0,len(ids),12)]]
    lines=['*HEADING','NAZERA elastic axial bar (N,mm,MPa)','*NODE']
    lines.extend(str(i)+','+','.join(format(x,'.16g') for x in v) for i,v in nodes.items())
    lines.append('*ELEMENT,TYPE=C3D8,ELSET=BODY')
    lines.extend(str(i)+','+','.join(map(str,conn)) for i,conn in hexes)
    for name,ids in (('LEFT',left),('TIP',tip),('YZERO',y0),('ZZERO',z0)):lines.extend(sets(name,ids))
    lines.extend(['*MATERIAL,NAME=ELASTIC','*ELASTIC',f"{p['young_mpa']},{p['poisson']}",
                  '*SOLID SECTION,ELSET=BODY,MATERIAL=ELASTIC','*BOUNDARY','LEFT,1,1,0','YZERO,2,2,0','ZZERO,3,3,0',
                  '*STEP','*STATIC','*CLOAD',*[f'{i},1,{f/len(tip):.16g}' for i in tip],
                  '*NODE PRINT,NSET=TIP','U','*NODE PRINT,NSET=LEFT','RF','*END STEP'])
    return '\n'.join(lines)+'\n',left,tip

def dat_vector(text,header,ids):
    """Extract final requested vector block; accept exponent D/E, require all expected IDs."""
    lines=text.splitlines()
    positions=[i for i,s in enumerate(lines) if header.lower() in s.lower()]
    if not positions:raise rt.EngineeringFailure('output')
    found={}
    for line in lines[positions[-1]+1:]:
        parts=line.split()
        if not parts:
            if found:break
            continue
        if len(parts)!=4 or not parts[0].isdigit():
            if found:break
            continue
        ident=int(parts[0])
        if ident not in ids or ident in found:raise rt.EngineeringFailure('output')
        found[ident]=tuple(numeric(x) for x in parts[1:])
    if set(found)!=set(ids):raise rt.EngineeringFailure('output')
    return found

def solve_bar(p,nodes,hexes,r,ccx,d,label):
    source,left,tip=deck(p,nodes,hexes)
    write(d/'bar.inp',source)
    r.call(ccx,['-i','bar'],d,label,timeout=150)
    text=read(d/'bar.dat')
    # CalculiX *NODE PRINT U/RF headers include the variable names and requested set.
    u=dat_vector(text,'displacements',tip)
    rf=dat_vector(text,'forces',left)
    actual=math.fsum(v[0] for v in u.values())/len(u)
    expected=p['force_n']*p['length_mm']/(p['young_mpa']*p['width_mm']*p['height_mm'])
    reaction=math.fsum(v[0] for v in rf.values())
    spread=max(abs(v[0]-actual) for v in u.values())
    checks=[metric('tip_displacement',actual,expected,'mm',1e-3,1e-8),metric('reaction_force',reaction,-p['force_n'],'N',1e-3,1e-5),
            metric('tip_uniformity',spread,0,'mm',0,max(1e-8,abs(expected)*1e-3))]
    write(d/'bar-results.json',json.dumps({'displacements_mm':u,'reaction_n':rf,'mean_tip_mm':actual,'analytical_stress_mpa':p['force_n']/(p['width_mm']*p['height_mm'])},indent=2))
    return checks,actual,[d/'bar.inp',d/'bar.dat',d/'bar-results.json']

def axial_bar(p,r,exe,d):
    nodes,hexes=box_nodes(p['length_mm'],p['width_mm'],p['height_mm'])
    checks,_,files=solve_bar(p,nodes,hexes,r,exe,d,'calculix-bar')
    return result(checks,files,'Small-strain linear elasticity, ideal homogeneous material, rectangular bar under uniform axial traction. Not a stress-concentration or buckling study.')

def bar_mesh_fem(p,r,executables,d):
    metrics=[];files=[];values=[]
    for name,n in (('coarse',p['divisions']),('fine',2*p['divisions'])):
        work=d/name;work.mkdir()
        nodes,hexes,volume=bar_mesh(p,n,r,executables['gmsh'],work,'gmsh-'+name)
        checks,value,outputs=solve_bar(p,nodes,hexes,r,executables['calculix'],work,'calculix-'+name)
        for check in [volume,*checks]:metrics.append({**check,'name':name+'_'+check['name']})
        values.append(value);files.extend([work/'bar.geo',work/'bar.msh',*outputs])
    reference=p['force_n']*p['length_mm']/(p['young_mpa']*p['width_mm']*p['height_mm'])
    metrics.append(metric('coarse_fine_displacement_difference',abs(values[0]-values[1]),0,'mm',0,max(1e-8,abs(reference)*1e-3)))
    return result(metrics,files,'Actual Gmsh-to-CalculiX mesh transfer in N/mm/MPa. Two refinements of a simple exact linear solution; not a general convergence certification or CAD import.')

def rc_charge(p,r,exe,d):
    resistance,capacitance,voltage=(p[k] for k in ('resistance_ohm','capacitance_f','voltage_v'))
    tau=resistance*capacitance;t=5*tau
    source=f"""NAZERA ideal RC transient
V1 input 0 DC {voltage:.16g}
R1 input output {resistance:.16g}
C1 output 0 {capacitance:.16g} IC=0
.tran {tau/500:.16g} {t:.16g} 0 {tau/500:.16g} UIC
.meas tran vend FIND v(output) AT={t:.16g}
.meas tran vtau FIND v(output) AT={tau:.16g}
.print tran v(output)
.end
"""
    write(d/'rc.cir',source)
    log=r.call(exe,['-b','rc.cir'],d,'ngspice-rc',timeout=120)
    values={}
    for key in ('vend','vtau'):
        matches=re.findall(r'^\s*'+key+r'\s*=\s*('+NUMBER+r')',log,re.I|re.M)
        if len(matches)!=1:raise rt.EngineeringFailure('output')
        values[key]=numeric(matches[0])
    checks=[metric('voltage_at_tau',values['vtau'],voltage*(1-math.exp(-1)),'V',2e-3),metric('voltage_at_5tau',values['vend'],voltage*(1-math.exp(-5)),'V',2e-3)]
    write(d/'rc-results.json',json.dumps({'tau_s':tau,**values},indent=2))
    return result(checks,[d/'rc.cir',d/'rc-results.json'],'Ideal lumped RC; no component tolerances, leakage or parasitic effects.')

def first_order_decay(p,r,exe,d):
    x,k,t=(p[name] for name in ('initial','rate_s_inv','duration_s'))
    write(d/'Decay.mo',f"""model Decay
  parameter Real k={k};
  Real x(start={x},fixed=true);
equation
  der(x)=-k*x;
end Decay;
""")
    write(d/'run.mos',f"""loadFile("Decay.mo");
simulate(Decay,startTime=0,stopTime={t},numberOfIntervals=200,tolerance=1e-9,method="dassl",outputFormat="csv",fileNamePrefix="decay");
getErrorString();
""")
    r.call(exe,['run.mos'],d,'openmodelica-decay',timeout=240)
    path=required(d/'decay_res.csv')
    try:
        with path.open(encoding='utf-8-sig',newline='') as f:
            rows=[(numeric(a['time']),numeric(a['x'])) for a in csv.DictReader(f)]
    except (KeyError,UnicodeError,csv.Error):raise rt.EngineeringFailure('output') from None
    if not 100<=len(rows)<=1000 or any(b[0]<a[0] for a,b in zip(rows,rows[1:])):raise rt.EngineeringFailure('output')
    if any(not 0<=a<=t+1e-8 for a,_ in rows):raise rt.EngineeringFailure('output')
    max_error=max(abs(y-x*math.exp(-k*a)) for a,y in rows)
    checks=[metric('initial_time',rows[0][0],0,'s',0,1e-8),metric('end_time',rows[-1][0],t,'s',0,1e-8),
            metric('final_state',rows[-1][1],x*math.exp(-k*t),'1',1e-3,max(1e-9,x*1e-7)),
            metric('max_trajectory_error',max_error,0,'1',0,max(1e-8,x*1e-5))]
    return result(checks,[d/'Decay.mo',d/'run.mos',path],'Scalar first-order ODE with constant rate; no model-library download, no physical plant calibration.')

def volume_integral(p,r,exe,d):
    l,w,h,n=(p[name] for name in ('length_m','width_m','height_m','divisions'))
    source=f"""from paraview.simple import TrivialProducer, IntegrateVariables
from paraview import servermanager
from vtkmodules.vtkCommonDataModel import vtkImageData
from vtkmodules.vtkCommonCore import vtkDoubleArray
import json
from pathlib import Path
grid=vtkImageData()
grid.SetDimensions({n+1},{n+1},{n+1})
grid.SetOrigin(0,0,0)
grid.SetSpacing({l/n!r},{w/n!r},{h/n!r})
field=vtkDoubleArray()
field.SetName("field")
field.SetNumberOfTuples(grid.GetNumberOfPoints())
for i in range(grid.GetNumberOfPoints()):
    field.SetValue(i,sum(grid.GetPoint(i)))
grid.GetPointData().AddArray(field)
producer=TrivialProducer()
producer.GetClientSideObject().SetOutput(grid)
producer.UpdatePipeline()
integral=IntegrateVariables(Input=producer)
integral.UpdatePipeline()
out=servermanager.Fetch(integral)
values={{"integral":out.GetPointData().GetArray("field").GetTuple1(0),"volume":out.GetCellData().GetArray("Volume").GetTuple1(0),"cells":grid.GetNumberOfCells()}}
Path("integral.json").write_text(json.dumps(values),encoding="utf-8")
"""
    write(d/'integrate.py',source)
    r.call(exe,['integrate.py'],d,'paraview-integral',timeout=420)
    data=read_json(d/'integral.json')
    checks=[metric('volume',data['volume'],l*w*h,'m³',1e-6),metric('scalar_integral',data['integral'],l*w*h*(l+w+h)/2,'m⁴',1e-6),
            metric('cells',data['cells'],n**3,'count',0,0)]
    return result(checks,[d/'integrate.py',d/'integral.json'],'ParaView numerical integration of a synthetic linear field on a known volume; not validation of a CFD solution.')

def foam_header(cls,obj,location=None):
    return 'FoamFile\n{\n version 2.0;\n format ascii;\n class '+cls+';\n'+(' location "'+location+'";\n' if location else '')+' object '+obj+';\n}\n'

def foam_case(p,d):
    l=p['length_m'];a=p['left_k'];b=p['right_k'];n=p['cells']
    for name in ('0','constant','system'):(d/name).mkdir()
    write(d/'0/T',foam_header('volScalarField','T','0')+f"""dimensions [0 0 0 1 0 0 0];
internalField uniform {(a+b)/2};
boundaryField
{{
 left {{ type fixedValue; value uniform {a}; }}
 right {{ type fixedValue; value uniform {b}; }}
 walls {{ type zeroGradient; }}
}}
""")
    write(d/'constant/transportProperties',foam_header('dictionary','transportProperties','constant')+'DT [0 2 -1 0 0 0 0] 1;\n')
    write(d/'system/blockMeshDict',foam_header('dictionary','blockMeshDict','system')+f"""scale 1;
vertices ((0 0 0) ({l} 0 0) ({l} 1 0) (0 1 0) (0 0 1) ({l} 0 1) ({l} 1 1) (0 1 1));
blocks (hex (0 1 2 3 4 5 6 7) ({n} 1 1) simpleGrading (1 1 1));
edges ();
boundary
(
 left {{ type patch; faces ((0 4 7 3)); }}
 right {{ type patch; faces ((1 2 6 5)); }}
 walls {{ type wall; faces ((0 1 5 4) (3 7 6 2) (0 3 2 1) (4 5 6 7)); }}
);
mergePatchPairs ();
""")
    write(d/'system/controlDict',foam_header('dictionary','controlDict','system')+"""application laplacianFoam;
startFrom startTime;
startTime 0;
stopAt endTime;
endTime 1;
deltaT 1;
writeControl timeStep;
writeInterval 1;
purgeWrite 0;
writeFormat ascii;
writePrecision 12;
writeCompression off;
timeFormat general;
timePrecision 6;
runTimeModifiable false;
""")
    write(d/'system/fvSchemes',foam_header('dictionary','fvSchemes','system')+"""ddtSchemes { default steadyState; }
gradSchemes { default Gauss linear; }
divSchemes { default none; }
laplacianSchemes { default Gauss linear corrected; }
interpolationSchemes { default linear; }
snGradSchemes { default corrected; }
""")
    write(d/'system/fvSolution',foam_header('dictionary','fvSolution','system')+"""solvers
{
 T { solver PCG; preconditioner DIC; tolerance 1e-12; relTol 0; maxIter 2000; }
}
SIMPLE { nNonOrthogonalCorrectors 0; }
PIMPLE { nNonOrthogonalCorrectors 0; }
""")
    return [d/'0/T',d/'constant/transportProperties',*[d/'system'/n for n in ('blockMeshDict','controlDict','fvSchemes','fvSolution')]]

FOAM_SCRIPT='set -eu; mkdir -p /work/case; cp -R /input/. /work/case/; cd /work/case; blockMesh; laplacianFoam; printf "\\nNAZERA_FIELD_BEGIN\\n"; cat 1/T; printf "\\nNAZERA_FIELD_END\\n"'

def diffusion_1d(p,r,exe,d):
    n=p['cells'];case=d/'case';case.mkdir();files=foam_case(p,case)
    host,image=rt.local_docker(r,exe,d)
    ident=uuid.uuid4().hex;stage='nazera-foam-input-'+ident;job='nazera-foam-'+ident
    # Stage in a Docker-owned volume: no host mounts, no Docker socket in solver, no network.
    try:
        r.call(exe,['--host',host,'create','--name',stage,'--pull','never','--network','none','--read-only','--cap-drop','ALL',
                    '--security-opt','no-new-privileges','--user','65534:65534','--mount','type=volume,target=/input,volume-nocopy',
                    '--entrypoint','/bin/true',image],d,'foam-stage',docker=True,timeout=30)
        r.call(exe,['--host',host,'cp',str(case)+ '/.',stage+':/input'],d,'foam-copy',docker=True,timeout=30)
        output=r.call(exe,['--host',host,'run','--name',job,'--pull','never','--network','none','--read-only',
                          '--cap-drop','ALL','--security-opt','no-new-privileges','--user','65534:65534','--memory','2g','--memory-swap','2g',
                          '--cpus','2','--pids-limit','128','--ipc','none','--log-driver','none',
                          '--tmpfs','/tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777',
                          '--tmpfs','/work:rw,noexec,nosuid,nodev,size=128m,mode=1777',
                          '--volumes-from',stage+':ro','-e','HOME=/tmp','--entrypoint','/openfoam/bash',image,'-c',FOAM_SCRIPT],
                      d,'foam-solve',docker=True,timeout=240)
    finally:
        try:r.cleanup_container(exe,host,job,d)
        finally:r.cleanup_container(exe,host,stage,d)
    try:field=output.split('NAZERA_FIELD_BEGIN\n',1)[1].split('NAZERA_FIELD_END',1)[0].strip()
    except IndexError:raise rt.EngineeringFailure('output') from None
    matches=re.findall(r'internalField\s+nonuniform\s+List<scalar>\s+(\d+)\s*\((.*?)\)\s*;',field,re.S)
    if len(matches)!=1 or int(matches[0][0])!=n:raise rt.EngineeringFailure('output')
    values=[numeric(x) for x in matches[0][1].split()]
    if len(values)!=n:raise rt.EngineeringFailure('output')
    ref=[p['left_k']+(p['right_k']-p['left_k'])*(i+.5)/n for i in range(n)]
    error=max(abs(a-b) for a,b in zip(values,ref))
    checks=[metric('cell_count',len(values),n,'count',0,0),metric('maximum_profile_error',error,0,'K',0,1e-4)]
    write(d/'field.txt',field)
    write(d/'foam-image.json',json.dumps({'tag':rt.OPENFOAM_IMAGE,'id':image},indent=2))
    with (d/'profile.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.writer(f);writer.writerow(['x_m','temperature_k','analytical_k'])
        writer.writerows((p['length_m']*(i+.5)/n,v,e) for i,(v,e) in enumerate(zip(values,ref)))
    return result(checks,[*files,d/'field.txt',d/'profile.csv',d/'foam-image.json'],
                  'Steady 1D scalar diffusion with fixed end temperatures and insulated lateral walls, local pinned Docker image. Not Navier–Stokes CFD or a real thermal installation.')

HANDLERS={'cad_box':cad_box,'mesh_rectangle':mesh_rectangle,'axial_bar':axial_bar,'bar_mesh_fem':bar_mesh_fem,
          'rc_charge':rc_charge,'first_order_decay':first_order_decay,'volume_integral':volume_integral,'diffusion_1d':diffusion_1d}

def run(model,params,runner,executables,folder):
    p=normalize(model,params)
    if model=='bar_mesh_fem':return HANDLERS[model](p,runner,executables,folder)
    if len(executables)!=1:raise ValueError('Adaptor invalid')
    return HANDLERS[model](p,runner,next(iter(executables.values())),folder)
