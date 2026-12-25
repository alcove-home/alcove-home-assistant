"""Create an offline P-256 release key and sign bounded firmware manifests.
Private keys stay in the operator's local directory, never the runtime package.
"""
from pathlib import Path
import argparse,base64,hashlib,json,os,re
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec
MODELS={'kitchen_s3':9,'kitchen_s3_ws4':9,'bedroom_p4':18,'bedroom_p4_v3':18}
def signed_text(m):
 return ('alcove-fw-v1\n'+m['model']+'\n'+m['version']+'\n'+str(m['build'])+'\n'+str(m['size'])+'\n'+m['sha256']+'\n').encode('ascii')
def keygen(directory):
 directory=Path(directory);directory.mkdir(parents=True,exist_ok=True,mode=0o700);private=directory/'release-private.pem'
 if private.exists():raise ValueError('Signing key already exists; refusing to replace it')
 key=ec.generate_private_key(ec.SECP256R1());fd=os.open(private,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,'wb') as f:f.write(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
 public=key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo)
 (directory/'release-public.pem').write_bytes(public);return public
def sign(image,key_path,model,version,build,out):
 image=Path(image);data=image.read_bytes()
 if model not in MODELS or not re.fullmatch(r'[0-9]+(?:\.[0-9]+){2,3}',version) or not 1<=build<=2147483647:raise ValueError('Invalid release metadata')
 if not 4096<=len(data)<=8126464 or data[0]!=0xe9 or int.from_bytes(data[12:14],'little')!=MODELS[model]:raise ValueError('Firmware chip/profile mismatch')
 if (model=='bedroom_p4_v3')!=(int.from_bytes(data[15:17],'little')>=300):raise ValueError('Firmware chip revision/profile mismatch')
 key=serialization.load_pem_private_key(Path(key_path).read_bytes(),None)
 m={'v':1,'model':model,'version':version,'build':build,'size':len(data),'sha256':hashlib.sha256(data).hexdigest(),'file':image.name,'notes':'Wireless updates with signed model checks, local progress and startup rollback.'}
 m['signature']=base64.b64encode(key.sign(signed_text(m),ec.ECDSA(hashes.SHA256()))).decode();Path(out).write_text(json.dumps(m,indent=2)+'\n');return m
if __name__=='__main__':
 p=argparse.ArgumentParser();sub=p.add_subparsers(dest='command',required=True);k=sub.add_parser('keygen');k.add_argument('directory');s=sub.add_parser('sign');s.add_argument('image');s.add_argument('--key',required=True);s.add_argument('--model',required=True);s.add_argument('--version',required=True);s.add_argument('--build',required=True,type=int);s.add_argument('--out',required=True);a=p.parse_args()
 if a.command=='keygen':keygen(a.directory);print('Created private signing key and public trust key. Private material not printed.')
 else:m=sign(a.image,a.key,a.model,a.version,a.build,a.out);print(m['model'],m['version'],m['sha256'])
