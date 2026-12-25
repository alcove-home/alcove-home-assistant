#pragma once
#include "esp_system.h"
#include "nvs.h"

#include "esphome.h"
#include "network_radio.h"
#include "network_keyboard.h"
#include <algorithm>
#include <cctype>
#include <functional>
#include <string>
#include <vector>

// Isolated provisioning bench UI. No native API, pairing endpoint, or web server.
namespace alcove_setup {
struct Network { std::string ssid; bool secured; int rssi; };
enum class Page { WELCOME, NETWORKS, PASSWORD, CONNECTING, ERROR, CONNECTED, DISCONNECTED, PAIR_RESET, HELP, RESET_OPTIONS, ERASE, ABOUT };
class UI {
 public:
  const lv_font_t *body{}, *small{}, *heading{}, *hero{}, *brand{};
  lv_font_t keyboard_font{};
  std::string guide_link;
  lv_obj_t *guide_quiet{}, *guide_qr{}, *guide_title{}, *guide_caption{};
  lv_obj_t *content{}, *dock{}, *splash{}, *password_field{}, *ssid_field{}, *keyboard{}, *message{};
  std::function<void()> connect;
  std::function<void()> on_exit, on_network_change, on_pairing_reset;
  std::function<bool()> ha_reachable, on_first_connected;
  NetworkRadio radio;
  NetworkTransaction<NetworkRadio> transaction{radio};
  NetworkStage last_stage=NetworkStage::IDLE;
  lv_obj_t *overlay{}, *network_status{};
  bool returning=false, visible=true, setup_complete=false;
  uint32_t network_started=0;
  std::string ssid, password;
  bool submit_pending=false;
  bool initialized=false, busy=false, scan_ready=false, manual=false, secured=true;
  bool booting=true, reduced=false;
  Page page=Page::WELCOME;
  std::vector<Network> networks;
  size_t offset=0;
  int display_height=800;
  bool compact_pending=false,compact_error=false;
  lv_obj_t *compact_cancel{}, *compact_aux{}, *pairing_modal{};
  struct CompactItem {lv_obj_t *object;int x,y;};
  std::vector<CompactItem> compact_items;
  void configure_height(int height){display_height=height;}
  bool compact()const{return display_height==480;}
  static UI &instance() { static UI ui; return ui; }

  static void wipe(std::string &value) {
    if (!value.empty()) { volatile char *p=&value[0]; for(size_t i=0;i<value.size();++i) p[i]=0; }
    value.clear();
  }
  static void event(lv_event_t *e) {
    const auto code=static_cast<int>(reinterpret_cast<intptr_t>(lv_event_get_user_data(e)));
    instance().action(code);
  }
  static void field_focus(lv_event_t *e) {
    auto &ui=instance();
    if(ui.keyboard) lv_keyboard_set_textarea(ui.keyboard, static_cast<lv_obj_t *>(lv_event_get_target(e)));
    if(ui.compact()){if(ui.message)lv_label_set_text(ui.message,"");ui.compact_pending=true;}
  }
  static void field_ready(lv_event_t *e) {
    auto &ui=instance();
    if(ui.busy||ui.page!=Page::PASSWORD)return;
    // Defer until the keyboard event finishes before destroying its widgets.
    if(alcove_network_keyboard_ready(e,ui.keyboard,ui.ssid_field,ui.password_field))
      ui.submit_pending=true;
    ui.compact_pending=true;
  }

