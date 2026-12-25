"""Screen, Brightness and Display mode, offered to Home Assistant for automations.

Each one goes through the same state the display's own Settings use, and the idle
policy applies the backlight, so a change from Home Assistant can't fight dimming,
night hours or the timer alert. Turning the screen off holds the backlight at zero
until a touch, a timer alert or Home Assistant turns it back on. During night-schedule hours
a touch only wakes it dimly for 10 s. Nothing here is
saved: after a restart the screen is on, at the display's normal settings.
"""

MODES = ('light', 'dark', 'night')


def augment(c, Lambda):
    names = {}
    for kind, items in (('switch', c.get('switch', [])), ('number', c.get('number', [])), ('select', c.get('select', []))):
        for item in items:
            names[item.get('name')] = kind
    assert not {'Screen', 'Brightness', 'Display mode'} & set(names), 'screen control names already used'
    # Keep the Display mode reading current on every page, not only while Settings is open.
    track = 'alcove_display::DesignCache::instance().parse(id(saved_design),[&](JsonObject d)->bool{id(settings_mode)=id(local_mode).empty()?d["mode"].as<std::string>():id(local_mode);return true;});'
    next(s for s in c['script'] if s['id'] == 'render_design')['then'].append({'lambda': Lambda('if(!id(saved_design).empty()){' + track + '}')})
    c.setdefault('switch', []).append({
        'platform': 'template', 'name': 'Screen', 'id': 'screen_power', 'icon': 'mdi:monitor',
        # DISABLED: the default (always off) would run the off action at every start-up.
        'restore_mode': 'DISABLED',
        'lambda': Lambda('return !id(screen_off);'),
        # Through the wake shield's own tap, so it stays the same as waking by touch.
        'turn_on_action': [{'lambda': Lambda('id(screen_off)=false;lv_obj_send_event(id(idle_wake_shield),LV_EVENT_CLICKED,nullptr);')}],
        'turn_off_action': [{'lambda': Lambda('id(screen_off)=true;id(idle_latched)=true;')}],
    })
    c.setdefault('number', []).append({
        'platform': 'template', 'name': 'Brightness', 'id': 'screen_brightness', 'icon': 'mdi:brightness-6',
        'min_value': 10, 'max_value': 100, 'step': 1, 'unit_of_measurement': '%', 'mode': 'slider', 'update_interval': '1s',
        'lambda': Lambda('return float(id(local_brightness));'),
        # The idle policy picks up the new level within a second, at the dimmed level if the display is idle.
        'set_action': [{'lambda': Lambda('id(local_brightness)=int(x);if(id(settings_mode)!="night")id(active_brightness)=int(x);lv_slider_set_value(id(settings_brightness),int(x),LV_ANIM_OFF);lv_label_set_text(id(brightness_value),str_sprintf("%d%%",int(x)).c_str());')}],
    })
    pick = ''.join(f'if(m=="{m}")return std::string("{m.title()}");' for m in MODES) + 'return std::string("Light");'
    c.setdefault('select', []).append({
        'platform': 'template', 'name': 'Display mode', 'id': 'screen_mode', 'icon': 'mdi:theme-light-dark',
        'options': [m.title() for m in MODES], 'update_interval': '1s',
        'lambda': Lambda('const std::string &m=id(settings_mode);' + pick),
        # Same rules as the Settings buttons: Night remembers the day brightness and uses 20%.
        'set_action': [{'lambda': Lambda('std::string mode=x=="Night"?"night":x=="Dark"?"dark":"light";'
                                        'if(mode=="night"){if(id(settings_mode)!="night")id(active_brightness)=id(local_brightness);id(local_brightness)=20;}'
                                        'else if(id(settings_mode)=="night")id(local_brightness)=id(active_brightness);'
                                        'id(local_mode)=mode;id(settings_mode)=mode;id(idle_level)=-1;')},
                       {'script.execute': 'render_design'}],
    })
