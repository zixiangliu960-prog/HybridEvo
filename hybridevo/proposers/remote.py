"""Two cross-process leases; ambiguous remote requests trip a persistent circuit."""
import fcntl,contextlib,signal,urllib.error
import os,time
from pathlib import Path
from ..io import load,dump
from ..config import current
from ..models import Client
FLASH='configured'
def client():return Client('proposer')
def identity(pid):return {'pid':pid,'start_ticks':Path(f'/proc/{pid}/stat').read_text().split()[21]}
def http_json(url,payload=None,timeout=300):return client().request(url[len(FLASH):],payload,timeout)


class RemoteUncertain(RuntimeError):pass
class Deadline(TimeoutError):pass
CURRENT=None

def ensure():
 global RUN
 RUN=Path(current()['run_dir'])
 if (RUN/'STOP').exists():raise SystemExit('Stop requested')
 if (RUN/'remote-uncertain.json').exists():raise RemoteUncertain('Remote request status unknown; no automatic resubmission')

def uncertain(reason):dump(RUN/'remote-uncertain.json',{'reason':str(reason),'time':time.time(),'automatic_retry':False})

@contextlib.contextmanager
def lease(out):
 global CURRENT
 ensure();start=time.monotonic();locks=RUN/'leases';locks.mkdir(exist_ok=True)
 found=None
 while found is None:
  ensure()
  for slot in range(2):
   f=(locks/f'{slot}.lock').open('a')
   try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
   except BlockingIOError:f.close();continue
   marker=locks/f'{slot}.request.json'
   if marker.exists():
    f.close();uncertain('Orphan request intent: '+str(marker));raise RemoteUncertain('Unreconciled request intent')
   found=(f,marker);break
  if found is None:time.sleep(.25)
 CURRENT=found[1];dump(out/'lease.json',{'slot':slot,**identity(os.getpid()),'queue_s':time.monotonic()-start,'started_unix':time.time()})
 try:yield
 finally:
  CURRENT=None;fcntl.flock(found[0],fcntl.LOCK_UN);found[0].close()

def request(path,payload=None,timeout=300):
 assert CURRENT is not None,'Every remote call must hold an optimizer lease'
 ensure();assert path in ('/tokenize','/v1/chat/completions','/v1/models')
 dump(CURRENT,{'path':path,**identity(os.getpid()),'started_unix':time.time()})
 try:
  result=http_json(FLASH+path,payload,timeout)
 except BaseException as exc:
  # Even an interrupted client may have left a running remote request.
  uncertain(type(exc).__name__+': '+str(exc));raise RemoteUncertain(str(exc)) from exc
 CURRENT.unlink();return result

def legacy_http(url,payload=None,timeout=300):
 assert url.startswith(FLASH+'/');return request(url[len(FLASH):],payload,timeout)

@contextlib.contextmanager
def deadline(seconds=885):
 assert signal.getitimer(signal.ITIMER_REAL)==(0.0,0.0)
 old=signal.getsignal(signal.SIGALRM)
 def expired(signum,frame):raise Deadline('Proposal active deadline')
 signal.signal(signal.SIGALRM,expired);signal.setitimer(signal.ITIMER_REAL,seconds)
 try:yield
 finally:signal.setitimer(signal.ITIMER_REAL,0);signal.signal(signal.SIGALRM,old)
