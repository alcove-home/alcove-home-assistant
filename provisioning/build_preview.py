"""LEGACY PORTAL EXPERIMENT — superseded by touchscreen-first setup design.
Generate a SYNTHETIC provisioning bench firmware; never a factory image.
Reads only the tracked synthetic hardware baseline, never household configuration.
"""
from pathlib import Path
import json
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
class Lambda(str):
    pass
class Loader(yaml.SafeLoader):
    pass
class Dumper(yaml.SafeDumper):
    pass
Loader.add_constructor('!lambda', lambda loader, node: Lambda(loader.construct_scalar(node)))
Dumper.add_representer(Lambda, lambda dumper, value: dumper.represent_scalar('!lambda', str(value), style='|'))

def build(reduced_motion=False):
    baseline = yaml.load((ROOT / 'firmware/bedroom-direct.yaml').read_text(), Loader=Loader)
    config = {key: baseline[key] for key in ('esp32', 'psram', 'esp32_hosted', 'esp_ldo', 'output', 'light', 'i2c', 'display', 'touchscreen')}
    palette = json.loads((ROOT / 'design/tokens.json').read_text())['palettes']['coastal']
    def color(key):
        return '0x' + palette['light'][key][1:]
    def label(identity, text, y, size=22):
        return {'label': {'id': identity, 'text': text, 'x': 32, 'y': y, 'width': 416, 'long_mode': 'WRAP', 'text_font': f'manrope_{size}'}}
    config.update({
        'esphome': {'name': 'alcove-setup-bench', 'friendly_name': 'Alcove Setup Bench'},
        'logger': {'level': 'WARN'},
        'wifi': {'id': 'setup_wifi', 'reboot_timeout': '0s', 'ap': {'ssid': 'Alcove-BENCH', 'password': 'synthetic-setup-only', 'ap_timeout': '1s'},
                 'on_connect': [{'lvgl.label.update': {'id': 'setup_title', 'text': 'Wi-Fi connected'}}, {'lvgl.label.update': {'id': 'setup_help', 'text': 'Reconnect your phone to home Wi-Fi.\n\nNext: add Alcove in Home Assistant.\n\nPairing is not implemented in this bench build.'}}, {'lvgl.widget.hide': 'setup_qr'}],
                 'on_disconnect': [{'lvgl.label.update': {'id': 'setup_title', 'text': 'Check your Wi-Fi'}}, {'lvgl.label.update': {'id': 'setup_help', 'text': 'Could not stay connected. Check the network and password in the setup portal.\n\nJoin Alcove-BENCH, then open 192.168.4.1.'}}, {'lvgl.widget.show': 'setup_qr'}]},
        'captive_portal': {},
        # Stock portal auto-loads browser OTA: a documented shipping blocker.
        'font': [{'file': str(ROOT / 'custom_components/touchscreen_controller/frontend/assets' / f'Manrope-{weight}.ttf'), 'id': f'manrope_{size}', 'size': size} for size, weight in ((22, 400), (32, 500))],
        'lvgl': {'displays': ['tft_display'], 'touchscreens': ['tft_touch'], 'bg_color': color('background'), 'text_color': color('text'), 'text_font': 'manrope_22',
                 'widgets': [label('wordmark', 'alcove.', 30, 32), label('setup_title', 'Welcome home', 114, 32), label('setup_help', 'Scan to join setup Wi-Fi.\nThen choose your home network on your phone.', 180),
                             {'qrcode': {'id': 'setup_qr', 'x': 112, 'y': 320, 'size': 256, 'text': 'WIFI:T:WPA;S:Alcove-BENCH;P:synthetic-setup-only;;', 'dark_color': '0x000000', 'light_color': '0xFFFFFF'}},
                             label('manual_help', 'Setup page: 192.168.4.1\n2.4 GHz home Wi-Fi required', 610), label('bench_notice', 'LOCAL BENCH PROTOTYPE\nSynthetic credentials - do not ship', 710)]},
    })
    # Opaque splash covers setup while Wi-Fi status continues updating beneath it.
    # Match established website wordmark: Manrope 500, tight spacing, ocean dot.
    config['font'].append({'file': str(ROOT / 'custom_components/touchscreen_controller/frontend/assets/Manrope-500.ttf'), 'id': 'startup_wordmark', 'size': 56, 'glyphs': 'alcove.'})
    logo = {'obj': {'id': 'startup_logo', 'align': 'CENTER', 'width': 'SIZE_CONTENT', 'height': 'SIZE_CONTENT', 'bg_opa': 'TRANSP', 'border_width': 0, 'pad_all': 0, 'layout': {'type': 'FLEX', 'flex_flow': 'ROW', 'flex_align_cross': 'CENTER'}, 'widgets': [
        {'label': {'text': 'alcove', 'text_font': 'startup_wordmark'}},
        {'label': {'text': '.', 'text_font': 'startup_wordmark', 'text_color': '0x356B80'}}]}}
    config['lvgl']['widgets'].append({'obj': {'id': 'startup_cover', 'x': 0, 'y': 0, 'width': 480, 'height': 800, 'bg_color': color('background'), 'bg_opa': 'COVER', 'border_width': 0, 'radius': 0, 'pad_all': 0, 'scrollable': False, 'widgets': [logo]}})
    # Use native ease-out; no network request or sound; never wait for Wi-Fi.
    animation = Lambda('''lv_obj_set_style_opa(id(startup_logo), LV_OPA_TRANSP, 0);
    lv_anim_t a;
    lv_anim_init(&a);
    lv_anim_set_var(&a, id(startup_logo));
    lv_anim_set_values(&a, 0, 255);
    lv_anim_set_time(&a, 260);
    lv_anim_set_path_cb(&a, lv_anim_path_ease_out);
    lv_anim_set_exec_cb(&a, [](void *obj, int32_t value) {
      lv_obj_set_style_opa(static_cast<lv_obj_t *>(obj), value, 0);
    });
    lv_anim_start(&a);''')
    config['esphome']['on_boot'] = {'priority': -100, 'then':
        ([{'delay': '200ms'}] if reduced_motion else [{'lambda': animation}, {'delay': '900ms'}])
        + [{'lvgl.widget.hide': 'startup_cover'}]}
    # Two-color permanent wordmark, matching the same established renderer.
    config['lvgl']['widgets'][0] = {'obj': {'id': 'setup_wordmark', 'x': 32, 'y': 30, 'width': 'SIZE_CONTENT', 'height': 'SIZE_CONTENT', 'pad_all': 0, 'border_width': 0, 'bg_opa': 'TRANSP', 'layout': {'type': 'FLEX', 'flex_flow': 'ROW'}, 'widgets': [
        {'label': {'text': 'alcove', 'text_font': 'manrope_32'}},
        {'label': {'text': '.', 'text_font': 'manrope_32', 'text_color': '0x356B80'}}]}}
    config['esphome']['on_boot']['then'].insert(0, {'lambda': Lambda('for (auto *group : {id(startup_logo), id(setup_wordmark)}) { lv_obj_set_style_pad_column(group, 0, 0); lv_obj_set_style_text_letter_space(lv_obj_get_child(group, 0), -1, 0); }')})
    return config

if __name__ == '__main__':
    (HERE / 'bench.yaml').write_text('# SYNTHETIC BENCH ONLY. Do not upload without authorization.\n' + yaml.dump(build(), Dumper=Dumper, sort_keys=False))
