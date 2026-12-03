"""Versioned engineering templates. Model inputs are numeric, never paths, source, or commands."""
import math

VERSION='engineering-templates-1.0'
# (minimum, maximum, default, unit); integer bounds/defaults designate integer counts only.
def scalar(lo,hi,default,unit):
    return {'min':lo,'max':hi,'default':default,'unit':unit,'integer':False}
def count(lo,hi,default,unit='count'):
    return {'min':lo,'max':hi,'default':default,'unit':unit,'integer':True}

BOX={'length_mm':scalar(10,1000,100,'mm'),'width_mm':scalar(5,500,20,'mm'),'height_mm':scalar(5,500,10,'mm')}
BAR={**BOX,'young_mpa':scalar(1000,300000,200000,'MPa'),'poisson':scalar(0,.45,.3,'1'),'force_n':scalar(1,100000,1000,'N')}
MODELS={
    'cad_box':{'tools':['freecad'],'description':'Solid rectangular box; STEP/FCStd export and volume check.','params':BOX},
    'mesh_rectangle':{'tools':['gmsh'],'description':'Planar triangular mesh, area and element quality check.','params':{'length_m':scalar(.1,10,1,'m'),'width_m':scalar(.1,10,1,'m'),'divisions':count(2,30,6)}},
    'axial_bar':{'tools':['calculix'],'description':'Linear-elastic 3D rectangular bar, uniform axial traction, displacement and reaction equilibrium.','params':BAR},
    'bar_mesh_fem':{'tools':['gmsh','calculix'],'description':'Gmsh hexahedral mesh transferred to CalculiX; coarse/fine axial-bar checks.','params':{**BAR,'divisions':count(2,20,4)}},
    'rc_charge':{'tools':['ngspice'],'description':'Ideal RC charging transient, numerical voltage at five time constants.','params':{'resistance_ohm':scalar(10,1e6,1000,'ohm'),'capacitance_f':scalar(1e-9,.01,1e-6,'F'),'voltage_v':scalar(.1,100,1,'V')}},
    'first_order_decay':{'tools':['openmodelica'],'description':'Autonomous first-order ODE dx/dt=-k*x; final value and trajectory error.','params':{'initial':scalar(.01,100,1,'1'),'rate_s_inv':scalar(.01,10,1,'1/s'),'duration_s':scalar(.01,30,1,'s')}},
    'volume_integral':{'tools':['paraview'],'description':'Integrate a linear scalar field x+y+z over a rectangular volume.','params':{'length_m':scalar(.1,5,1,'m'),'width_m':scalar(.1,5,1,'m'),'height_m':scalar(.1,5,1,'m'),'divisions':count(1,12,2)}},
    'diffusion_1d':{'tools':['openfoam'],'description':'Steady scalar heat diffusion on a 1D cell-centered mesh; compare with linear analytical solution. Not general CFD.','params':{'length_m':scalar(.1,10,1,'m'),'left_k':scalar(100,1000,300,'K'),'right_k':scalar(100,1000,400,'K'),'cells':count(4,64,4)}},
}
def normalize(model,params):
    if not isinstance(model,str) or model not in MODELS:raise ValueError('Șablon ingineresc necunoscut')
    spec=MODELS[model]['params']
    if not isinstance(params,dict) or set(params)-set(spec):raise ValueError('Parametri neacceptați; folosește exclusiv schema numerică')
    result={}
    for k,s in spec.items():
        v=params.get(k,s['default'])
        if type(v) not in (int,float) or not s['min']<=v<=s['max'] or not math.isfinite(v) or (s['integer'] and type(v) is not int):
            raise ValueError('Parametru numeric invalid: '+k)
        result[k]=int(v) if s['integer'] else float(v)
    if model in ('axial_bar','bar_mesh_fem'):
        stress=result['force_n']/(result['width_mm']*result['height_mm'])
        if stress/result['young_mpa']>.005:raise ValueError('Deformație peste limita modelului liniar (0,5%)')
    if model=='diffusion_1d' and abs(result['left_k']-result['right_k'])<1:raise ValueError('Diferență de temperatură minimă 1 K')
    if model=='first_order_decay' and result['rate_s_inv']*result['duration_s']>12:raise ValueError('Produs rată x durată maxim 12 pentru acest șablon')
    if model=='rc_charge' and not 1e-7<=result['resistance_ohm']*result['capacitance_f']<=100:
        raise ValueError('Constanta de timp RC în afara domeniului 1e-7–100 s')
    return result

def defaults(model):
    return normalize(model,{})

def catalog():
    return [{'id':k,'tools':v['tools'],'description':v['description'],'parameters':v['params'],'version':VERSION} for k,v in MODELS.items()]


def prompt_catalog(allowed):
    # Units are encoded in names; defaults and allowed values are exposed in the UI.
    return '; '.join(k+'('+','.join(v['params'])+')' for k,v in MODELS.items() if k in allowed)
