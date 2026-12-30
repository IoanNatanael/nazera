"""One private, read-only Romanian view of an independently approved archive."""
from dataclasses import dataclass, field
from decimal import Decimal
import threading

import project_archive_shelf as shelf

@dataclass(frozen=True, slots=True)
class Quantity:
    label: str
    value: str
    unit: str

@dataclass(frozen=True, slots=True)
class Member:
    name: str
    size: int
    sha256: str

@dataclass(frozen=True, slots=True)
class HistoricalView:
    title: str
    project: str
    conversation: str
    history: str
    operational_authority: bool
    measured: bool
    execution: str
    recipe: str
    package_label: str
    tool_label: str
    parameters: tuple
    last: tuple
    events: int
    receipts: int
    used: tuple
    captured_files: int
    terminal: Member
    attachments: tuple

    def plain_text(self):
        """Literal data presentation, never Markdown, SVG, HTML or file content."""
        lines=[self.title, f'Proiect: {self.project} | Conversație: {self.conversation}',
               'Istoric conversație: NEEXPORTAT (NOT_EXPORTED)',
               'Date de model; nu sunt măsurători. Autoritate operațională: NU.',
               'Stare istorică: PAUSED_NO_FURTHER_DISPATCH',
               f'Rețetă: {self.recipe} | Instrument: {self.tool_label}',
               f'Arhivă verificată: {self.package_label}',
               '', 'Parametri verificați:']
        lines.extend(f'{q.label}: {q.value} {q.unit}'.rstrip() for q in self.parameters)
        lines.append('Rezultate la debitul maxim:')
        lines.extend(f'{q.label}: {q.value} {q.unit}' for q in self.last)
        steps,tool,local,cloud=self.used
        lines.extend((f'Evenimente: {self.events} | Receipt-uri: {self.receipts}',
                      f'Utilizare sintetică: pași {steps}, instrumente {tool}, modele locale {local}, cloud {cloud}',
                      f'Fișiere capturate la origine: {self.captured_files} | Atașamente disponibile: {len(self.attachments)}',
                      f'Terminal separat: {self.terminal.name} ({self.terminal.size} octeți; metadate, nu atașament)',
                      'Atașamente (citire explicită):'))
        lines.extend(f'{m.name} — {m.size} octeți' for m in self.attachments)
        return '\n'.join(lines)

@dataclass(frozen=True, slots=True)
class ReviewReply:
    state: str
    message: str
    view: HistoricalView|None=None
    member: Member|None=None
    body: bytes|None=field(default=None,repr=False)
    local_stop: bool=False
    persistence: str='NOT_CLAIMED'
    termination: str='NOT_CLAIMED'
    operational_authority: bool=False

HOLD=ReviewReply('HOLD_ARCHIVE','Rezultat indisponibil.')
STOPPED=ReviewReply('STOP_REQUESTED','STOP local solicitat. Rezultatul nu mai este disponibil.',local_stop=True)
CLOSED=ReviewReply('CLOSED','Sesiune locală închisă.')

# These are labels/units and verified integer scales, not result or input
# values. Every displayed numeric value comes from the current shelf reply.
_PARAMETERS=(
    ('hstatic_mm','Înălțime statică','m'),
    ('diameter_um','Diametru interior','m'),
    ('length_mm','Lungime conductă','m'),
    ('friction_ppm','Factor de frecare Darcy',''),
    ('sum_k_milli','Sumă coeficienți K',''),
    ('efficiency_ppm','Randament (fracție)',''),
    ('density_g_m3','Densitate','kg/m³'),
    ('qmax_l_h','Debit maxim','m³/h'),
    ('points','Puncte calculate',''),
)
_LAST=(('head_m','Înălțime totală','m'),('hydraulic_w','Putere hidraulică','W'),('shaft_w','Putere la arbore','W'))

def _member(p):
    return Member(p.name,p.size,p.digest)

