"""Add the model-specific updater using the encrypted owner API only."""
import os
VERSION=os.environ.get('ALCOVE_FW_VERSION','0.9.0.1')
BUILD=int(os.environ.get('ALCOVE_FW_BUILD','2026102301'))
def augment(c,Lambda):
 components=c['external_components'][0]['components'];components.append('alcove_firmware');c['alcove_firmware']={'id':'firmware_updater'}
 height=c.get('display',[{}])[0].get('dimensions',{}).get('height',800);model='kitchen_s3' if height==480 else 'bedroom_p4'
 c['esphome']['on_boot']['then'].append({'lambda':Lambda(f'id(firmware_updater).configure("{model}","{VERSION}",{BUILD},{height},id(design_font_22)->get_lv_font(),[](){{auto &s=alcove_display::DesignStore::instance();return !s.recovery&&!s.storage_error&&s.healthy(millis(),id(saved_design));}});')})
 next(s for s in c['script'] if s['id']=='render_design')['then'].append({'lambda':Lambda('if(alcove_display::DesignStore::instance().recovery)return;id(firmware_updater).set_dark(!id(local_mode).empty()?id(local_mode)!="light":!id(saved_design).empty()&&id(saved_design).find("\\"mode\\":\\"light\\"")==std::string::npos);id(firmware_updater).rendered();')})
 c['globals'].append({'id':'firmware_reply','type':'std::string','initial_value':'""'})
 c['api']['actions'].append({'action':'controller_firmware_v1','variables':{'payload':'string'},'then':[{'lambda':Lambda('id(firmware_reply)=id(firmware_updater).request(payload,id(control_token));')},{'if':{'condition':{'lambda':Lambda('return !id(firmware_reply).empty();')},'then':[{'homeassistant.event':{'event':'esphome.controller_firmware_ack_v1','data':{'payload':Lambda('return id(firmware_reply);')}}}]}}]})
