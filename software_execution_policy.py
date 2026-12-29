"""Fixed distinct A0 identity. Not a grant, selector or policy factory."""
from hashlib import sha256

POLICY_NAME = 'PROJECT_MISSION_SOFTWARE_DELIVERY_V1'
CANONICAL = b'{"argument_bytes":2048,"artifact_limits":[6,16384,65536],"capabilities":["software_publish_v1"],"classes":["LOCAL"],"cloud_data":[],"external":[],"input_limits":[4096,32],"limits":[1,0,0,180],"metadata_policy":"PROJECT_MISSION_SOFTWARE_DELIVERY_V1","mission_limits":[4,0,0,1,180],"model_calls":[],"operation_limits":[5,0,5],"recipe":"SOFTWARE_CSV_VALIDATOR_V1","references":0,"routes":[],"scope":"P_RESTRICTED_SYNTHETIC","version":"execution/software-csv-fixture/1.0"}'
IDENTITY = sha256(CANONICAL).hexdigest()