def _present(raw,p):
    # This function is a data projection only. Its sole calling path is
    # after actual ArchiveShelf.command(OPEN/RESULT) and before the final
    # callback-free release fence. It is not a reader or proof API.
    x=shelf.parse(raw,4096)
    shelf.exact(x,('status','project','conversation','history','operational_authority',
                   'terminal','source_commit','source_tree','package_sha256','parameters'))
    shelf.need((x['status'],x['project'],x['conversation'],x['history'])==
               ('HISTORICAL_SYNTHETIC_RESULT_ONLY','Atlas','Same name','NOT_EXPORTED')
               and x['operational_authority'] is False
               and (x['source_commit'],x['source_tree'],x['package_sha256'])==
                   (p.commit,p.tree,p.digest))
    t=x['terminal']
    terminal_keys=('status','execution','mode','operational_authority','evidence_status','measured',
                   'events','receipts','used','last','artifacts','captured_files')
    shelf.exact(t,terminal_keys)
    shelf.need((t['status'],t['execution'],t['mode'],t['evidence_status'])==
               ('PUMP_ARTIFACTS_VERIFIED','PAUSED_NO_FURTHER_DISPATCH','demo','MODEL_ASSUMPTIONS_NOT_MEASURED')
               and t['operational_authority'] is False and t['measured'] is False)
    for k,n in (('events',7),('receipts',1),('captured_files',6)):
        shelf.integer(t[k],n,n)
    shelf.exact(t['used'],('steps','tool','local','cloud'))
    for k,n in (('steps',1),('tool',1),('local',0),('cloud',0)):
        shelf.integer(t['used'][k],n,n)
    shelf.exact(t['last'],tuple(k for k,_,_ in _LAST))
    last=[]
    for k,label,unit in _LAST:
        value=t['last'][k];shelf.number(value)
        last.append(Quantity(label,str(value),unit))
    params=x['parameters'];shelf.exact(params,shelf.LIMITS)
    quantities=[]
    for k,label,unit in _PARAMETERS:
        lo,hi,scale=shelf.LIMITS[k];value=params[k];shelf.integer(value,lo,hi)
        quantities.append(Quantity(label,format(Decimal(value)/Decimal(scale),'f'),unit))
    # Extra fixed-recipe presentation consistency, not a result generator.
    # All displayed quantities still come from the actual checked projection.
    shelf.need(params=={'density_g_m3':998000,'diameter_um':p.diameter_um,
                        'efficiency_ppm':650000,'friction_ppm':25000,
                        'hstatic_mm':8000,'length_mm':30000,'points':5,
                        'qmax_l_h':2000,'sum_k_milli':5000})
    members=t['artifacts'];shelf.need(type(members) is list and len(members)==4)
    for m,pin in zip(members,p.members[1:],strict=True):
        shelf.exact(m,('name','bytes','sha256'))
        shelf.integer(m['bytes'],pin.size,pin.size)
        shelf.need(m['name']==pin.name and m['sha256']==pin.digest)
    # The outer shelf reply sorts nested object keys. Reorder only its already
    # verified terminal metadata to the original wire ordering and compare its
    # independent terminal pin. Do not fetch, reconstruct or return a member
    # as a substitute for source bytes. This detects a corrupted projection
    # even with the correct typed numeric shape.
    ordered={k:t[k] for k in terminal_keys}
    ordered['used']={k:t['used'][k] for k in ('steps','tool','local','cloud')}
    ordered['last']={k:t['last'][k] for k,_,_ in _LAST}
    ordered['artifacts']=[{k:m[k] for k in ('name','bytes','sha256')} for m in members]
    terminal_meta=shelf.canonical(ordered,sorted_keys=False)
    shelf.need((len(terminal_meta),shelf.sha(terminal_meta))==(p.members[0].size,p.members[0].digest))
    return HistoricalView('Rezultat istoric sintetic',x['project'],x['conversation'],x['history'],
                          x['operational_authority'],t['measured'],t['execution'],
                          'PUMP_SYSTEM_DEMAND_V1','SHA-256 '+x['package_sha256'][:12],
                          'calculator cerere pompă (SHA-256 '+shelf.TOOL[:12]+')',
                          tuple(quantities),tuple(last),t['events'],t['receipts'],
                          tuple(t['used'][k] for k in ('steps','tool','local','cloud')),
                          t['captured_files'],_member(p.members[0]),tuple(_member(m) for m in p.members[1:]))

class ArchiveReview:
    """Trusted owner + exact existing ReaderPermit, never caller paths/bytes.

    The caller replaces its visible snapshot with each reply.view (None means
    clear). The controller retains only scope/lifecycle, never a view or body.
    Previously delivered immutable data cannot be recalled.
    """
    def __init__(self,owner,permit):
        self._shelf=shelf.ArchiveShelf(owner,permit)
        self._owner=owner;self._permit=permit
        self._gate=threading.Lock();self._opened=False;self._blocked=False;self._closed=False

    def _release_fence(self):
        # Only a final refusal fence; never evidence or filesystem authority.
        # The unchanged shelf already performed owner/descriptor/guard checks.
        shelf.need(not self._blocked and not self._closed
                   and self._shelf._p is self._permit and self._shelf._owner is self._owner)
        self._shelf._pure()

    def _fail(self):
        self._blocked=True;self._opened=False
        return HOLD

    def command(self,op,name=None):
        """One explicit operation, one underlying command, no prefetch/retry."""
        if type(op) is not str:return HOLD
        if op=='STOP' and name is None:
            try:
                # The actual original STOP sets the shared local latch first.
                result=self._shelf.command('STOP')
                self._opened=False;self._blocked=True
                shelf.need(result=={'state':'STOP_REQUESTED','local':True,'persistence':'NOT_CLAIMED',
                                     'termination':'NOT_CLAIMED','operational_authority':False}
                           and self._permit.latch.is_set())
                return STOPPED
            except Exception:
                return self._fail()
        if op=='CLOSE' and name is None:
            try:
                result=self._shelf.command('CLOSE')
                self._closed=True;self._opened=False
                return CLOSED if result=='CLOSED' else self._fail()
            except Exception:
                self._closed=True;return self._fail()
        if not ((op in ('OPEN','RESULT') and name is None) or
                (op=='READ' and type(name) is str and name in shelf.NAMES[1:])):
            return HOLD
        if not self._gate.acquire(False):return HOLD
        try:
            self._release_fence()
            shelf.need(op=='OPEN' or self._opened)
            raw=self._shelf.command(op,name)
            self._release_fence()
            shelf.need(type(raw) is bytes and self._shelf._opened)
            if op=='READ':
                member=self._permit.package.members[shelf.NAMES.index(name)]
                shelf.need((len(raw),shelf.sha(raw))==(member.size,member.digest))
                reply=ReviewReply('MEMBER_READ_ONLY','Atașament istoric verificat.',member=_member(member),body=raw)
            else:
                view=_present(raw,self._permit.package)
                reply=ReviewReply('HISTORICAL_SYNTHETIC_RESULT_ONLY','Rezultat istoric sintetic',view=view)
            self._opened=True
            self._release_fence()
            return reply
        except Exception:
            return self._fail()
        finally:self._gate.release()


def open_review(owner,permit):
    """Explicit trusted detached host entry. Does not read or select a path."""
    try:return ArchiveReview(owner,permit)
    except Exception:return None


def main():
    print('HOLD_ARCHIVE: este necesară o arhivă privată aprobată independent.')
    return 3

if __name__=='__main__':raise SystemExit(main())
