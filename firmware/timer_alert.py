"""A finished timer takes over the screen, from any page and from the dimmed clock.

The displays have no reliable speaker, so the alert has to be seen across a room: the
whole screen pulses in the timer's colour until someone answers it. It stays up after
ten minutes but stops pulsing and lets the display dim, so a timer finishing in an empty
house doesn't flash all night.
"""


def augment(c, Lambda, spec, profile=None):
    height = profile.height if profile is not None else 800
    square = height < 800
    strings = ['module', 'target', 'cleared', 'label']
    c['globals'] += [{'id': 'timer_alert_' + n, 'type': 'std::string', 'initial_value': '""'} for n in strings]
    c['globals'] += [{'id': 'timer_alert_' + n, 'type': 'uint32_t', 'initial_value': '0'} for n in ('started', 'fill', 'ink', 'back', 'text')]
    c['globals'] += [{'id': 'timer_alert_position', 'type': 'int', 'initial_value': '0'},
                     {'id': 'timer_alert_pulse', 'type': 'bool', 'initial_value': 'false'}]

    def label(identity, text, y, h, font):
        return {'label': {'id': identity, 'text': text, 'x': 20, 'y': y, 'width': 440, 'height': h, 'text_font': font,
                          'text_align': 'CENTER', 'long_mode': 'WRAP', 'bg_opa': 'TRANSP'}}

    def answer(identity, text, y, h, action, value):
        # The command goes out as the timer's own module, then you stay on the page you were on.
        code = ('std::string page=id(active_module);id(active_module)=id(timer_alert_module);'
                'id(timer_alert_cleared)=id(timer_alert_module)+"/"+id(timer_alert_target);lv_obj_add_flag(id(timer_alert),LV_OBJ_FLAG_HIDDEN);'
                f'id(control_action)="{action}";id(control_value)="{value}";id(control_target)=id(timer_alert_target);'
                'id(send_module_command).execute();id(active_module)=page;id(render_design).execute();')
        return {'button': {'id': identity, 'x': 20, 'y': y, 'width': 440, 'height': h, 'pad_all': 8, 'radius': 16, 'border_width': 0, 'shadow_width': 0,
                           'on_click': [{'lambda': Lambda(code)}],
                           'widgets': [{'label': {'id': identity + '_label', 'text': text, 'align': 'CENTER', 'text_font': 'design_font_26'}}]}}

    title_y, name_y = (84, 130) if square else (240, 292)
    dismiss_y, more_y = (300, 396) if square else (600, 700)
    c['lvgl']['widgets'].append({'obj': {
        'id': 'timer_alert', 'x': 0, 'y': 0, 'width': 480, 'height': height, 'pad_all': 0, 'border_width': 0, 'radius': 0,
        'hidden': True, 'clickable': True, 'scrollable': False, 'bg_opa': 'COVER',
        'widgets': [label('timer_alert_title', "Time's up", title_y, 44, 'design_semi_30'),
                    label('timer_alert_name', 'Timer', name_y, 92, 'design_font_34'),
                    answer('timer_alert_dismiss', 'Dismiss', dismiss_y, 88, 'dismiss', ''),
                    answer('timer_alert_more', '+1 minute', more_y, 64, 'start', '60')]}})

    show = r'''auto *alert=id(timer_alert);
std::string palette,mode;uint32_t bg=0,fg=0,surface=0,color=0,ink=0;
alcove_display::DesignCache::instance().parse(id(saved_design),[&](JsonObject d)->bool{palette=d["palette"].as<std::string>();mode=id(local_mode).empty()?d["mode"].as<std::string>():id(local_mode);return true;});
const int index=id(timer_alert_position)%4;
THEMES
id(timer_alert_fill)=color;id(timer_alert_ink)=ink;id(timer_alert_back)=bg;id(timer_alert_text)=fg;
lv_label_set_text(id(timer_alert_name),id(timer_alert_label).c_str());
lv_obj_set_style_bg_color(id(timer_alert_dismiss),lv_color_hex(fg),0);lv_obj_set_style_text_color(id(timer_alert_dismiss_label),lv_color_hex(bg),0);
lv_obj_set_style_bg_color(id(timer_alert_more),lv_color_hex(surface),0);lv_obj_set_style_text_color(id(timer_alert_more_label),lv_color_hex(fg),0);
lv_obj_set_style_bg_color(alert,lv_color_hex(color),0);for(auto *o:{id(timer_alert_title),id(timer_alert_name)})lv_obj_set_style_text_color(o,lv_color_hex(ink),0);
id(timer_alert_pulse)=true;id(timer_alert_started)=millis();
// Wake everything first: the dim shield and clock would otherwise sit on top of the alert.
id(screen_off)=false;id(idle_latched)=false;lv_display_trigger_activity(lv_display_get_default());lv_obj_add_flag(id(idle_wake_shield),LV_OBJ_FLAG_HIDDEN);lv_obj_add_flag(id(ambient_layer),LV_OBJ_FLAG_HIDDEN);
auto call=id(display_backlight).turn_on();call.set_brightness(id(local_brightness)/100.0f);call.set_transition_length(150);call.perform();id(idle_level)=id(local_brightness);
lv_obj_clear_flag(alert,LV_OBJ_FLAG_HIDDEN);lv_obj_move_foreground(alert);'''
    themes = ''
    for palette, modes in spec['themes'].items():
        for mode, t in modes.items():
            themes += f'if(palette=="{palette}"&&mode=="{mode}"){{bg=0x{t["background"][1:]};fg=0x{t["text"][1:]};surface=0x{t["card"][1:]};'
            themes += ''.join(f'if(index=={i}){{color=0x{t["steps"][i][1:]};ink=0x{t["inks"][i][1:]};}}' for i in range(4)) + '}\n'
    c['script'].append({'id': 'show_timer_alert', 'then': [{'lambda': Lambda(show.replace('THEMES', themes))}]})

    watch = r'''if(id(saved_design).empty()||id(saved_context).empty()||uint32_t(millis()-id(context_received))>=30000||alcove_setup::UI::instance().visible)return;
std::string module,target;
json::parse_json(id(saved_context),[&](JsonObject ctx)->bool{for(JsonObject m:ctx["controls"].as<JsonArray>())for(JsonObject t:m["targets"].as<JsonArray>())if(module.empty()&&t["finished"].as<bool>()){module=m["id"].as<std::string>();target=t["id"].as<std::string>();}return true;});
auto *alert=id(timer_alert);
if(module.empty()){id(timer_alert_cleared).clear();lv_obj_add_flag(alert,LV_OBJ_FLAG_HIDDEN);return;}
const std::string key=module+"/"+target;
// Answered here, and Home Assistant hasn't reported it back yet.
if(key==id(timer_alert_cleared))return;
if(!lv_obj_has_flag(alert,LV_OBJ_FLAG_HIDDEN)&&module==id(timer_alert_module)&&target==id(timer_alert_target))return;
id(timer_alert_module)=module;id(timer_alert_target)=target;id(timer_alert_label).clear();
alcove_display::DesignCache::instance().parse(id(saved_design),[&](JsonObject d)->bool{int position=0;for(JsonObject m:d["modules"].as<JsonArray>())if(m["enabled"].as<bool>()){if(m["id"].as<std::string>()==module){id(timer_alert_position)=position;id(timer_alert_label)=m["label"].as<std::string>();for(JsonObject item:m["items"].as<JsonArray>())if(item["id"].as<std::string>()==target)id(timer_alert_label)=item["label"].as<std::string>();}position++;}return true;});
id(show_timer_alert).execute();'''
    next(s for s in c['script'] if s['id'] == 'render_design')['then'].append({'lambda': Lambda(watch)})

    pulse = r'''auto *alert=id(timer_alert);if(lv_obj_has_flag(alert,LV_OBJ_FLAG_HIDDEN))return;
const bool pulsing=uint32_t(millis()-id(timer_alert_started))<600000;
id(timer_alert_pulse)=pulsing?!id(timer_alert_pulse):true;
if(pulsing)lv_display_trigger_activity(lv_display_get_default());
const bool lit=id(timer_alert_pulse);
lv_obj_set_style_bg_color(alert,lv_color_hex(lit?id(timer_alert_fill):id(timer_alert_back)),0);
for(auto *o:{id(timer_alert_title),id(timer_alert_name)})lv_obj_set_style_text_color(o,lv_color_hex(lit?id(timer_alert_ink):id(timer_alert_text)),0);'''
    c['interval'].append({'interval': '1s', 'then': [{'lambda': Lambda(pulse)}]})
