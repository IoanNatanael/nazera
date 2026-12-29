"""Pure shared autonomous checkpoint and created-event representation.

No import of engine, storage, policy, providers or export services. Callers
retain their original validation, checked text boundary and write ordering.
"""
import json

SCHEMA=1
DEMO_GOAL='DEMO offline: calculează densitatea ISA la 0, 1000 și 2000 m; demonstrează recuperarea după o operație numerică invalidă. Nu sunt date măsurate.'
LOCAL_TURN_POLICY='PROJECT_MISSION_LOCAL_TURN_V1'
LOCAL_TURN_GOAL='Synthetic arithmetic: calculate 2+2, unit 1.'
LOCAL_TURN_LIMITS=(4,1,0,1,600)
LOCAL_TURN_MODEL='fixture-inert'
GEMINI_TURN_POLICY='PROJECT_MISSION_GEMINI_TURN_V1'
GEMINI_TURN_GOAL='Synthetic public arithmetic: calculate 2+2, unit 1.'
GEMINI_TURN_LIMITS=(4,0,1,1,600)
GEMINI_TURN_MODEL='gemini-4-hydrogen'
GEMINI_TURN_ROUTE='gemini:'+GEMINI_TURN_MODEL
SOFTWARE_POLICY='PROJECT_MISSION_SOFTWARE_DELIVERY_V1'
SOFTWARE_GOAL='Synthetic software: deliver an offline inventory CSV validator for item_id,quantity.'
SOFTWARE_LIMITS=(4,0,0,1,180)
RESEARCH_POLICY='PROJECT_MISSION_RESEARCH_DELIVERY_V1'
RESEARCH_GOAL='Synthetic research: deliver an offline bibliography on wind turbine power prediction limits.'
RESEARCH_LIMITS=(4,0,0,1,180)
PUMP_POLICY='PROJECT_MISSION_PUMP_DEMAND_V1'
PUMP_LIMITS=(4,0,0,1,180)
LIMITS={'steps':(4,40,16),'local':(0,40,16),'cloud':(0,30,0),'tool':(1,24,10),'seconds':(60,7200,1800)}
def dump(obj):
    return json.dumps(obj,ensure_ascii=False,allow_nan=False,sort_keys=True)

def checkpoint(mid,now,goal,mode,director,local_model,routes,cloud_confirmed,
               public_network,lab,require_review,engineering_models,limits):
    return {'schema':SCHEMA,'id':mid,'title':'Demo ISA · recuperare după eroare' if mode=='demo' else goal.strip().splitlines()[0][:100],'goal':goal,'mode':mode,
       'director':director,'local_model':local_model,'routes':routes,'cloud_confirmed':cloud_confirmed,'public_network':public_network,
       'lab':lab,'require_review':require_review,'engineering_models':engineering_models,'limits':limits,'used':{'steps':0,'local':0,'cloud':0,'tool':0},
       'status':'ready','created':now,'updated':now,'deadline':None,'pause_requested':False,
       'inflight':None,'invalid':0,'attempts':{},'evidence':[],'reviews':[],'observations':[],
       'uncertain':[],'diagnostics':[],'report':None,'reason':''}

def created_detail(m):
    return {k:m[k] for k in ('director','limits','routes','mode','engineering_models')}

def created_payload(m):
    return dump(created_detail(m))

def demo_limits():
    return {'steps':4,'local':0,'cloud':0,'tool':3,'seconds':180}

def fixture_goal(policy=None,*,parameters=None):
    if policy==PUMP_POLICY:
        from project_mission_pump_schema import canonical_goal
        return canonical_goal(parameters)
    if policy==RESEARCH_POLICY:return RESEARCH_GOAL
    if policy==SOFTWARE_POLICY:return SOFTWARE_GOAL
    if policy==GEMINI_TURN_POLICY:return GEMINI_TURN_GOAL
    return LOCAL_TURN_GOAL if policy==LOCAL_TURN_POLICY else DEMO_GOAL

def fixture_limits(policy=None):
    if policy==PUMP_POLICY:return PUMP_LIMITS
    if policy==RESEARCH_POLICY:return RESEARCH_LIMITS
    if policy==SOFTWARE_POLICY:return SOFTWARE_LIMITS
    if policy==GEMINI_TURN_POLICY:return GEMINI_TURN_LIMITS
    return LOCAL_TURN_LIMITS if policy==LOCAL_TURN_POLICY else (4,0,0,3,180)

def local_turn_checkpoint(mid,now):
    return checkpoint(mid,now,LOCAL_TURN_GOAL,'live','local',LOCAL_TURN_MODEL,[],False,False,
                      False,False,[],dict(zip(('steps','local','cloud','tool','seconds'),LOCAL_TURN_LIMITS)))

def gemini_turn_checkpoint(mid,now):
    # PUBLIC synthetic fixture discriminator only; claim has separate consent.
    return checkpoint(mid,now,GEMINI_TURN_GOAL,'live',GEMINI_TURN_ROUTE,'',[GEMINI_TURN_ROUTE],
                      True,False,False,False,[],dict(zip(('steps','local','cloud','tool','seconds'),GEMINI_TURN_LIMITS)))

def software_checkpoint(mid,now):
    m=checkpoint(mid,now,SOFTWARE_GOAL,'demo','local','fixture-inert',[],False,False,False,False,[],dict(zip(('steps','local','cloud','tool','seconds'),SOFTWARE_LIMITS)))
    m['title']='Demo SOFTWARE · CSV validator'
    return m

def research_checkpoint(mid,now):
    m=checkpoint(mid,now,RESEARCH_GOAL,'demo','local','fixture-inert',[],False,False,False,False,[],dict(zip(('steps','local','cloud','tool','seconds'),RESEARCH_LIMITS)))
    m['title']='Demo RESEARCH · bibliografie offline'
    return m

def fixture_checkpoint(mid,now,*,policy=None,parameters=None):
    if policy==PUMP_POLICY:
        m=checkpoint(mid,now,fixture_goal(policy,parameters=parameters),'demo','local','fixture-inert',[],False,False,False,False,[],dict(zip(('steps','local','cloud','tool','seconds'),PUMP_LIMITS)))
        m['title']='Inginerie · necesar hidraulic sintetic'
        return m
    if policy==RESEARCH_POLICY:return research_checkpoint(mid,now)
    if policy==SOFTWARE_POLICY:return software_checkpoint(mid,now)
    if policy==GEMINI_TURN_POLICY:return gemini_turn_checkpoint(mid,now)
    if policy==LOCAL_TURN_POLICY:return local_turn_checkpoint(mid,now)
    return checkpoint(mid,now,DEMO_GOAL,'demo','local','fixture-inert',[],False,False,
                      False,False,[],demo_limits())
