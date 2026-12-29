"""Fixed reviewed software recipe. No caller path, emitted execution or I/O writer."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import stat

RECIPE='SOFTWARE_CSV_VALIDATOR_V1'
SOURCE=(5653,'4b2b5798be45b379679009491395737a2803233b0422a630f181155fed3400ae')
TEST_ORIGINAL=(6428,'406f82bee5f3714567d36d6312c76b491eade1b429d81b342127e614128cc5c4')
README_ORIGINAL=(2130,'934df951cc6b3385eb83ed1bbf3a77053d5d5c5e34f49f810840195c5afbb73c')
TEST=(6415,'487974f6a4dd333cbf9a9c44c5e925aabfe40e1bfb51c26be76ef69aa3ab2d12')
README=(2135,'24c4be5bce1f2eda974971a6aafb61aabb6b61be710a7bff15965b018c14cd8c')
VECTORS=(9573,'0f50335041db2e9e181aebd65615cb7b542cba4ce8d12e29e7fa7745d0ff89d4')
PINS=(SOURCE,TEST_ORIGINAL,README_ORIGINAL,TEST,README,VECTORS)
SUMMARY='Trusted CSV pure semantics: V01-V14 verified; CLI_EXECUTION_NOT_RUN'
H=b'item_id,quantity\n'
_CASES=((H+b'A1,0\nB_2,9999\n','VALID',2),(H+b'Z,7\n','VALID',1),
 (b'quantity,item_id\n1,A\n','INVALID','HEADER'),(H+b'A1,1\nA1,2\n','INVALID','DUPLICATE_ID'),
 (H+b'A,01\n','INVALID','QUANTITY'),(H+b'A,10000\n','INVALID','QUANTITY'),
 (H+b'a,1\n','INVALID','ITEM_ID'),(H+b'A,1,x\n','INVALID','FIELD_COUNT'),
 (H+b'A,1\r\n','INVALID','FRAMING'),(H+b'A,1','INVALID','FRAMING'),
 (H+b'A,\xff\n','INVALID','ENCODING'),(b'x'*4097,'INVALID','SIZE'),
 (H,'INVALID','ROW_COUNT'),(H+b''.join(('A%d,1\n'%i).encode('ascii') for i in range(33)),'INVALID','ROW_COUNT'))

def canonical(v):
    return json.dumps(v,ensure_ascii=True,allow_nan=False,sort_keys=True,separators=(',',':')).encode('ascii')

def identity(raw):
    return len(raw),hashlib.sha256(raw).hexdigest()

def _exact(raw,pin):
    if type(raw) is not bytes or identity(raw)!=pin:raise ValueError('Software proof mismatch')
    return raw

def vectors():
    rows=tuple(('V%02d'%i,raw,status,expected) for i,(raw,status,expected) in enumerate(_CASES,1))
    _exact(canonical([[k,raw.hex(),s,v] for k,raw,s,v in rows]),VECTORS)
    return rows

def _replace(raw,old,new):
    if raw.count(old)!=1:raise ValueError('Software transform mismatch')
    return raw.replace(old,new,1)

def source_identities():
    root=Path(__file__).absolute().parent
    out=[]
    for name in ('software_csv_validator.py','tests/test_software_csv_validator.py','docs/examples/software-csv-validator/README.md'):
        info=(root/name).lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_mode&0o222:
            raise ValueError('Software source not immutable')
        out.append((info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns))
    return tuple(out)

def reviewed_files(pins):
    """Fixed repository bytes only; no emitted executable is loaded."""
    if type(pins) is not tuple or pins!=PINS:raise ValueError('Software pins denied')
    before=source_identities()
    import safe_artifacts as safe
    root=Path(__file__).absolute().parent
    def read(name,pin):
        return safe.read_snapshot(root,name,pin[0],size=pin[0],digest=pin[1])
    source=read('software_csv_validator.py',SOURCE)
    tests=read('tests/test_software_csv_validator.py',TEST_ORIGINAL)
    readme=read('docs/examples/software-csv-validator/README.md',README_ORIGINAL)
    tests=_exact(_replace(tests,b'from software_csv_validator import ',b'from validator import '),TEST)
    readme=_replace(readme,b'python software_csv_validator.py inventar.csv',b'python validator.py inventar.csv')
    readme=_exact(_replace(readme,'Nu este încă o livrare generată sau lansată de NAZERA într-o misiune.'.encode(),
       'Acest exemplar este o sursă verificată în fixture sintetică NAZERA; CLI nu a fost rulat.'.encode()),README)
    vectors()
    if source_identities()!=before:raise ValueError('Software source drift')
    return (('validator.py',source),('test_validator.py',tests),('README.md',readme))

def verification(observed):
    expected=tuple((k,s,v) for k,_,s,v in vectors())
    if type(observed) is not tuple or observed!=expected:raise ValueError('Software oracle mismatch')
    return canonical({'recipe':RECIPE,'schema':'inventory-csv/1','cli':'CLI_EXECUTION_NOT_RUN',
        'vectors':{'bytes':VECTORS[0],'sha256':VECTORS[1]},
        'files':{name:{'bytes':pin[0],'sha256':pin[1]} for name,pin in
                 (('validator.py',SOURCE),('test_validator.py',TEST),('README.md',README))},
        'observations':[{'id':k,'status':s,'rows' if s=='VALID' else 'reason':v} for k,s,v in observed]})

def verify_pure(pins,*,_run=None):
    """Pure trusted source verification. No writer; production use needs scoped authority."""
    def fence():
        if _run is not None:
            import execution_authority as authority
            authority.recheck(_run=_run)
    fence()
    ids=source_identities();original=reviewed_files(pins)
    import software_csv_validator as trusted
    source_path=Path(__file__).absolute().parent/'software_csv_validator.py'
    if (Path(trusted.__file__).absolute()!=source_path or Path(trusted.__spec__.origin).absolute()!=source_path
            or Path(trusted.validate_csv_bytes.__code__.co_filename).absolute()!=source_path
            or trusted.__cached__ and Path(trusted.__cached__).exists()):
        raise ValueError('Software source origin mismatch')
    observations=[]
    for k,raw,expected,value in vectors():
        fence()
        result=trusted.validate_csv_bytes(raw)
        if expected=='VALID':
            if type(result) is not trusted.Valid or result.status!='VALID' or type(result.row_count) is not int or result.row_count!=value:raise ValueError('Software oracle mismatch')
            observations.append((k,result.status,result.row_count))
        else:
            if type(result) is not trusted.Invalid or result.status!='INVALID' or type(result.reason) is not trusted.Reason or result.reason.value!=value:raise ValueError('Software oracle mismatch')
            observations.append((k,result.status,result.reason.value))
        fence()
    if source_identities()!=ids or reviewed_files(pins)!=original:raise ValueError('Software source drift')
    fence()
    return original+(('verification.json',verification(tuple(observations))),('result.txt',SUMMARY.encode('ascii')))
