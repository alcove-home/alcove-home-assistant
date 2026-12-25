"""Reuse provisioning UI in the configured Lab renderer; no ownership/reset writes."""
from pathlib import Path
import json

def augment(c,Lambda,spec,display_profile=None):
    guide_model=getattr(display_profile,"key","portrait")
    guide=json.loads((Path(__file__).resolve().parent.parent/"setup-destinations.json").read_text())[guide_model]
    c['wifi']['fast_connect']=True
    root=Path(__file__).resolve().parent.parent
    c['esphome'].setdefault('includes',[]).extend(str(root/'provisioning'/p) for p in ('network_keyboard.h','network_transaction.h','network_store.h','network_radio.h','on_device_ui.h'))
    assets='../custom_components/touchscreen_controller/frontend/assets/'
    c['font'] += [{'file':assets+'Manrope-500.ttf','id':'network_brand','size':64,'glyphs':'alcove.'}]
    c['lvgl']['widgets'].append({'obj':{'hidden':True,'widgets':[
        {'textarea':{'id':'network_feature_textarea','one_line':True}},
        {'keyboard':{'textarea':'network_feature_textarea','text_font':'montserrat_18'}},
        {'qrcode':{'size':92,'text':guide}}]}})
    c.setdefault('text_sensor',[]).append({'platform':'wifi_info','scan_results':{'id':'network_scans','internal':True,
        'on_value':[{'lambda':Lambda('alcove_setup::UI::instance().scan_notice();')}]}})
    invalidate='id(bed_ready)=false;id(hall_ready)=false;id(bed_token).clear();id(hall_token).clear();id(control_token).clear();id(saved_context).clear();'
    init='''auto &ui=alcove_setup::UI::instance();
ui.init(id(design_font_22)->get_lv_font(),id(design_font_18)->get_lv_font(),id(design_font_34)->get_lv_font(),id(design_font_42)->get_lv_font(),id(network_brand)->get_lv_font(),[](){},__GUIDE_URL__,true);
ui.attach_returning([](){id(active_module).clear();id(render_design).execute();},[](){return id(controller_api).is_connected()&&!id(saved_context).empty()&&uint32_t(millis()-id(context_received))<30000;},[](){INVALIDATE});'''.replace('INVALIDATE',invalidate).replace('__GUIDE_URL__',json.dumps(guide))
    c['esphome']['on_boot']['then'].append({'lambda':Lambda(init)})
    c.setdefault('interval',[]).append({'interval':'250ms','then':[{'lambda':Lambda('alcove_setup::UI::instance().tick();')}]})
    open_code='''auto &ui=alcove_setup::UI::instance();if(!ui.initialized||id(motion_busy))return;
if(!id(saved_design).empty())json::parse_json(id(saved_design),[&](JsonObject d)->bool{
std::string mode=id(local_mode).empty()?d["mode"].as<std::string>():id(local_mode);'''
    for palette,themes in spec['themes'].items():
        for mode,t in themes.items():
            vals=[t['background'],t['text'],t['card'],t['steps'][0],t['muted'],'#356B80' if mode=='light' else '#A8BFB1',t['inks'][0]]
            args=','.join('0x'+v[1:] for v in vals)
            open_code+=f'if(d["palette"].as<std::string>()=="{palette}"&&mode=="{mode}")ui.set_theme({args});'
    # Existing configured Lab design only; this is NOT a factory ownership completion signal.
    open_code+='return true;});ui.open_network(!id(saved_design).empty());'
    c['script'].append({'id':'open_network_settings','then':[{'lambda':Lambda(open_code)}]})
    c['script'].append({'id':'open_about_settings','then':[{'lambda':Lambda(open_code.replace('ui.open_network(','ui.open_about('))}]})
    # Product-specific discovery contains no keys. Existing API encryption is still mandatory.
    c['mdns']={'services':[{'service':'_alcove','protocol':'_tcp','port':6053,
        'txt':{'node':Lambda('return App.get_name();'),'mac':Lambda('return get_mac_address();'),'model':'bedroom_p4','protocol':'6','bootstrap':'manual-key-lab'}}]}