  static void anim(lv_obj_t *obj, lv_anim_exec_xcb_t exec, int from, int to,
                   uint32_t duration, uint32_t delay=0) {
    lv_anim_t a; lv_anim_init(&a); lv_anim_set_var(&a,obj);
    lv_anim_set_values(&a,from,to); lv_anim_set_time(&a,duration); lv_anim_set_delay(&a,delay);
    lv_anim_set_path_cb(&a,lv_anim_path_ease_out); lv_anim_set_exec_cb(&a,exec); lv_anim_start(&a);
  }
  static void opacity(void *obj,int32_t v) { lv_obj_set_style_opa(static_cast<lv_obj_t *>(obj),v,0); }
  static void xpos(void *obj,int32_t v) { lv_obj_set_x(static_cast<lv_obj_t *>(obj),v); }
  static void ypos(void *obj,int32_t v) { lv_obj_set_y(static_cast<lv_obj_t *>(obj),v); }
  static void width(void *obj,int32_t v) { lv_obj_set_width(static_cast<lv_obj_t *>(obj),v); }
  uint32_t theme_bg=0xF6F4EB,theme_fg=0x293F45,theme_surface=0xFFFDF6,theme_accent=0xA8BFB1,theme_muted=0x5A7177,theme_dot=0x356B80,theme_button_ink=0x000000;
  void set_theme(uint32_t bg,uint32_t fg,uint32_t surface,uint32_t accent,uint32_t muted,uint32_t dot,uint32_t button_ink) {
    theme_bg=bg;theme_fg=fg;theme_surface=surface;theme_accent=accent;theme_muted=muted;theme_dot=dot;theme_button_ink=button_ink;
    lv_obj_set_style_bg_color(overlay,lv_color_hex(bg),0);lv_obj_set_style_bg_color(content,lv_color_hex(bg),0);
  }
  uint32_t adapt(uint32_t value)const {
    if(value==0xF6F4EB)return theme_bg;if(value==0x293F45)return theme_fg;
    if(value==0xFFFDF6)return theme_surface;if(value==0xA8BFB1)return theme_accent;
    if(value==0x5A7177)return theme_muted;if(value==0x356B80)return theme_dot;
    return value;
  }
  lv_color_t ink() const { return lv_color_hex(theme_fg); }
  lv_color_t background()const { return lv_color_hex(theme_bg); }
  lv_obj_t *box(lv_obj_t *parent,int x,int y,int w,int h,uint32_t fill=0xF6F4EB) {
    auto *o=lv_obj_create(parent); lv_obj_remove_style_all(o);
    lv_obj_set_pos(o,x,y); lv_obj_set_size(o,w,h);
    lv_obj_set_style_bg_color(o,lv_color_hex(adapt(fill)),0); lv_obj_set_style_bg_opa(o,LV_OPA_COVER,0);
    lv_obj_clear_flag(o,LV_OBJ_FLAG_SCROLLABLE); return o;
  }
  lv_obj_t *label(lv_obj_t *parent,const std::string &text,int x,int y,int w,const lv_font_t *font=nullptr,uint32_t color=0x293F45) {
    auto *o=lv_label_create(parent); lv_obj_set_pos(o,x,y); lv_obj_set_width(o,w);
    lv_obj_set_style_text_font(o,font?font:body,0); lv_obj_set_style_text_color(o,lv_color_hex(adapt(color)),0);
    lv_obj_set_style_bg_opa(o,LV_OPA_TRANSP,0); lv_label_set_long_mode(o,LV_LABEL_LONG_WRAP);
    lv_label_set_text(o,text.c_str()); return o;
  }
  lv_obj_t *button(const std::string &text,int x,int y,int w,int h,int code,uint32_t fill=0xFFFDF6) {
    auto *o=lv_btn_create(content); lv_obj_remove_style_all(o);
    lv_obj_set_pos(o,x,y); lv_obj_set_size(o,w,h); lv_obj_set_style_radius(o,16,0);
    lv_obj_set_style_bg_color(o,lv_color_hex(adapt(fill)),0);lv_obj_set_style_bg_opa(o,LV_OPA_COVER,0);
    lv_obj_set_style_bg_color(o,lv_color_hex(0xD8C8A4),LV_STATE_PRESSED);
    lv_obj_add_event_cb(o,event,LV_EVENT_CLICKED,reinterpret_cast<void *>(static_cast<intptr_t>(code)));
    auto *l=label(o,text,20,0,w-40);lv_obj_set_style_text_color(l,lv_color_hex(fill==0xA8BFB1?theme_button_ink:theme_fg),0);lv_obj_align(l,LV_ALIGN_LEFT_MID,20,0); return o;
  }
  void wordmark(lv_obj_t *parent,int x,int y,const lv_font_t *font) {
    auto *word=label(parent,"alcove",x,y,180,font);
    lv_obj_set_style_text_letter_space(word,-1,0);lv_obj_set_width(word,LV_SIZE_CONTENT);lv_obj_update_layout(word);
    label(parent,".",x+lv_obj_get_width(word),y,28,font,0x356B80);
  }
  void guide_size(bool large) {
    if(!dock)return;
    large=large&&!compact(); // Keep the square guide dock compact so setup text remains visible.
    lv_obj_set_pos(dock,0,display_height-(large?224:120));lv_obj_set_size(dock,480,large?224:120);
    if(compact())lv_obj_set_height(content,returning&&setup_complete?display_height:display_height-(large?224:120)-(large?0:12));
    lv_obj_set_pos(guide_quiet,32,14);lv_obj_set_size(guide_quiet,large?196:92,large?196:92);
    lv_qrcode_set_size(guide_qr,large?196:92);lv_obj_center(guide_qr);lv_qrcode_update(guide_qr,guide_link.data(),guide_link.size());
    lv_obj_set_pos(guide_title,large?248:144,large?48:24);lv_obj_set_width(guide_title,large?212:300);
    lv_obj_set_pos(guide_caption,large?248:144,large?100:57);lv_obj_set_width(guide_caption,large?212:300);
    lv_label_set_text(guide_title,large?"Setup guide":"A little guidance?");
  }
  void reset(Page next) {
    if(pairing_modal){lv_obj_delete(pairing_modal);pairing_modal=nullptr;}
    if(compact_cancel){lv_obj_del(compact_cancel);compact_cancel=nullptr;}
    if(compact_aux){lv_obj_del(compact_aux);compact_aux=nullptr;}
    compact_items.clear();compact_pending=compact();
    guide_size(next==Page::HELP);
    submit_pending=false; page=next; network_status=nullptr; password_field=nullptr; ssid_field=nullptr; keyboard=nullptr; message=nullptr;
    lv_obj_clean(content);lv_obj_scroll_to_y(content,0,LV_ANIM_OFF);wordmark(content,32,30,heading);
    if(compact())lv_obj_add_flag(content,LV_OBJ_FLAG_HIDDEN);
  }
  void init(const lv_font_t *b,const lv_font_t *s,const lv_font_t *h,const lv_font_t *he,const lv_font_t *br,
            std::function<void()> fn,const char *guide,bool reduce) {
    guide_link=guide;body=b;small=s;heading=h;hero=he;brand=br;connect=std::move(fn); reduced=reduce;
    keyboard_font=*body;keyboard_font.fallback=&lv_font_montserrat_18;radio.initialize();
    overlay=box(lv_scr_act(),0,0,480,display_height);
    content=box(overlay,0,0,480,display_height-120); welcome();lv_obj_add_flag(content,LV_OBJ_FLAG_HIDDEN);
    splash=box(overlay,0,0,480,display_height-120);
    // Dedicated clipping window reveals the real wordmark, with its dot moving into place.
    auto *clip=box(splash,140,300,0,90);
    auto *word=label(clip,"alcove",0,0,220,brand);lv_obj_set_style_text_letter_space(word,-1,0);
    lv_obj_set_width(word,LV_SIZE_CONTENT);lv_obj_update_layout(word);
    int word_width=lv_obj_get_width(word);
    int left=(480-word_width-18)/2;lv_obj_set_x(clip,left);
    auto *dot=label(splash,".",left+word_width,300,28,brand,0x356B80);
    if(compact()){lv_obj_set_y(clip,130);lv_obj_set_y(dot,130);}
    if(reduce||compact()) {lv_obj_set_width(clip,word_width);}
    else {
      lv_obj_set_style_opa(dot,0,0);lv_obj_set_x(dot,232);lv_obj_set_y(dot,312);
      anim(dot,opacity,0,255,260);anim(dot,ypos,312,300,260);
      anim(dot,xpos,232,left+word_width,720,380);
      anim(clip,width,0,word_width,650,380);
      anim(splash,xpos,0,-40,180,1750);anim(splash,opacity,255,0,180,1750);
    }
    // Above the splash and all setup screens; it cannot disappear on Wi-Fi success.
    dock=box(overlay,0,display_height-120,480,120);
    auto *line=box(dock,32,0,416,1,0xD8DDD3);(void)line;
    auto *quiet=guide_quiet=box(dock,32,14,92,92,0xFFFFFF);
    auto *qr=guide_qr=lv_qrcode_create(quiet);lv_qrcode_set_size(qr,92);
    lv_qrcode_set_dark_color(qr,lv_color_hex(0x000000));lv_qrcode_set_light_color(qr,lv_color_hex(0xFFFFFF));
    lv_qrcode_set_quiet_zone(qr,true);
    lv_obj_center(qr);lv_qrcode_update(qr,guide,strlen(guide));
    guide_title=label(dock,"A little guidance?",144,24,300,body);
    guide_caption=label(dock,strncmp(guide,"https://",8)==0?"Scan for the setup guide.":"Guide link pending\nPrototype build",144,57,300,small,0x5A7177);
    initialized=true;
  }
  void finish_boot() {
    if(!initialized)return;
    booting=false;lv_obj_add_flag(splash,LV_OBJ_FLAG_HIDDEN);lv_obj_clear_flag(content,LV_OBJ_FLAG_HIDDEN);
    if(esphome::wifi::global_wifi_component->is_connected()) connected();
    else if(radio.saved_network) {
      // DHCP/reassociation can outlast the splash. Keep this passive so tick()
      // advances when connected without ever dismissing an active editor.
      reset(Page::DISCONNECTED);
      label(content,"Reconnecting to Wi-Fi.",32,160,416,heading);
      label(content,"Your network is saved.\nWe’ll reconnect automatically.",32,260,416,body,0x5A7177);
      button("Wi-Fi settings",32,584,416,60,1,0xA8BFB1);
    }
    if(!reduced) {anim(content,xpos,36,0,260);anim(content,opacity,0,255,260);}
    compact_layout();
  }
  void welcome() {
    reset(Page::WELCOME);
    label(content,"Welcome\nhome.",32,174,416,hero);
    label(content,"A little setup.\nA home that feels more like you.",32,312,416,body,0x5A7177);
    button("Let's get started",32,548,416,68,1,0xA8BFB1);
    label(content,"Connect to Wi-Fi, then Home Assistant.",32,636,416,small,0x5A7177);
  }
  void scan_notice() { scan_ready=true; }
  void collect_networks() {
    networks.clear();
    for(const auto &scan:esphome::wifi::global_wifi_component->get_scan_result()) {
      std::string name(scan.get_ssid().c_str(),scan.get_ssid().size());
      if(name.empty()||scan.get_is_hidden()||name.size()>32)continue;
      // Newlines/control bytes cannot become new display rows or disguised choices.
      if(std::any_of(name.begin(),name.end(),[](unsigned char c){return c<32||c==127;}))continue;
      auto found=std::find_if(networks.begin(),networks.end(),[&](const Network &n){return n.ssid==name;});
      if(found==networks.end()) networks.push_back({name,scan.get_with_auth(),scan.get_rssi()});
      else if(scan.get_rssi()>found->rssi) *found={name,scan.get_with_auth(),scan.get_rssi()};
      if(networks.size()>=32)break;
    }
    std::sort(networks.begin(),networks.end(),[](const Network &a,const Network &b){return a.rssi>b.rssi;});
    offset=0;scan_ready=false;
  }
  void network_page(bool refresh=false) {
    wipe(password);
    if(refresh) {radio.remember();collect_networks();esphome::wifi::global_wifi_component->start_scanning();}
    reset(Page::NETWORKS);
    label(content,"CONNECT YOUR HOME",32,106,416,small,0x5A7177);
    label(content,"Choose your Wi-Fi.",32,146,416,heading);
    label(content,"Use the same home network\nas Home Assistant.",32,198,416,body,0x5A7177);
    if(networks.empty()) label(content,"Looking for nearby networks...\nYou can also enter a network name.",32,300,416);
    for(size_t i=offset;i<networks.size()&&i<offset+3;++i) {
      const auto &n=networks[i];
      button(n.ssid,32,280+(i-offset)*86,416,76,100+i);
    }
    if(offset>0)button("Previous",32,546,132,48,6);
    if(offset+3<networks.size())button("More",178,546,124,48,7);
    button("Refresh",316,546,132,48,8);
    button("Other network",32,610,258,52,2,0xF6F4EB);
    button("Back",316,610,132,52,returning?9:0,0xF6F4EB);
  }
  lv_obj_t *field(const char *placeholder,int y,bool secret,int length) {
    auto *o=lv_textarea_create(content);lv_obj_set_pos(o,32,y);lv_obj_set_size(o,416,54);
    lv_obj_set_style_text_font(o,body,0);lv_obj_set_style_text_color(o,ink(),0);
    lv_obj_set_style_bg_color(o,lv_color_hex(theme_surface),0);lv_obj_set_style_border_color(o,lv_color_hex(theme_accent),0);
    lv_obj_set_style_border_width(o,1,0);lv_obj_set_style_radius(o,12,0);
    lv_textarea_set_one_line(o,true);lv_textarea_set_password_mode(o,secret);
    lv_textarea_set_max_length(o,length);lv_textarea_set_placeholder_text(o,placeholder);
    lv_obj_add_event_cb(o,field_focus,LV_EVENT_FOCUSED,nullptr);
    lv_obj_add_event_cb(o,field_focus,LV_EVENT_CLICKED,nullptr);
    lv_obj_add_event_cb(o,field_ready,LV_EVENT_READY,nullptr);return o;
  }
  void password_page(bool is_manual) {
    wipe(password);manual=is_manual; reset(Page::PASSWORD);
    label(content,manual?"Join your network.":"Make yourself at home.",32,100,416,heading);
    if(manual)ssid_field=field("Network name",148,false,32);
    else label(content,ssid,32,148,416,body,0x5A7177);
    password_field=field(manual?"Password (blank for open Wi-Fi)":"Wi-Fi password",214,true,64);
    if(!manual&&!secured)lv_textarea_set_placeholder_text(password_field,"Open network - no password");
    button("Show",316,274,132,48,3,0xF6F4EB);
    // LVGL keyboards default to bottom-middle alignment; coordinates must be top-left.
    keyboard=lv_keyboard_create(content);alcove_network_keyboard_layout(keyboard);
    lv_obj_set_style_bg_color(keyboard,background(),0);lv_obj_set_style_text_font(keyboard,&keyboard_font,LV_PART_ITEMS);
    lv_obj_set_style_bg_color(keyboard,lv_color_hex(theme_surface),LV_PART_ITEMS);
    lv_obj_set_style_text_color(keyboard,ink(),LV_PART_ITEMS);
    lv_obj_set_style_radius(keyboard,6,LV_PART_ITEMS);
    lv_keyboard_set_mode(keyboard,LV_KEYBOARD_MODE_TEXT_LOWER);
    lv_keyboard_set_textarea(keyboard,manual?ssid_field:password_field);
    // Enter and the checkmark share the validated Connect action from the password field.
    button("Connect",32,564,416,58,4,0xA8BFB1);
    button(returning?"Cancel":"Choose another network",32,626,416,48,returning?9:1,0xF6F4EB);
    message=label(content,"",32,278,274,small,0x5A7177);
  }
  void submit() {
    if(busy||!password_field)return;
    if(!radio.can_restore()){lv_label_set_text(message,"Network is starting. Please retry shortly.");return;}
    if(manual)ssid=lv_textarea_get_text(ssid_field);
    password=lv_textarea_get_text(password_field);
    if(ssid.empty()||ssid.size()>32) {lv_label_set_text(message,"Enter a network name (up to 32 bytes).");wipe(password);return;}
    bool psk=password.size()==64&&std::all_of(password.begin(),password.end(),[](unsigned char c){return isxdigit(c);});
    if((!password.empty()&&(password.size()<8||password.size()>64||(!psk&&password.size()==64)))||(!manual&&secured&&password.empty())) {
      lv_label_set_text(message,"Check the password: 8-63 characters.");wipe(password);return;
    }
    // Remove sensitive text from the widget before it is destroyed.
    lv_textarea_set_text(password_field,"");busy=true;
    reset(Page::CONNECTING);label(content,"Connecting.",32,230,416,hero);
    label(content,"Making a place on your home network.\nThis can take up to a minute.",32,312,416,body,0x5A7177);
    network_started=esphome::millis();
    if(on_network_change)on_network_change();
    NetworkRadio::Config candidate;candidate.set_ssid(ssid);candidate.set_password(password);
    // Hidden-name entry uses directed association. Keep the old full STA config for rollback.
    candidate.set_hidden(manual);
    transaction.start(candidate,network_started);last_stage=transaction.stage;
    wipe(password);
    button("Cancel",32,586,416,60,10,0xFFFDF6);
  }
  void result(bool success) {
    if(!initialized)return;
    busy=false;wipe(password);
    if(success)connected();else {
      reset(Page::ERROR);label(content,"Let's try again.",32,160,416,hero);
      label(content,"Could not connect. Check your Wi-Fi\nname and password, then try again.",32,260,416,body,0x5A7177);
      button("Try again",32,460,416,56,5,0xA8BFB1);
      button("Choose another network",32,528,416,56,1);
    }
  }
  void connected() {
    if(returning){network_overview();return;}
    if(on_first_connected&&on_first_connected())return;
    reset(Page::CONNECTED);label(content,"WI-FI CONNECTED",32,120,416,small,0x5A7177);
    label(content,"Meet your\nHome Assistant.",32,164,416,hero);
    label(content,"Your display is on the home network.",32,300,416,body,0x5A7177);
    label(content,"To finish, open Home Assistant and add\nthis display under Devices & services.",32,372,416,body,0x5A7177);
    button("Wi-Fi settings",32,586,416,60,1);
  }
  void attach_returning(std::function<void()> exit,std::function<bool()> reachable,std::function<void()> invalidate) {
    on_exit=std::move(exit);ha_reachable=std::move(reachable);on_network_change=std::move(invalidate);
    returning=true;booting=false;visible=false;
    lv_obj_add_flag(overlay,LV_OBJ_FLAG_HIDDEN);
  }
  void open_network(bool complete) {
    setup_complete=complete;visible=true;returning=true;booting=false;
    lv_obj_clear_flag(overlay,LV_OBJ_FLAG_HIDDEN);lv_obj_move_foreground(overlay);
    lv_obj_clear_flag(content,LV_OBJ_FLAG_HIDDEN);lv_obj_add_flag(splash,LV_OBJ_FLAG_HIDDEN);
    if(complete)lv_obj_add_flag(dock,LV_OBJ_FLAG_HIDDEN);else lv_obj_clear_flag(dock,LV_OBJ_FLAG_HIDDEN);
    if(!transaction.active())network_overview();
    else {reset(Page::CONNECTING);label(content,"Restoring your previous Wi-Fi.",32,180,416,heading);button("Back to display",32,586,416,60,9);}
  }
  void open_about(bool complete) {
    setup_complete=complete;visible=true;returning=true;booting=false;
    lv_obj_clear_flag(overlay,LV_OBJ_FLAG_HIDDEN);lv_obj_move_foreground(overlay);
    lv_obj_clear_flag(content,LV_OBJ_FLAG_HIDDEN);lv_obj_add_flag(splash,LV_OBJ_FLAG_HIDDEN);
    if(complete)lv_obj_add_flag(dock,LV_OBJ_FLAG_HIDDEN);else lv_obj_clear_flag(dock,LV_OBJ_FLAG_HIDDEN);
    about();
  }
  void about() {
    reset(Page::ABOUT);
    label(content,"About this display",32,120,416,heading);
    std::string details=esphome::App.get_friendly_name();
#ifdef ESPHOME_PROJECT_VERSION
    details+=std::string("\nSoftware ")+ESPHOME_PROJECT_VERSION;
#endif
    label(content,details,32,196,416,body,0x5A7177);
    button("Restart display",32,448,416,60,15);
    button("Reset options",32,518,416,60,12);
    button("Back to display",32,594,416,60,9);
  }
  void leave() {
    if(!returning)return;
    if(transaction.active())transaction.cancel(esphome::millis());
    wipe(password);if(password_field)lv_textarea_set_text(password_field,"");
    visible=false;lv_obj_add_flag(overlay,LV_OBJ_FLAG_HIDDEN);
    if(on_exit)on_exit();
  }
  void network_overview() {
    reset(Page::CONNECTED);
    label(content,"Wi-Fi / Network",32,120,416,heading);
    network_status=label(content,"",32,196,416,body,0x5A7177);refresh_status();
    if(!compact())label(content,"Changing Wi-Fi keeps your display\ndesign and Home Assistant connection\nsettings. Your new network must be\nable to reach Home Assistant.",32,342,416,body,0x5A7177);
    button("Change Wi-Fi",32,448,416,60,1,0xA8BFB1);
    button("Back to display",32,594,416,60,9);
  }
  void reset_options() {
    reset(Page::RESET_OPTIONS);
    label(content,"Reset options",32,120,416,heading);
    label(content,"Use these if you are moving this display\nto another home or giving it away.",32,196,416,body,0x5A7177);
    if(on_pairing_reset)button("Reset Home Assistant pairing",32,392,416,60,11);
    button("Erase this display",32,462,416,60,13);
    button("Back",32,594,416,60,16);
  }
  // Keeps alcove_fw, whose highest-version record stops an older signed firmware being installed afterwards,
  // and alcove_factory, which holds the way up this unit was built.
  static bool erase_saved_data() {
    bool ok=true;
    for(const char *space:{"alcove_net","alcove_owner","alcove_design","esphome","nvs.net80211"}) {
      nvs_handle_t handle;auto status=nvs_open(space,NVS_READWRITE,&handle);
      if(status==ESP_ERR_NVS_NOT_FOUND)continue;
      if(status==ESP_OK){status=nvs_erase_all(handle);if(status==ESP_OK)status=nvs_commit(handle);nvs_close(handle);}
      ok&=status==ESP_OK;
    }
    return ok;
  }
  uint32_t erase_shown_at=0;
  void erase_prompt(bool failed=false) {
    reset(Page::ERASE);erase_shown_at=esphome::millis();
    label(content,"Erase this display?",32,142,416,heading);
    label(content,"Removes your Wi-Fi, Home Assistant pairing\nand layout. The display restarts as new.\nThis cannot be undone.",32,220,416);
    if(failed)label(content,"Could not erase. Please try again.",32,418,416,small);
    button("Cancel",32,480,416,64,12);
    button("Erase everything",32,558,416,64,14);
  }
  void erase_now() {
    // A second tap landing here from the previous page must not confirm.
    if(page!=Page::ERASE||esphome::millis()-erase_shown_at<800)return;
    // esp_restart directly: a graceful reboot would write settings back after the erase.
    if(erase_saved_data())esp_restart();
    erase_prompt(true);
  }
  void refresh_status() {
    if(!network_status)return;
    auto *wifi=esphome::wifi::global_wifi_component;char name[33]{};
    std::string status=wifi->is_connected()?std::string("Wi-Fi connected\n")+wifi->wifi_ssid_to(name):"Wi-Fi disconnected";
    bool ha=wifi->is_connected()&&ha_reachable&&ha_reachable();
    status+=compact()?(ha?"\nHome Assistant connected":"\nHome Assistant unavailable"):(ha?"\n\nHome Assistant connected":"\n\nHome Assistant unavailable");
    lv_label_set_text(network_status,status.c_str());
  }
  void compact_layout() {
    if(!compact()||!initialized||booting||!visible)return;
    bool error=message&&*lv_label_get_text(message);
    if(error!=compact_error){compact_error=error;compact_pending=true;}
    if(!compact_pending)return;
    compact_pending=false;
    // Resolve LVGL coordinates before measuring freshly created hidden-page widgets.
    // Until layout runs, every child reports x=y=0 and would overlap the first row.
    lv_obj_clear_flag(content,LV_OBJ_FLAG_HIDDEN);lv_obj_update_layout(content);
    if(page==Page::PASSWORD&&keyboard){
      // Keep the active field and complete keyboard on screen. Enter advances
      // SSID -> password -> Connect; Cancel stays beside the persistent QR.
      auto *focus=lv_keyboard_get_textarea(keyboard);
      if(!focus)focus=manual?ssid_field:password_field;
      for(uint32_t i=0;i<lv_obj_get_child_count(content);i++){
        auto *o=lv_obj_get_child(content,i);lv_obj_add_flag(o,LV_OBJ_FLAG_HIDDEN);
        if(lv_obj_check_type(o,&lv_button_class)&&lv_obj_get_child_count(o)){
          auto *label=lv_obj_get_child(o,0);
          if(lv_obj_check_type(label,&lv_label_class)){
            std::string title=lv_label_get_text(label);
            if(title=="Show"){
              alcove_network_password_toggle_layout(o,small);lv_obj_set_pos(o,364,20);lv_obj_clear_flag(o,LV_OBJ_FLAG_HIDDEN);
            }else if(title=="Cancel"||title=="Choose another network")compact_cancel=o;
          }
        }
      }
      if(focus){lv_obj_set_pos(focus,20,20);lv_obj_set_size(focus,330,64);lv_obj_clear_flag(focus,LV_OBJ_FLAG_HIDDEN);}
      lv_obj_set_pos(keyboard,2,100);lv_obj_set_size(keyboard,476,236);
      if(error){lv_obj_set_pos(message,20,116);lv_obj_set_width(message,440);lv_obj_clear_flag(message,LV_OBJ_FLAG_HIDDEN);}
      else lv_obj_clear_flag(keyboard,LV_OBJ_FLAG_HIDDEN);
      if(compact_cancel){
        lv_obj_set_parent(compact_cancel,overlay);
        lv_obj_set_pos(compact_cancel,returning&&setup_complete?20:144,408);
        lv_obj_set_size(compact_cancel,returning&&setup_complete?440:304,64);
        auto *label=lv_obj_get_child(compact_cancel,0);lv_label_set_text(label,"Cancel");lv_obj_set_width(label,264);
        lv_obj_clear_flag(compact_cancel,LV_OBJ_FLAG_HIDDEN);lv_obj_move_foreground(compact_cancel);
      }
      lv_label_set_text(guide_title,"Setup guide");lv_obj_set_pos(guide_title,144,14);
      lv_obj_add_flag(guide_caption,LV_OBJ_FLAG_HIDDEN);
      lv_obj_clear_flag(content,LV_OBJ_FLAG_SCROLLABLE);
      lv_obj_scroll_to_y(content,0,LV_ANIM_OFF);
    }else{
      lv_obj_clear_flag(guide_caption,LV_OBJ_FLAG_HIDDEN);
      if(page==Page::NETWORKS)lv_obj_add_flag(content,LV_OBJ_FLAG_SCROLLABLE);else lv_obj_clear_flag(content,LV_OBJ_FLAG_SCROLLABLE);
      lv_obj_set_scroll_dir(content,LV_DIR_VER);
      lv_obj_clear_flag(content,LV_OBJ_FLAG_SCROLL_CHAIN_VER);lv_obj_clear_flag(content,LV_OBJ_FLAG_SCROLL_CHAIN_HOR);
      lv_obj_set_scrollbar_mode(content,LV_SCROLLBAR_MODE_AUTO);
      if(compact_items.empty())for(uint32_t i=0;i<lv_obj_get_child_count(content);i++){
        auto *o=lv_obj_get_child(content,i);int y=lv_obj_get_y(o);
        if(y==30){lv_obj_add_flag(o,LV_OBJ_FLAG_HIDDEN);continue;} // Header wordmark yields space to setup content.
        if(page==Page::HELP&&lv_obj_check_type(o,&lv_button_class)&&lv_obj_get_child_count(o)&&std::string(lv_label_get_text(lv_obj_get_child(o,0)))=="Wi-Fi settings"){
          compact_aux=o;continue;
        }
        if(lv_obj_check_type(o,&lv_label_class)){
          auto *font=lv_obj_get_style_text_font(o,LV_PART_MAIN);
          if(font==heading)lv_obj_set_style_text_font(o,body,0);
          else if(font!=hero)lv_obj_set_style_text_font(o,small,0);
          std::string text=lv_label_get_text(o);
          for(size_t at;(at=text.find("\n\n"))!=std::string::npos;)text.erase(at,1);
          lv_label_set_text(o,text.c_str());
          if(text=="Code expires in five minutes.\nYou will approve pairing here next.")lv_label_set_text(o,"Code expires in five minutes.");
        }
        if(page==Page::HELP&&lv_obj_check_type(o,&lv_label_class)&&lv_obj_get_style_text_font(o,LV_PART_MAIN)==hero)y=190;
        compact_items.push_back({o,int(lv_obj_get_x(o)),y});
      }
      std::stable_sort(compact_items.begin(),compact_items.end(),[](const CompactItem &a,const CompactItem &b){return a.y<b.y;});
      if(compact_aux){
        lv_obj_set_parent(compact_aux,dock);lv_obj_set_pos(compact_aux,144,48);lv_obj_set_size(compact_aux,304,64);
        auto *label=lv_obj_get_child(compact_aux,0);lv_obj_set_width(label,264);lv_obj_set_style_text_font(label,small,0);
        lv_label_set_text(guide_title,"Setup guide");lv_obj_set_y(guide_title,10);lv_obj_add_flag(guide_caption,LV_OBJ_FLAG_HIDDEN);
      }
      int y=12;
      for(size_t i=0;i<compact_items.size();){size_t end=i+1;while(end<compact_items.size()&&compact_items[end].y==compact_items[i].y)end++;
        int row=0;for(size_t j=i;j<end;j++){
          auto &item=compact_items[j];auto *o=item.object;lv_obj_set_pos(o,item.x,y);
          if(lv_obj_check_type(o,&lv_button_class))lv_obj_set_height(o,std::max(64,int(lv_obj_get_height(o))));
          lv_obj_update_layout(o);row=std::max(row,int(lv_obj_get_height(o)));
        }y+=row+8;i=end;
      }
      lv_obj_update_layout(content);
      if(page!=Page::NETWORKS)lv_obj_scroll_to_y(content,0,LV_ANIM_OFF);
    }
    lv_obj_clear_flag(content,LV_OBJ_FLAG_HIDDEN);
  }
  void tick() {
    if(!initialized||booting)return;
    compact_layout();
    if(submit_pending) {submit_pending=false;if(visible&&page==Page::PASSWORD&&!busy)submit();}
    if(!transaction.active())radio.remember();
    transaction.poll(esphome::millis());
    if(last_stage!=transaction.stage) {
      last_stage=transaction.stage;
      if(last_stage==NetworkStage::RESTORING && visible) {
        reset(Page::CONNECTING);label(content,returning?"Returning to your Wi-Fi.":"Could not join Wi-Fi.",32,180,416,heading);
        label(content,returning?"Your previous network is still saved.\nWe're reconnecting to it now.":"Preparing to retry.\nYou can check your password next.",32,272,416,body,0x5A7177);
        if(returning)button("Back to display",32,586,416,60,9);
      }
      if(!transaction.active()) {
        busy=false;
        if(visible) {
          if(last_stage==NetworkStage::CONNECTED)connected();
          else if(last_stage==NetworkStage::CANCELLED && returning)leave();
          else {
            result(false);
            if(transaction.storage_failed)label(content,"Could not save the new network.",32,330,416,small,0x5A7177);
            if(returning)label(content,transaction.previous_recovered?"Previous Wi-Fi restored.":"Previous Wi-Fi kept. It is not reachable yet.",32,378,416,small,0x5A7177);
            if(returning)button("Back to display",32,600,416,56,9,0xF6F4EB);
          }
        }
      }
    }
    if(!visible||busy)return;
    if(returning&&page==Page::CONNECTED){refresh_status();return;}
    if(page==Page::NETWORKS&&scan_ready){collect_networks();network_page();}
    // Background reconnects may dismiss only the passive disconnected screen.
    // Network selection, passwords and failed trials remain under user control.
    if(page==Page::DISCONNECTED&&esphome::wifi::global_wifi_component->is_connected()) {
      connected();return;
    }
    if(page==Page::CONNECTED&&!esphome::wifi::global_wifi_component->is_connected()) {
      reset(Page::DISCONNECTED);label(content,"Wi-Fi disconnected.",32,160,416,heading);
      label(content,"We'll keep trying to reconnect.\nYour saved network is still remembered.",32,260,416,body,0x5A7177);
      button("Wi-Fi settings",32,584,416,60,1,0xA8BFB1);
    }
  }
  void action(int code) {
    if(booting)return;
    if(code==9){leave();return;}
    if(code==10){transaction.cancel(esphome::millis());return;}
    if(busy)return;
    if(code>=100&&code<1000) {
      size_t i=code-100;if(i>=networks.size())return;
      ssid=networks[i].ssid;secured=networks[i].secured;password_page(false);return;
    }
    switch(code) {
      case 11:if(on_pairing_reset)on_pairing_reset();break;
      case 12:reset_options();break;
      case 13:erase_prompt();break;
      case 14:erase_now();break;
      case 15:esphome::App.safe_reboot();break;
      case 16:about();break;
      case 1000:network_overview();break;
      case 0:welcome();break;
      case 1:network_page(true);break;
      case 2:ssid.clear();secured=false;password_page(true);break;
      case 3:if(password_field)lv_textarea_set_password_mode(password_field,!lv_textarea_get_password_mode(password_field));break;
      case 4:submit();break;
      case 5:password_page(manual);break;
      case 6:offset=offset>=3?offset-3:0;network_page();break;
      case 7:if(offset+3<networks.size())offset+=3;network_page();break;
      case 8:network_page(true);break;
    }
  }
};
} // namespace alcove_setup
