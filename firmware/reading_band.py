"""How many readings Home really has to show, worked out before anything is laid out."""


def augment(c, Lambda):
    c['globals'].append({'id': 'readings_shown', 'type': 'int', 'initial_value': '0'})
    code = r'''int shown=0;
if(!id(saved_context).empty()&&uint32_t(millis()-id(context_received))<30000){std::vector<std::string> ready;
 json::parse_json(id(saved_context),[&](JsonObject ctx)->bool{for(JsonObject r:ctx["readings"].as<JsonArray>())if(r["available"].as<bool>())ready.push_back(r["id"].as<std::string>());return true;});
 alcove_display::DesignCache::instance().parse(id(saved_design),[&](JsonObject d)->bool{for(JsonObject r:d["readings"].as<JsonArray>())if(r["enabled"].as<bool>()&&std::find(ready.begin(),ready.end(),r["id"].as<std::string>())!=ready.end())shown++;return true;});}
id(readings_shown)=shown;'''
    next(s for s in c['script'] if s['id'] == 'render_design')['then'].insert(0, {'lambda': Lambda(code)})
