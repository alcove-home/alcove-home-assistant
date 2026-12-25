#pragma once
#include <ArduinoJson.h>
#include <string>
namespace alcove_display {
template<int Kind> class JsonCache {
 public:
  static JsonCache &instance(){static JsonCache value;return value;}
  void invalidate(){valid_=false;}
  template<typename F> bool parse(const std::string &source,F callback){
    if(!valid_){document_.clear();if(deserializeJson(document_,source))return false;valid_=true;}
    return callback(document_.as<JsonObject>());
  }
 private:JsonDocument document_;bool valid_=false;
};
using DesignCache=JsonCache<0>;
using ContextCache=JsonCache<1>;
}
