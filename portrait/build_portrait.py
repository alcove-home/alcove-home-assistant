"""Reproducible portrait product build, using the shared renderer and recovery."""
from pathlib import Path
import runpy,sys,yaml
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(ROOT/'firmware'),str(ROOT/'provisioning')]
from build_preview import Loader,Dumper
from build_pairing import build as pairing

def build():
    result=runpy.run_path(str(ROOT/'firmware/build_design.py'),init_globals={'WRITE_OUTPUT':False})
    c=pairing(yaml.load(result['text'],Loader=Loader))
    c['esphome']['project']={'name':'alcove.portrait-p4','version':__import__('build_firmware_update').VERSION}
    c['esphome']['build_path']=str(HERE/'.build/product')
    return c

def build_v3():
    """The same product for ESP32-P4 chips from v3, which need their own firmware line."""
    c=build()
    c['esp32']['engineering_sample']=False
    c['esphome']['project']['name']='alcove.portrait-p4-v3'
    c['esphome']['build_path']=str(HERE/'.build/product-v3')
    # ESPHome's mipi_dsi aborts on these chips; see components-v3/README.md.
    c['external_components'].insert(0,{'source':{'type':'local','path':str(HERE/'components-v3')},'components':['mipi_dsi']})
    return c

def build_dev():
    """Bench only: the v3 product plus screenshots over the network. Never released."""
    from dev_screenshot import augment
    from build_preview import Lambda
    c=build_v3()
    c['esphome']['build_path']=str(HERE/'.build/dev-v3')
    augment(c,Lambda)
    return c

def text(config,model=None):
    out='# ISOLATED PORTRAIT PRODUCT CANDIDATE.\n'+yaml.dump(config,Dumper=Dumper,sort_keys=False,allow_unicode=True)
    if model:
        old='configure("bedroom_p4",'
        if out.count(old)!=1:raise ValueError('Firmware line not found exactly once')
        out=out.replace(old,f'configure("{model}",')
    return out

if __name__=='__main__' and sys.argv[1:]==['dev']:
    (HERE/'alcove-portrait-v3-dev.yaml').write_text(text(build_dev(),'bedroom_p4_v3'))
elif __name__=='__main__':
    for ext in ('yaml','txt'):(HERE/f'alcove-portrait.{ext}').write_text(text(build()))
    (HERE/'alcove-portrait-v3.yaml').write_text(text(build_v3(),'bedroom_p4_v3'))
