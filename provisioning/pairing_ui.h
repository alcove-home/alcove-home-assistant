#pragma once
#include "ownership.h"
#include "on_device_ui.h"
#include "pairing_approval.h"
namespace alcove_setup {
class PairingUI {
 public:
  uint32_t rendered=0;bool expired_rendered=false;
  static bool expired(){auto &o=Ownership::instance();auto now=esphome::millis();return !o.owned&&!o.pending&&!o.gate.available(now)&&!o.gate.proof_allowed(o.gate.handshake,now)&&!o.gate.authorized(o.gate.grant,now);}
  static void renew(lv_event_t *){esphome::App.safe_reboot();}
  static PairingUI &instance(){static PairingUI value;return value;}
  static void decision(lv_event_t *e){
    auto &owner=Ownership::instance();
    if(lv_event_get_user_data(e)){if(owner.approve(esphome::millis()))esphome::App.safe_reboot();}else owner.decline();
  }
  bool reset_confirming=false, reset_from_network=false;uint32_t reset_shown_at=0;
  static void reset_event(lv_event_t *e){
    auto &self=instance();auto &ui=UI::instance();
    int action=static_cast<int>(reinterpret_cast<intptr_t>(lv_event_get_user_data(e)));
    if(action==0){self.reset_prompt();return;}
    if(!self.reset_confirming||ui.page!=Page::PAIR_RESET)return;
    if(action==1){
      // A second tap or a bounce from the previous page must not confirm.
      if(esphome::millis()-self.reset_shown_at<800)return;
      if(Ownership::instance().reset_pairing()){self.reset_confirming=false;esphome::App.safe_reboot();}
      else self.reset_prompt(true);
    }else{
      self.reset_confirming=false;
      if(self.reset_from_network)ui.network_overview();else self.show();
    }
  }
  void reset_button(const char *text,int y,int action){
    auto &ui=UI::instance();auto *b=ui.button(text,32,y,416,64,-1);
    lv_obj_add_event_cb(b,reset_event,LV_EVENT_CLICKED,reinterpret_cast<void *>(static_cast<intptr_t>(action)));
  }
  void reset_prompt(bool failed=false){
    auto &ui=UI::instance();
    if(!reset_confirming)reset_from_network=ui.returning;
    reset_confirming=true;reset_shown_at=esphome::millis();Ownership::instance().allowed=false;ui.reset(Page::PAIR_RESET);
    ui.label(ui.content,"Reset Home Assistant\npairing?",32,142,416,ui.heading);
    ui.label(ui.content,"Disconnect the previous Home Assistant\nand get a new pairing code.\n\nYour Wi-Fi and saved layout stay.",32,260,416);
    if(failed)ui.label(ui.content,"Could not reset. Please try again.",32,418,416,ui.small);
    reset_button("Cancel",480,2);reset_button("Reset pairing",558,1);
  }
  bool show(){
    auto &ui=UI::instance();auto &owner=Ownership::instance();ui.reset(Page::HELP);
    if(!owner.owned&&!owner.code_shown){owner.gate.init(esphome::millis());owner.code_shown=true;}
    owner.allowed=true;rendered=owner.revision;expired_rendered=expired();
    if(!owner.ready){ui.label(ui.content,"Pairing unavailable.",32,160,416,ui.heading);ui.label(ui.content,"Device storage needs attention.\nYour Wi-Fi settings are unchanged.",32,240,416);return true;}
    if(owner.owned){
      ui.label(ui.content,"You're connected.",32,146,416,ui.heading);
      ui.label(ui.content,"Finish adding Alcove in Home Assistant.\nThen open the display designer and\nsave your first layout.",32,240,416);
      ui.label(ui.content,"Your setup guide stays here\nuntil your layout is ready.",32,420,416,ui.small);reset_button("Reset Home Assistant pairing",484,0);return true;
    }
    if(expired_rendered){
      ui.label(ui.content,"Let's get a new code.",32,146,416,ui.heading);
      ui.label(ui.content,"This code has expired or reached\nits attempt limit. Tap below to restart\npairing with a fresh code.",32,240,416);
      auto *button=lv_btn_create(ui.content);lv_obj_set_pos(button,32,400);lv_obj_set_size(button,416,64);
      lv_obj_set_style_bg_color(button,lv_color_hex(0xA8BFB1),0);lv_obj_set_style_radius(button,16,0);
      auto *label=lv_label_create(button);lv_label_set_text(label,"New pairing code");lv_obj_set_style_text_font(label,ui.body,0);lv_obj_set_style_text_color(label,ui.ink(),0);lv_obj_center(label);
      lv_obj_add_event_cb(button,renew,LV_EVENT_CLICKED,nullptr);ui.button("Wi-Fi settings",32,504,416,60,1);return true;
    }
    if(owner.pending){
      ui.pairing_modal=alcove_pairing_approval(lv_layer_top(),ui.display_height,ui.body,ui.small,ui.hero,
        ui.background(),lv_color_hex(ui.theme_surface),ui.ink(),lv_color_hex(ui.theme_accent),lv_color_hex(ui.theme_button_ink),
        owner.code.c_str(),decision,this);
      return true;
    }
    ui.label(ui.content,"Connect to Home Assistant",32,112,416,ui.heading);
    ui.label(ui.content,"Scan the setup guide below.\nAdd Alcove in Home Assistant,\nthen enter this pairing code.",32,202,416);
    ui.label(ui.content,owner.code,32,302,416,ui.hero);
    ui.label(ui.content,owner.storage_error?"Could not save pairing. Please retry.":"Code expires in five minutes.\nYou will approve pairing here next.",32,390,416,ui.small);
    char address[esphome::network::IP_ADDRESS_BUFFER_SIZE]{};
    ui.label(ui.content,std::string("Not discovered? Add by address:\n")+esphome::wifi::global_wifi_component->get_ip_addresses()[0].str_to(address),32,446,416,ui.small,0x5A7177);
    ui.button("Wi-Fi settings",32,504,416,60,1);return true;
  }
  void tick(bool design_ready){
    auto &ui=UI::instance();auto &owner=Ownership::instance();owner.poll(esphome::millis());
    owner.allowed=ui.initialized&&!ui.booting&&!ui.returning&&ui.visible&&ui.page==Page::HELP;
    if(!owner.allowed)return;
    if(owner.owned&&design_ready){ui.returning=true;ui.leave();return;}
    if(rendered!=owner.revision||expired_rendered!=expired())show();
  }
};
}
