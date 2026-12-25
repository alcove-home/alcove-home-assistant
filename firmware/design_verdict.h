#pragma once
#include <ArduinoJson.h>
#include <string>
namespace alcove_display {
// Builds the v6 rejection acknowledgment so HA stops resending a design this
// firmware will never apply. Only revision/token are read back from the payload;
// an unidentifiable payload gets no reply.
inline std::string design_rejection(const std::string &payload){
  auto hex_id=[](const std::string &s){if(s.size()!=32)return false;for(char c:s)if(!((c>='0'&&c<='9')||(c>='a'&&c<='f')))return false;return true;};
  JsonDocument filter;filter["v"]=true;filter["revision"]=true;filter["token"]=true;
  JsonDocument head;if(deserializeJson(head,payload,DeserializationOption::Filter(filter)))return {};
  if(!head["v"].is<int>()||head["v"].as<int>()!=6||!head["revision"].is<const char *>()||!head["token"].is<const char *>())return {};
  std::string revision=head["revision"].as<std::string>(),token=head["token"].as<std::string>();
  if(!hex_id(revision)||!hex_id(token))return {};
  JsonDocument out;out["v"]=6;out["revision"]=revision;out["token"]=token;out["status"]="rejected";
  out["reason"]=payload.size()>65536?"too_large":"invalid_design";
  std::string text;serializeJson(out,text);return text;
}
}
