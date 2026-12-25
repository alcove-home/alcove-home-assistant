#pragma once
#include "esphome/core/component.h"
#include "esphome/components/json/json_util.h"
#include "esphome/components/lvgl/lvgl_esphome.h"
#include "esp_ota_ops.h"
#include "esphome/components/network/util.h"
#include "esp_system.h"
#include "nvs.h"
#include "mbedtls/pk.h"
#include "mbedtls/sha256.h"
#include "mbedtls/base64.h"
#include "trust_key.h"
#include <algorithm>
#include <functional>
#include <string>
#include <vector>
namespace esphome::alcove_firmware {
class FirmwareService:public Component {
 public:
 std::string model,version;uint32_t build=0;std::function<bool()> health;
 // Follows the display's mode, so an update at night doesn't light up the room.
 void set_dark(bool dark){dark_=dark;}
 bool dark_=false;
 void configure(const char*m,const char*v,uint32_t b,int height,const lv_font_t*f,std::function<bool()>h){model=m;version=v;build=b;height_=height;font_=f;health=h;}
 void rendered(){rendered_=true;}
 void setup() override {
  started_=millis();esp_ota_img_states_t state;
  pending_=esp_ota_get_state_partition(esp_ota_get_running_partition(),&state)==ESP_OK&&state==ESP_OTA_IMG_PENDING_VERIFY;
  phase_=pending_?"checking":"ready";
  nvs_handle_t h;if(nvs_open("alcove_fw",NVS_READONLY,&h)==ESP_OK){nvs_get_u32(h,"highest",&highest_);size_t n=sizeof(prior_);nvs_get_str(h,"candidate",prior_,&n);nvs_close(h);}
 }
 void loop() override {
  if(reboot_at_&&uint32_t(millis()-reboot_at_)>800)esp_restart();
  if(handle_&&uint32_t(millis()-last_data_)>20000)fail("Transfer stopped. Current firmware is unchanged.");
  if(pending_){
   if(!version.empty()&&(!prior_[0]||version!=prior_)){esp_ota_mark_app_invalid_rollback_and_reboot();return;}
#ifdef ALCOVE_OTA_TEST_REJECT
   if(uint32_t(millis()-started_)>5000)esp_restart();
#endif
   if(rendered_&&network::is_connected()&&health&&health()&&uint32_t(millis()-started_)>=35000){if(esp_ota_mark_app_valid_cancel_rollback()==ESP_OK){pending_=false;phase_="ready";remember_highest();}}
   else if(uint32_t(millis()-started_)>90000)esp_ota_mark_app_invalid_rollback_and_reboot();
  }else if(!version.empty()&&prior_[0]&&version!=prior_&&phase_=="ready")phase_="rolled_back";
  if(overlay_&&shown_&&phase_=="receiving")lv_label_set_text_fmt(progress_,"%u%%\nKeep the display powered on.",total_?unsigned(uint64_t(offset_)*100/total_):0);
 }
 std::string request(const std::string&payload,const std::string&owner_token){
  if(payload.size()>6144||owner_token.size()!=32)return {};
  std::string reply;
  json::parse_json(payload,[&](JsonObject d)->bool{
   std::string token=d["token"].as<std::string>(),rid=d["rid"].as<std::string>(),op=d["op"].as<std::string>();
   if(d["v"]!=1||token!=owner_token||!hex(rid,32))return false;
   if(handle_&&session_token_!=token)fail("Pairing connection changed. Retry the update.");
   if(op=="status"){}else if(op=="begin"){
    if(pending_||reboot_at_){error_="Display is checking its current firmware.";}
    else if(handle_){if(d["id"].as<std::string>()!=id_)error_="An update is already running.";}
    else begin(d,token);
   }else if(op=="chunk"&&handle_&&d["id"].as<std::string>()==id_){
    if(!d["offset"].is<uint32_t>()){fail("Invalid update offset.");}
    else {uint32_t at=d["offset"].as<uint32_t>();auto bytes=decode(d["data"].as<std::string>(),3072);
     // A retry must contain exactly the most recently acknowledged chunk.
     if(at==last_offset_&&offset_>0&&bytes==last_chunk_){last_data_=millis();}
     else if(at!=offset_||bytes.empty()||offset_+bytes.size()>total_){fail("Update data is out of order.");}
     else if(esp_ota_write(handle_,bytes.data(),bytes.size())!=ESP_OK){fail("Could not write update. Current firmware is unchanged.");}
     else{last_offset_=at;last_chunk_=bytes;offset_+=bytes.size();mbedtls_sha256_update(&hash_,bytes.data(),bytes.size());last_data_=millis();}
    }
   }else if(op=="commit"&&handle_&&d["id"].as<std::string>()==id_){
    unsigned char digest[32];mbedtls_sha256_finish(&hash_,digest);
    if(offset_!=total_||to_hex(digest,32)!=expected_sha_)fail("Update verification failed. Current firmware is unchanged.");
    else{auto h=handle_;handle_=0;if(esp_ota_end(h)!=ESP_OK)fail("Firmware image was rejected.");
     else if(!remember_candidate())fail("Could not save update state.");
     else if(esp_ota_set_boot_partition(partition_)!=ESP_OK)fail("Could not select the verified firmware.");
     else{phase_="restarting";error_.clear();show("Update verified","Restarting display…");reboot_at_=millis();}
    }
   }else if(op=="commit"&&phase_=="restarting"&&d["id"].as<std::string>()==id_){}
   else if(op=="cancel"&&handle_&&d["id"].as<std::string>()==id_)fail("Update cancelled. Current firmware is unchanged.");
   else if(op!="status"){error_="No matching update transfer.";}
   reply=json::build_json([&](JsonObject out){out["v"]=1;out["token"]=token;out["rid"]=rid;out["id"]=id_;out["model"]=model;out["running_version"]=version;out["build"]=build;out["phase"]=phase_;out["offset"]=offset_;out["size"]=total_;out["error"]=error_;out["boot_valid"]=!pending_;out["rollback_supported"]=true;out["candidate_version"]=candidate_version_;});return true;
  });return reply;
 }
 private:
 esp_ota_handle_t handle_=0;const esp_partition_t*partition_=nullptr;mbedtls_sha256_context hash_{};
 uint32_t total_=0,offset_=0,last_offset_=0,last_data_=0,started_=0,reboot_at_=0,highest_=0;
 bool pending_=false,rendered_=false,shown_=false;int height_=480;const lv_font_t*font_=nullptr;
 std::string id_,session_token_,expected_sha_,candidate_version_,phase_="ready",error_;uint32_t candidate_build_=0;std::vector<unsigned char>last_chunk_;char prior_[33]{};
 lv_obj_t*overlay_=nullptr,*progress_=nullptr,*title_=nullptr;
 static bool hex(const std::string&s,size_t n){return s.size()==n&&std::all_of(s.begin(),s.end(),[](char c){return(c>='0'&&c<='9')||(c>='a'&&c<='f');});}
 static bool ver(const std::string&s){return !s.empty()&&s.size()<=32&&s.find_first_not_of("0123456789.")==std::string::npos;}
 static std::vector<unsigned char>decode(const std::string&s,size_t limit){if(s.size()>(limit+2)/3*4)return {};size_t n=0;std::vector<unsigned char>out(limit);if(mbedtls_base64_decode(out.data(),out.size(),&n,reinterpret_cast<const unsigned char*>(s.data()),s.size())!=0)return {};out.resize(n);return out;}
 static std::string to_hex(const unsigned char*p,size_t n){std::string s;const char*d="0123456789abcdef";for(size_t i=0;i<n;i++){s+=d[p[i]>>4];s+=d[p[i]&15];}return s;}
 bool verify(JsonObject m){
  std::string v=m["version"].as<std::string>(),sha=m["sha256"].as<std::string>();if(m["v"]!=1||m["model"].as<std::string>()!=model||!ver(v)||!hex(sha,64)||!m["build"].is<uint32_t>()||!m["size"].is<uint32_t>())return false;
  uint32_t b=m["build"],size=m["size"];partition_=esp_ota_get_next_update_partition(nullptr);
  if(!partition_||size<4096||size>partition_->size||b<=std::max(build,highest_)||b>2147483647)return false;
  auto signature=decode(m["signature"].as<std::string>(),80);if(signature.empty())return false;
  std::string signed_data="alcove-fw-v1\n"+model+"\n"+v+"\n"+std::to_string(b)+"\n"+std::to_string(size)+"\n"+sha+"\n";unsigned char digest[32];mbedtls_sha256(reinterpret_cast<const unsigned char*>(signed_data.data()),signed_data.size(),digest,0);
  mbedtls_pk_context pk;mbedtls_pk_init(&pk);bool ok=mbedtls_pk_parse_public_key(&pk,reinterpret_cast<const unsigned char*>(RELEASE_KEY),sizeof(RELEASE_KEY))==0&&mbedtls_pk_verify(&pk,MBEDTLS_MD_SHA256,digest,32,signature.data(),signature.size())==0;mbedtls_pk_free(&pk);return ok;
 }
 void begin(JsonObject d,const std::string&token){
  if(!hex(d["id"].as<std::string>(),32)||!font_||!verify(d["manifest"].as<JsonObject>())){error_="Release signature, hardware model or version was rejected.";return;}
  if(esp_ota_begin(partition_,d["manifest"]["size"].as<uint32_t>(),&handle_)!=ESP_OK){handle_=0;error_="Could not prepare the update partition.";return;}
  auto m=d["manifest"].as<JsonObject>();id_=d["id"].as<std::string>();session_token_=token;total_=m["size"];expected_sha_=m["sha256"].as<std::string>();candidate_version_=m["version"].as<std::string>();candidate_build_=m["build"];offset_=0;last_offset_=0;last_chunk_.clear();last_data_=millis();phase_="receiving";error_.clear();mbedtls_sha256_init(&hash_);mbedtls_sha256_starts(&hash_,0);show("Updating display","0%\nKeep the display powered on.");
 }
 void fail(const char*reason){if(handle_)esp_ota_abort(handle_);handle_=0;mbedtls_sha256_free(&hash_);error_=reason;phase_="failed";show("Update stopped",reason);}
 bool remember_candidate(){nvs_handle_t h;if(nvs_open("alcove_fw",NVS_READWRITE,&h)!=ESP_OK)return false;auto e=nvs_set_str(h,"candidate",candidate_version_.c_str());if(e==ESP_OK)e=nvs_commit(h);nvs_close(h);return e==ESP_OK;}
 void remember_highest(){highest_=std::max(highest_,build);nvs_handle_t h;if(nvs_open("alcove_fw",NVS_READWRITE,&h)==ESP_OK){if(nvs_set_u32(h,"highest",highest_)==ESP_OK)nvs_commit(h);nvs_erase_key(h,"candidate");nvs_commit(h);nvs_close(h);}prior_[0]=0;}
 void show(const char*title,const char*text){if(!font_)return;if(!overlay_){overlay_=lv_obj_create(lv_layer_top());lv_obj_remove_style_all(overlay_);lv_obj_set_size(overlay_,480,height_);lv_obj_set_style_bg_opa(overlay_,LV_OPA_COVER,0);lv_obj_add_flag(overlay_,LV_OBJ_FLAG_CLICKABLE);lv_obj_clear_flag(overlay_,LV_OBJ_FLAG_SCROLLABLE);title_=lv_label_create(overlay_);progress_=lv_label_create(overlay_);for(auto*l:{title_,progress_}){lv_obj_set_width(l,416);lv_obj_set_style_text_font(l,font_,0);lv_obj_set_style_text_align(l,LV_TEXT_ALIGN_CENTER,0);}lv_obj_set_pos(title_,32,(height_-200)/2);lv_obj_set_pos(progress_,32,(height_-200)/2+70);auto*b=lv_button_create(overlay_);lv_obj_set_size(b,416,64);lv_obj_set_pos(b,32,height_-100);lv_obj_set_style_shadow_width(b,0,0);auto*l=lv_label_create(b);lv_label_set_text(l,"Close / Cancel");lv_obj_set_style_text_font(l,font_,0);lv_obj_center(l);lv_obj_add_event_cb(b,[](lv_event_t*e){auto*s=static_cast<FirmwareService*>(lv_event_get_user_data(e));if(s->reboot_at_)return;if(s->handle_)s->fail("Update cancelled on display.");lv_obj_add_flag(s->overlay_,LV_OBJ_FLAG_HIDDEN);s->shown_=false;},LV_EVENT_CLICKED,this);}
  lv_obj_set_style_bg_color(overlay_,lv_color_hex(dark_?0x19272C:0xF6F4EB),0);for(auto*l:{title_,progress_})lv_obj_set_style_text_color(l,lv_color_hex(dark_?0xF2F3E8:0x293F45),0);
  lv_label_set_text(title_,title);lv_label_set_text(progress_,text);lv_obj_clear_flag(overlay_,LV_OBJ_FLAG_HIDDEN);lv_obj_move_foreground(overlay_);shown_=true;
 }
};
}
