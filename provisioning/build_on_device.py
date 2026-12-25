"""Generate the isolated touchscreen provisioning bench. Never reads private files."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit
import yaml
from build_preview import Loader, Dumper, Lambda

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

def build(setup_url=None, reduced_motion=False):
    setup_url = setup_url or json.loads((ROOT/"setup-destinations.json").read_text())["portrait"]
    if setup_url:
        url = urlsplit(setup_url)
        if url.scheme != 'https' or not url.hostname or url.username or url.password or len(setup_url) > 160:
            raise ValueError('Setup guide must be a short HTTPS URL without embedded credentials.')
    guide = setup_url
    baseline = yaml.load((ROOT / 'firmware/bedroom-direct.yaml').read_text(), Loader=Loader)
    config = {key: baseline[key] for key in ('esp32','psram','esp32_hosted','esp_ldo','output','light','i2c','display','touchscreen')}
    init = f'''alcove_setup::UI::instance().init(id(setup_body)->get_lv_font(), id(setup_small)->get_lv_font(), id(setup_heading)->get_lv_font(), id(setup_hero)->get_lv_font(), id(setup_brand)->get_lv_font(), []() {{}}, {json.dumps(guide)}, {str(reduced_motion).lower()});'''
    config.update({
        'esphome': {'name':'alcove-on-device-bench', 'friendly_name':'Alcove On-device Bench',
                    'includes':['network_keyboard.h','network_transaction.h','network_store.h','network_radio.h','on_device_ui.h'], 'on_boot':{'priority':-100, 'then':[
                        {'lambda':Lambda(init)}, {'delay':'250ms' if reduced_motion else '2200ms'},
                        {'lambda':Lambda('alcove_setup::UI::instance().finish_boot();')}]}},
        'logger': {'level':'WARN', 'logs': {'wifi':'ERROR'}},
        # Synthetic unreachable fallback meets ESPHome's STA schema. User-saved Wi-Fi
        # takes precedence on reboot. No AP, portal, API, web OTA or real credentials.
        'wifi': {'id':'setup_wifi', 'ssid':'Alcove-Unconfigured-Bench', 'password':'synthetic-unconfigured-only',
                 'reboot_timeout':'0s', 'fast_connect':True},
        'text_sensor':[{'platform':'wifi_info','scan_results':{'id':'setup_scans','internal':True,
            'on_value':[{'lambda':Lambda('alcove_setup::UI::instance().scan_notice();')}]}}],
        'font':[{'file':str(ROOT/'custom_components/touchscreen_controller/frontend/assets'/f'Manrope-{weight}.ttf'),
                 'id':'setup_'+name,'size':size} for name,size,weight in [('small',18,400),('body',22,400),('heading',32,500),('hero',44,500),('brand',64,500)]],
        # Hidden widgets request the LVGL features used by the native C++ UI.
        'lvgl':{'displays':['tft_display'],'touchscreens':['tft_touch'],'bg_color':'0xF6F4EB',
                'text_font':'setup_body','widgets':[
                    {'obj':{'hidden':True,'widgets':[
                        {'textarea':{'id':'feature_textarea','one_line':True}},
                        {'keyboard':{'textarea':'feature_textarea','text_font':'montserrat_18'}},
                        {'qrcode':{'size':80,'text':'feature'}},
                        {'button':{'widgets':[{'label':{'text':''}}]}}
                    ]}}
                ]},
        'interval':[{'interval':'250ms','then':[{'lambda':Lambda('alcove_setup::UI::instance().tick();')}]}]
    })
    return config

if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--setup-url')
    parser.add_argument('--reduced-motion',action='store_true')
    args=parser.parse_args()
    config=build(args.setup_url,args.reduced_motion)
    text='# ISOLATED ON-DEVICE PROVISIONING BENCH. Pairing absent; no upload authorized.\n'+yaml.dump(config,Dumper=Dumper,sort_keys=False)
    for extension in ('yaml','txt'):
        (HERE/f'on-device-bench.{extension}').write_text(text)
