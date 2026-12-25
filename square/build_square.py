"""Build the square product configuration through the shared Alcove generators."""
from pathlib import Path
import runpy
import sys
import yaml

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'firmware'))
sys.path.insert(0,str(ROOT/'provisioning'))
from display_profiles import profile
from build_preview import Loader,Dumper,Lambda
from build_pairing import build as pairing


def build(hardware_file='hardware.yaml'):
    hardware=yaml.safe_load((HERE/hardware_file).read_text())
    result=runpy.run_path(str(ROOT/'firmware/build_design.py'),init_globals={
        'DISPLAY_PROFILE':profile('square'),'HARDWARE_CONFIG':hardware,'WRITE_OUTPUT':False})
    c=pairing(yaml.load(result['text'],Loader=Loader))
    c['esphome']['name']='alcove-square'
    c['esphome']['friendly_name']='Alcove Square'
    c['esphome']['project']={'name':'alcove.square-s3','version':__import__('build_firmware_update').VERSION}
    c['esphome']['build_path']=str(HERE/'.build/product')
    c['alcove_discovery']={'model':'kitchen_s3'}
    c['logger'].update(hardware_uart='UART0',baud_rate=115200)
    c['esp32'].setdefault('framework',{}).setdefault('sdkconfig_options',{}).update({'CONFIG_ESP_CONSOLE_UART_DEFAULT':'y','CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG':'n'})
    for step in c['esphome']['on_boot']['then']:
        if 'lambda' in step and 'RecoveryUI::instance().show(800,' in str(step['lambda']):
            step['lambda']=Lambda(str(step['lambda']).replace('show(800,','show(480,'))
        if 'lambda' in step and 'ui.init(' in step['lambda']:
            step['lambda']=Lambda(str(step['lambda']).replace('ui.init(', 'ui.configure_height(480);ui.init('))
    return c


def build_waveshare():
    """The same product on a Waveshare ESP32-S3-Touch-LCD-4, which has its own firmware line."""
    c=build('hardware-waveshare.yaml')
    c['esphome']['name']='alcove-square'
    c['esphome']['project']['name']='alcove.square-s3-ws4'
    c['esphome']['build_path']=str(HERE/'.build/product-ws4')
    # This board's USB-C is the chip's built-in USB, and the flashers read the startup log from it.
    c['logger'].update(hardware_uart='USB_SERIAL_JTAG')
    options=c['esp32']['framework']['sdkconfig_options']
    del options['CONFIG_ESP_CONSOLE_UART_DEFAULT'],options['CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG']
    # Reset the touch chip before its driver starts, holding the interrupt line low to select address 0x5D.
    # Check it came up (see waveshare_touch.h); if not, try twice more, then tell the owner to unplug.
    c['esphome']['includes'].append(str(HERE/'waveshare_touch.h'))
    c['globals'].append({'id':'touch_fault','type':'bool','initial_value':'false'})
    c['esphome']['on_boot']=[{'priority':700,'then':[{'lambda':Lambda(WS4_TOUCH_RESET)}]},c['esphome']['on_boot']]
    c['esphome']['on_boot'][1]['then'].append({'lambda':Lambda('if(id(touch_fault))alcove_ws4::TouchWarning::instance().show(480,id(design_font_22)->get_lv_font());')})
    c['touchscreen'][0]['on_touch'].insert(0,{'lambda':Lambda('alcove_ws4::TouchWarning::instance().hide();')})
    # Home Assistant shows a repair notice while this is on (touch_report.py in the integration).
    # A touch hides the warning, which proves touch works, so the report clears with it.
    c.setdefault('binary_sensor',[]).append({'platform':'template','name':'Touch problem','id':'touch_problem',
        'device_class':'problem','entity_category':'diagnostic',
        'lambda':Lambda('return id(touch_fault)&&alcove_ws4::TouchWarning::instance().visible();')})
    # Every backlight change is a message to the expander, and a fade sends one per loop for its whole
    # length. Fewer messages leave fewer moments for a reset to land in one, so this board never fades.
    no_fades(c)
    # With touch dead, nothing can wake a dimmed screen, and backlight messages to a confused expander
    # can leave it dark: keep the warning lit at its start-up brightness instead of running idle dimming.
    for i in c['interval']:
        for step in i['then']:
            if 'lambda' in step and 'IdlePolicy::decide' in str(step['lambda']):
                step['lambda']=Lambda('if(id(touch_fault))return;\n'+str(step['lambda']))
    return c


WS4_TOUCH_RESET=('alcove_ws4::protect_restarts();auto pulse=[](){id(touch_interrupt).turn_off();id(touch_reset).turn_off();delay(20);id(touch_reset).turn_on();delay(100);};'
                 'pulse();for(int i=0;i<2&&!alcove_ws4::touch_ready(id(touchscreen_bus));i++)pulse();'
                 'id(touch_fault)=!alcove_ws4::touch_ready(id(touchscreen_bus));'
                 'if(id(touch_fault))ESP_LOGE("touch","Touch chip did not start; unplug the display for 10 seconds");')


def no_fades(node):
    """Backlight changes take effect at once: every set_transition_length() in every lambda becomes 0."""
    import re
    if isinstance(node,dict):
        for k,v in node.items():
            if isinstance(v,Lambda):node[k]=Lambda(re.sub(r'set_transition_length\(\d+\)','set_transition_length(0)',str(v)))
            else:no_fades(v)
    elif isinstance(node,list):
        for i,v in enumerate(node):
            if isinstance(v,Lambda):node[i]=Lambda(re.sub(r'set_transition_length\(\d+\)','set_transition_length(0)',str(v)))
            else:no_fades(v)


def build_waveshare_dev():
    """Bench only: the Waveshare product plus screenshots over the network. Never released."""
    from dev_screenshot import augment
    c=build_waveshare()
    c['esphome']['build_path']=str(HERE/'.build/dev-ws4')
    augment(c,Lambda)
    return c


def text(config,model=None):
    out='# ISOLATED SQUARE PRODUCT CANDIDATE. Physical QA and flash authorization required.\n'
    out+=yaml.dump(config,Dumper=Dumper,sort_keys=False,allow_unicode=True)
    if model:
        old='configure("kitchen_s3",'
        if out.count(old)!=1:raise ValueError('Firmware line not found exactly once')
        out=out.replace(old,f'configure("{model}",')
    return out


if __name__=='__main__' and sys.argv[1:]==['dev']:
    (HERE/'alcove-square-ws4-dev.yaml').write_text(text(build_waveshare_dev(),'kitchen_s3_ws4'))
elif __name__=='__main__':
    for ext in ('yaml','txt'):(HERE/f'alcove-square.{ext}').write_text(text(build()))
    (HERE/'alcove-square-ws4.yaml').write_text(text(build_waveshare(),'kitchen_s3_ws4'))
