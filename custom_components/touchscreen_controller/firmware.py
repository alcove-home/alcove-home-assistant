"""Verified local release catalog and bounded encrypted native-API transfer."""
import asyncio,base64,hashlib,json,re,time
from pathlib import Path
from uuid import uuid4
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec
ACTION='controller_firmware_v1'
EVENT='esphome.controller_firmware_ack_v1'
CHUNK=3072
CHIPS={'kitchen_s3':9,'kitchen_s3_ws4':9,'bedroom_p4':18,'bedroom_p4_v3':18}

def signed_text(m):
 return ('alcove-fw-v1\n'+m['model']+'\n'+m['version']+'\n'+str(m['build'])+'\n'+str(m['size'])+'\n'+m['sha256']+'\n').encode('ascii')
def validate_release(m,data,public):
 if not isinstance(m,dict) or m.get('v')!=1 or m.get('model') not in CHIPS:raise ValueError('Invalid release profile')
 if not isinstance(m.get('version'),str) or not re.fullmatch(r'\d+(?:\.\d+){2,3}',m['version']):raise ValueError('Invalid release version')
 if type(m.get('build'))is not int or not 1<=m['build']<=2147483647 or type(m.get('size'))is not int or not 4096<=m['size']<=8126464:raise ValueError('Invalid release size/build')
 if not isinstance(data,bytes) or len(data)!=m['size'] or hashlib.sha256(data).hexdigest()!=m.get('sha256'):raise ValueError('Firmware hash mismatch')
 if data[0]!=0xe9 or int.from_bytes(data[12:14],'little')!=CHIPS[m['model']]:raise ValueError('Firmware chip mismatch')
 if (m['model']=='bedroom_p4_v3')!=(int.from_bytes(data[15:17],'little')>=300):raise ValueError('Firmware chip revision mismatch')
 try:serialization.load_pem_public_key(public).verify(base64.b64decode(m['signature'],validate=True),signed_text(m),ec.ECDSA(hashes.SHA256()))
 except Exception as err:raise ValueError('Release signature rejected')from err
 return m

def load_catalog(directory=None):
 root=Path(directory or Path(__file__).with_name('firmware'));catalog=root/'catalog.json'
 if not catalog.exists():return {}
 public=(root/'release-public.pem').read_bytes();out={}
 for m in json.loads(catalog.read_text()):
  filename=m.get('file','')
  if not filename or Path(filename).name!=filename:raise ValueError('Unsafe release filename')
  p=root/filename
  if p.is_symlink() or p.stat().st_size>8126464:raise ValueError('Invalid release artifact')
  data=p.read_bytes();validate_release(m,data,public)
  if m['model']in out:raise ValueError('Duplicate release profile')
  out[m['model']]={'manifest':m,'data':data}
 return out

class FirmwareTransfer:
 def __init__(self,link):
  self.link=link;self.target=None;self.service=None;self.installed_version=None;self.catalog={};self.last={};self.error=None;self.in_progress=False;self.percentage=0;self.listener=None;self._lock=asyncio.Lock();self._future=None;self._rid=None;self._install_lock=asyncio.Lock()
 def model(self):
  """The firmware line this display runs, which can differ from its design model."""
  return self.target or self.link.config.get('hardware_model','bedroom_p4')
 def changed(self):
  if self.listener:self.listener()
 def receive(self,payload):
  try:d=json.loads(payload)if isinstance(payload,str)and len(payload)<=4096 else None
  except ValueError:return
  if not isinstance(d,dict)or d.get('v')!=1 or d.get('token')!=self.link.router.token or d.get('rid')!=self._rid:return
  self.last=d;self.installed_version=d.get('running_version',self.installed_version);self.changed()
  if self._future and not self._future.done():self._future.set_result(d)
 def disconnected(self):
  if self._future and not self._future.done():self._future.set_exception(ConnectionError('Display disconnected during update request'))
  self.changed()
 async def request(self,op,**data):
  async with self._lock:
   if not self.link.ready or not self.service:raise ValueError('Connect the display by USB once to enable wireless updates')
   self._rid=uuid4().hex;self._future=asyncio.get_running_loop().create_future()
   try:
    await self.link.client.execute_service(self.service,{'payload':json.dumps(dict(v=1,token=self.link.router.token,rid=self._rid,op=op,**data),separators=(',',':'))})
    return await asyncio.wait_for(self._future,15)
   finally:self._future=None;self._rid=None
 async def query(self):
  if self.link.ready and self.service:return await self.request('status')
  return self.last
 async def install(self,release=None,*,timeout=180):
  if self._install_lock.locked():raise ValueError('An update is already running')
  async with self._install_lock:
   model=self.model();release=release or self.catalog.get(model)
   if not release or release['manifest']['model']!=model:raise ValueError('No verified firmware for this hardware model')
   m=release['manifest'];data=release['data'];transfer=uuid4().hex;committed=False
   self.in_progress=True;self.percentage=0;self.error=None;self.changed()
   try:
    state=await self.query()
    if state.get('model')!=model or type(state.get('build'))is not int or m['build']<=state['build']:raise ValueError('Firmware is already installed or would downgrade this display')
    state=await self.request('begin',id=transfer,manifest=m)
    if state.get('error')or state.get('phase')!='receiving' or state.get('id')!=transfer:raise ValueError(state.get('error')or'Release rejected by display')
    for at in range(0,len(data),CHUNK):
     chunk=data[at:at+CHUNK];state=await self.request('chunk',id=transfer,offset=at,data=base64.b64encode(chunk).decode())
     if state.get('error')or state.get('id')!=transfer or state.get('offset')!=at+len(chunk):raise ValueError(state.get('error')or'Unexpected update acknowledgment')
     self.percentage=round((at+len(chunk))/len(data)*90,1);self.changed()
    state=await self.request('commit',id=transfer)
    if state.get('error')or state.get('phase')!='restarting':raise ValueError(state.get('error')or'Firmware was not committed')
    committed=True;self.percentage=92;self.changed();deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
     await asyncio.sleep(2)
     try:state=await self.query()
     except (TimeoutError,ConnectionError,ValueError):continue
     if state.get('running_version')==m['version']and state.get('boot_valid')is True:
      self.percentage=100;self.changed();return
     if state.get('phase')=='rolled_back':raise ValueError('New firmware did not start successfully. Previous firmware restored automatically.')
    raise TimeoutError('Display health was not confirmed. Check its power and connection before retrying.')
   except BaseException as err:
    self.error=str(err)or'Update cancelled';self.changed()
    if not committed:
     try:await self.request('cancel',id=transfer)
     except (Exception,asyncio.CancelledError):pass
    raise
   finally:self.in_progress=False;self.changed()
