#include "alcove_pairing.h"
#include "ownership.h"
#include "esphome/components/json/json_util.h"
#include <mbedtls/gcm.h>
#include <mbedtls/platform_util.h>
#include <esp_random.h>
#include <bootloader_random.h>
namespace esphome::alcove_pairing {
namespace {
std::string hex(const void *data,size_t size){
  static const char *digits="0123456789abcdef";std::string out;out.reserve(size*2);
  for(size_t i=0;i<size;i++){auto v=static_cast<const uint8_t*>(data)[i];out+=digits[v>>4];out+=digits[v&15];}return out;
}
bool unhex(const std::string &s,uint8_t *out,size_t size){
  if(s.size()!=size*2||s.find_first_not_of("0123456789abcdef")!=std::string::npos)return false;
  for(size_t i=0;i<size;i++)out[i]=strtoul(s.substr(i*2,2).c_str(),nullptr,16);return true;
}
struct Entropy {Entropy(){bootloader_random_enable();}~Entropy(){bootloader_random_disable();}};
}
void AlcovePairing::setup(){queue_=xQueueCreate(1,sizeof(Request*));if(!queue_)mark_failed();}
void AlcovePairing::clear_session_(){if(srp_){esp_srp_free(srp_);srp_=nullptr;}mbedtls_platform_zeroize(key_,sizeof(key_));}
void AlcovePairing::loop(){
  auto &owner=alcove_setup::Ownership::instance();
  if(!server_&&owner.ready&&!owner.owned&&!is_failed()){
    httpd_config_t cfg=HTTPD_DEFAULT_CONFIG();cfg.server_port=6054;cfg.ctrl_port=32769;
    cfg.max_open_sockets=2;cfg.max_uri_handlers=1;cfg.stack_size=6144;cfg.recv_wait_timeout=3;cfg.send_wait_timeout=3;cfg.lru_purge_enable=true;
    if(httpd_start(&server_,&cfg)!=ESP_OK){mark_failed();return;}
    httpd_uri_t uri{};uri.uri="/alcove-pair";uri.method=HTTP_POST;uri.handler=handle_;uri.user_ctx=this;
    if(httpd_register_uri_handler(server_,&uri)!=ESP_OK){httpd_stop(server_);server_=nullptr;mark_failed();return;}
  }
  Request *r=nullptr;
  if(queue_&&xQueueReceive(queue_,&r,0)==pdTRUE){r->response=process_(r->body);xSemaphoreGive(r->done);}
  if(srp_&&!owner.gate.proof_allowed(owner.gate.handshake,millis())){owner.gate.finish(false,millis());clear_session_();}
}
esp_err_t AlcovePairing::handle_(httpd_req_t *req){
  auto *self=static_cast<AlcovePairing*>(req->user_ctx);
  if(self->stopping_||req->content_len==0||req->content_len>2048)return httpd_resp_send_err(req,HTTPD_400_BAD_REQUEST,"Invalid request");
  Request r;r.body.resize(req->content_len);size_t read=0;
  while(read<r.body.size()){int n=httpd_req_recv(req,r.body.data()+read,r.body.size()-read);if(n<=0)return ESP_FAIL;read+=n;}
  r.done=xSemaphoreCreateBinary();if(!r.done)return ESP_FAIL;Request *ptr=&r;
  {std::lock_guard<std::mutex> lock(self->admission_);
    if(self->stopping_||xQueueSend(self->queue_,&ptr,0)!=pdTRUE){vSemaphoreDelete(r.done);return httpd_resp_send_err(req,HTTPD_500_INTERNAL_SERVER_ERROR,"Busy");}
  }
  // Main loop owns all crypto/ownership state. The handler retains this request
  // until completion; no timed-out stack pointer can remain in the queue.
  xSemaphoreTake(r.done,portMAX_DELAY);vSemaphoreDelete(r.done);
  httpd_resp_set_type(req,"application/json");httpd_resp_set_hdr(req,"Cache-Control","no-store");
  return httpd_resp_send(req,r.response.data(),r.response.size());
}
void AlcovePairing::on_shutdown(){
  Request *r=nullptr;
  {std::lock_guard<std::mutex> lock(admission_);stopping_=true;
  if(queue_&&xQueueReceive(queue_,&r,0)==pdTRUE){r->response="{\"error\":\"unavailable\"}";xSemaphoreGive(r->done);}}
  if(server_){httpd_stop(server_);server_=nullptr;}clear_session_();
}
std::string AlcovePairing::process_(const std::string &body){
  auto &owner=alcove_setup::Ownership::instance();uint32_t now=millis();
  std::string response="{\"error\":\"unavailable\"}";
  if(!owner.ready||owner.owned||!owner.allowed||owner.pending)return response;
  json::parse_json(body,[&](JsonObject root)->bool{
    std::string op=root["op"].as<std::string>();
    if(op=="start"){
      uint8_t A[384];if(!unhex(root["A"].as<std::string>(),A,sizeof(A)))return false;
      Entropy entropy;uint8_t random[16];esp_fill_random(random,sizeof(random));auto session=hex(random,sizeof(random));
      if(!owner.gate.begin(session,now)){response="{\"error\":\"locked_or_busy\"}";return false;}
      clear_session_();srp_=esp_srp_init(ESP_NG_3072);char *B=nullptr,*salt=nullptr,*key=nullptr;int size_B=0;uint16_t size_key=0;
      if(!srp_||esp_srp_srv_pubkey(srp_,"alcove",6,owner.code.data(),owner.code.size(),16,&B,&size_B,&salt)!=ESP_OK||
         esp_srp_get_session_key(srp_,reinterpret_cast<char*>(A),sizeof(A),&key,&size_key)!=ESP_OK||size_key!=64){
        owner.gate.finish(false,now);clear_session_();return false;
      }
      memcpy(key_,key,64);
      response=json::build_json([&](JsonObject out){out["session"]=session;out["salt"]=hex(salt,16);out["B"]=hex(B,size_B);});return true;
    }
    if(op=="proof"){
      std::string session=root["session"].as<std::string>();
      if(!srp_||!owner.gate.proof_allowed(session,now))return false;
      uint8_t proof[64],server_proof[64];
      bool valid=unhex(root["proof"].as<std::string>(),proof,sizeof(proof));
      if(!valid||esp_srp_exchange_proofs(srp_,const_cast<char*>("alcove"),6,reinterpret_cast<char*>(proof),reinterpret_cast<char*>(server_proof))!=ESP_OK){
        owner.gate.finish(false,now);clear_session_();response="{\"error\":\"authentication_failed\"}";return false;
      }
      Entropy entropy;uint8_t nonce[12],encrypted[32],tag[16];esp_fill_random(nonce,sizeof(nonce));
      std::string aad="alcove-pair-v2:"+session;mbedtls_gcm_context cipher;mbedtls_gcm_init(&cipher);
      int err=mbedtls_gcm_setkey(&cipher,MBEDTLS_CIPHER_ID_AES,key_,256);
      if(!err)err=mbedtls_gcm_crypt_and_tag(&cipher,MBEDTLS_GCM_ENCRYPT,32,nonce,sizeof(nonce),reinterpret_cast<const uint8_t*>(aad.data()),aad.size(),owner.record.key,encrypted,sizeof(tag),tag);
      mbedtls_gcm_free(&cipher);owner.gate.finish(err==0,now);
      if(!err){response=json::build_json([&](JsonObject out){out["proof"]=hex(server_proof,64);out["nonce"]=hex(nonce,12);out["key"]=hex(encrypted,32)+hex(tag,16);});}
      clear_session_();return err==0;
    }
    return false;
  });return response;
}
}
