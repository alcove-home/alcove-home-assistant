"""Factory onboarding + existing renderer; no private build inputs or static customer keys."""
from pathlib import Path
import json
import yaml
from build_preview import Loader,Dumper,Lambda
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent

def build(renderer=None):
    from copy import deepcopy
    c=deepcopy(renderer) if renderer is not None else yaml.load((ROOT/'firmware/bedroom-designer.yaml').read_text(),Loader=Loader)
    c['esphome']['name']='alcove-display'
    c['esphome']['name_add_mac_suffix']=True
    c['esphome']['friendly_name']='Alcove Display'
    c['esphome']['includes'] += [str(HERE/'pairing_gate.h'),str(HERE/'ownership.h'),str(HERE/'pairing_ui.h'),str(HERE/'pairing_approval.h')]
    c['wifi']={'id':'setup_wifi','ssid':'Alcove-Unconfigured-Bench','password':'synthetic-unconfigured-only','reboot_timeout':'0s','fast_connect':True}
    c['logger']={'level':'WARN','logs':{'wifi':'ERROR','api':'ERROR','text_sensor':'NONE'}}
    c['api']['reboot_timeout']='0s'
    # Compiles Noise support without loading unrelated legacy runtime keys. The
    # on_boot init replaces this non-secret build value before the main API loop.
    c['api']['encryption']={'key':'AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE='}
    for action in c['api']['actions']:
        original=action['then']
        action['then']=[{'if':{'condition':{'lambda':Lambda('return alcove_setup::Ownership::instance().ready && alcove_setup::Ownership::instance().owned;')},'then':original}}]
    c['text_sensor'].append({'platform':'template','id':'alcove_pairing_state','name':'Alcove pairing state','entity_category':'diagnostic','disabled_by_default':True})
    c['api']['actions'].append({'action':'alcove_pair_v1','variables':{'payload':'string'},'then':[{'lambda':Lambda('''if(payload.size()>256)return;
json::parse_json(payload,[&](JsonObject d)->bool{
std::string op=d["op"].as<std::string>(),session=d["session"].as<std::string>(),nonce=d["nonce"].as<std::string>();
if(!alcove_setup::Ownership::token_valid(nonce)||!alcove_setup::Ownership::token_valid(session)||(op!="request"&&op!="status"))return false;
auto &owner=alcove_setup::Ownership::instance();
if(op=="request")owner.request(session,d["owner_key"].as<std::string>(),millis());
id(alcove_pairing_state).publish_state(nonce+":"+session+":"+owner.status(session));return true;});''')}]})
    boot=c['esphome']['on_boot']['then']
    boot.insert(0,{'lambda':Lambda('alcove_setup::Ownership::instance().init(id(controller_api));')})
    init=next(step for step in boot if 'lambda' in step and 'ui.attach_returning' in str(step['lambda']))
    init['lambda']=Lambda(str(init['lambda']).replace(',true);',',false);',1)+'''
ui.returning=false;ui.visible=true;ui.booting=true;
lv_obj_clear_flag(ui.overlay,LV_OBJ_FLAG_HIDDEN);
ui.on_pairing_reset=[](){alcove_setup::PairingUI::instance().reset_prompt();};
ui.on_first_connected=[](){return alcove_setup::PairingUI::instance().show();};''')
    boot += [{'delay':'2200ms'},{'lambda':Lambda('alcove_setup::UI::instance().finish_boot();')}]
    c['interval'].append({'interval':'250ms','then':[{'lambda':Lambda('alcove_setup::PairingUI::instance().tick(!id(saved_design).empty());')}]})
    # The product advertises only its own integration. Do not emit _esphomelib.
    c['mdns']={'disabled':True}
    c['external_components']=[{'source':{'type':'local','path':str(HERE/'components')},'components':['alcove_discovery','alcove_pairing','alcove_wifi_lock']}]
    c['alcove_discovery']={}
    # The placeholder below is public; alcove_wifi_lock swaps it for a random one before Wi-Fi starts.
    c['alcove_wifi_lock']={}
    c['alcove_pairing']={}
    # All relative assets refer to the renderer directory in the source generator.
    def paths(value):
        if isinstance(value,dict):
            for key,item in value.items():
                if key=='file' and isinstance(item,str) and not Path(item).is_absolute():value[key]=str((ROOT/'firmware'/item).resolve())
                else:paths(item)
        elif isinstance(value,list):
            for item in value:paths(item)
    paths(c)
    from build_recovery import augment as recovery
    recovery(c,Lambda)
    from build_firmware_update import augment as firmware_update
    firmware_update(c,Lambda)
    return c
if __name__=='__main__':
    text='# PAIRING TEST: unique key generated on device; no embedded customer credentials.\n'+yaml.dump(build(),Dumper=Dumper,sort_keys=False,allow_unicode=True)
    for ext in ('yaml','txt'):(HERE/f'pairing-bench.{ext}').write_text(text)
