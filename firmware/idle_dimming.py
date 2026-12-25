"""Idle backlight policy with a wake-only touch shield."""
from pathlib import Path

def augment(c,Lambda):
 c['esphome']['includes'].append(str(Path(__file__).with_name('idle_policy.h')))
 c['globals'] += [{'id':'idle_latched','type':'bool','initial_value':'false'},{'id':'idle_level','type':'int','initial_value':'-1'},{'id':'screen_off','type':'bool','initial_value':'false'},{'id':'music_playing','type':'bool','initial_value':'false'},{'id':'wake_level','type':'int','initial_value':'100'},{'id':'night_keeps_off','type':'bool','initial_value':'false'}]
 # During night-schedule hours a tap leaves Screen off set, so the display goes dark again after the wake window.
 wake='''if(!id(night_keeps_off))id(screen_off)=false;id(idle_latched)=false;lv_display_trigger_activity(lv_display_get_default());auto call=id(display_backlight).turn_on();call.set_brightness(id(wake_level)/100.0f);call.set_transition_length(150);call.perform();id(idle_level)=id(wake_level);lv_obj_add_flag(id(idle_wake_shield),LV_OBJ_FLAG_HIDDEN);'''
 c['lvgl']['widgets'].append({'obj':{'id':'idle_wake_shield','x':0,'y':0,'width':480,'height':800,'bg_opa':'TRANSP','border_width':0,'hidden':True,'clickable':True,'scrollable':False,'on_click':[{'lambda':Lambda(wake)}]}})
 code='''bool setup=alcove_setup::UI::instance().visible;int level=id(local_brightness),home_after=120;
// A countdown someone opened stays on screen: no dimming, and no return to Home.
if(!setup&&!id(active_module).empty()&&!id(saved_context).empty()&&uint32_t(millis()-id(context_received))<30000){bool counting=false;json::parse_json(id(saved_context),[&](JsonObject ctx)->bool{for(JsonObject m:ctx["controls"].as<JsonArray>())if(m["id"].as<std::string>()==id(active_module))for(JsonObject t:m["targets"].as<JsonArray>())if(t["remaining"].is<int>()&&(t["state"].as<std::string>()=="active"||t["state"].as<std::string>()=="paused"))counting=true;return true;});if(counting)lv_display_trigger_activity(lv_display_get_default());}
int delay=0,dim=25,start=1320,end=420,night_brightness=5,minute=-1,evening_limit=100,sunset=-1,sunrise=-1;bool schedule=false,evening=false;
if(!setup&&!id(saved_design).empty())json::parse_json(id(saved_design),[&](JsonObject d)->bool{
delay=60;
if(d["behavior"].is<JsonObject>()){auto b=d["behavior"];delay=b["dim_after_s"].as<int>();dim=b["dim_brightness"].as<int>();start=b["night_start"].as<int>();end=b["night_end"].as<int>();night_brightness=b["night_brightness"].as<int>();schedule=b["night_enabled"].as<bool>();if(b["home_after_s"].is<int>())home_after=b["home_after_s"].as<int>();if(b["evening_enabled"].is<bool>()&&b["evening_brightness"].is<int>()){evening=b["evening_enabled"].as<bool>();evening_limit=b["evening_brightness"].as<int>();}}
uint32_t elapsed=uint32_t(millis()-id(context_received));
if(!id(saved_context).empty()&&elapsed<86400000)json::parse_json(id(saved_context),[&](JsonObject ctx)->bool{if(ctx["minute_of_day"].is<int>()){int m=ctx["minute_of_day"].as<int>();if(m>=0&&m<1440)minute=(m+elapsed/60000)%1440;}if(ctx["sunset_minute"].is<int>()&&ctx["sunrise_minute"].is<int>()){int s=ctx["sunset_minute"].as<int>(),r=ctx["sunrise_minute"].as<int>();if(s>=0&&s<1440&&r>=0&&r<1440){sunset=s;sunrise=r;}}return true;});
return true;});
// Screen off from Home Assistant: dark until a touch, the timer alert or Home Assistant wakes it. During night hours a touch only wakes it dimly and briefly.
alcove_display::IdlePolicy::Level policy{level,false,level};
if(!setup)policy=alcove_display::IdlePolicy::decide(id(idle_latched)?UINT32_MAX:lv_display_get_inactive_time(lv_display_get_default()),delay,alcove_display::IdlePolicy::evening_cap(id(local_brightness),evening,evening_limit,minute,sunset,sunrise),dim,id(screen_off),schedule,minute,start,end,night_brightness);
level=policy.level;id(wake_level)=policy.wake;id(night_keeps_off)=policy.keep_off;
if(policy.idle){id(idle_latched)=true;lv_obj_clear_flag(id(idle_wake_shield),LV_OBJ_FLAG_HIDDEN);lv_obj_move_foreground(id(idle_wake_shield));}else {id(idle_latched)=false;lv_obj_add_flag(id(idle_wake_shield),LV_OBJ_FLAG_HIDDEN);}
if(level!=id(idle_level)){auto call=id(display_backlight).turn_on();call.set_brightness(level/100.0f);call.set_transition_length(600);call.perform();id(idle_level)=level;}
// Music playing on a speaker assigned to this display: the Music page comes up, and stays instead of Home or the clock.
std::string music_module,music_target;
if(!setup&&!id(saved_design).empty()&&!id(saved_context).empty()&&uint32_t(millis()-id(context_received))<30000){
 std::vector<std::string> music;
 alcove_display::DesignCache::instance().parse(id(saved_design),[&](JsonObject d)->bool{for(JsonObject m:d["modules"].as<JsonArray>())if(m["enabled"].as<bool>()&&m["type"].as<std::string>()=="music")music.push_back(m["id"].as<std::string>());return true;});
 if(!music.empty())json::parse_json(id(saved_context),[&](JsonObject ctx)->bool{for(const auto &want:music)for(JsonObject m:ctx["controls"].as<JsonArray>())if(music_module.empty()&&m["id"].as<std::string>()==want)for(JsonObject t:m["targets"].as<JsonArray>())if(music_target.empty()&&t["state"].as<std::string>()=="playing"){music_module=want;music_target=t["id"].as<std::string>();}return true;});
}
// After a pause the hold lasts 3 minutes on the speaker that was last playing, if its module is still shown.
static alcove_display::MusicHold music_hold;static std::string held_module,held_target;
if(!music_module.empty()){held_module=music_module;held_target=music_target;}
const bool held=music_hold.held(!music_module.empty(),millis());
if(music_module.empty()&&held&&!setup&&!id(saved_design).empty()){bool shown=false;alcove_display::DesignCache::instance().parse(id(saved_design),[&](JsonObject d)->bool{for(JsonObject m:d["modules"].as<JsonArray>())if(m["enabled"].as<bool>()&&m["id"].as<std::string>()==held_module)shown=true;return true;});if(shown){music_module=held_module;music_target=held_target;}}
id(music_playing)=!music_module.empty();
static alcove_display::MusicFocus music_focus;
const bool on_music=id(music_playing)&&id(active_module)==music_module&&!id(drawer_visible);
const bool music_busy=id(control_waiting)||id(motion_busy)||!lv_obj_has_flag(id(timer_alert),LV_OBJ_FLAG_HIDDEN);
const bool open_music=music_focus.open(id(music_playing),on_music,id(active_module)=="settings"||id(drawer_visible),music_busy,lv_display_get_inactive_time(lv_display_get_default()),home_after>0?uint32_t(home_after)*1000:0);
if(setup)lv_display_trigger_activity(lv_display_get_default());
else if(open_music){
 if(id(drawer_visible))id(settle_settings_drawer).execute(false);
 id(active_module)=music_module;id(extra_module)=music_module;id(extra_selected)=music_target;id(extra_options)=0;id(source_page)=0;id(render_design).execute();
}
// Return to Home through the Home button's own path, so every page state resets as it does for a tap.
else if(!id(music_playing)&&!id(saved_design).empty()&&home_after>0&&!id(control_waiting)&&!id(motion_busy)&&lv_display_get_inactive_time(lv_display_get_default())>=uint32_t(home_after)*1000){
 if(id(drawer_visible))id(settle_settings_drawer).execute(false);
 else if(!id(active_module).empty())lv_obj_send_event(id(design_home),LV_EVENT_CLICKED,nullptr);
}'''
 c.setdefault('interval',[]).append({'interval':'1s','then':[{'lambda':Lambda(code)}]})
