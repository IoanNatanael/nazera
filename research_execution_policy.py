"""Fixed distinct A0 identity. Not a grant, selector or policy factory."""
from hashlib import sha256

POLICY_NAME = 'PROJECT_MISSION_RESEARCH_DELIVERY_V1'
CANONICAL = b'{"argument_bytes":2048,"artifact_limits":[6,16384,65536],"capabilities":["research_publish_v1"],"classes":["LOCAL"],"cloud_data":[],"external":[],"input_limits":[4096,2],"limits":[1,0,0,180],"metadata_policy":"PROJECT_MISSION_RESEARCH_DELIVERY_V1","mission_limits":[4,0,0,1,180],"model_calls":[],"operation_limits":[5,0,5],"recipe":"RESEARCH_BIBLIOGRAPHY_V1","references":0,"routes":[],"scope":"P_RESTRICTED_SYNTHETIC","version":"execution/research-bibliography-fixture/1.0"}'
IDENTITY = sha256(CANONICAL).hexdigest()
