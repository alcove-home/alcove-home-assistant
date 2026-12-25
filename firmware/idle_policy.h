#pragma once
#include <algorithm>
#include <cstdint>
namespace alcove_display {
struct IdlePolicy {
  static bool night(int minute,int start,int end) {
    return minute>=0 && (start<end ? minute>=start&&minute<end : minute>=start||minute<end);
  }
  // During night-schedule hours a touch wakes the screen dimly, for only 10 s after the last touch.
  // If the screen was turned off from Home Assistant, it stays off through that wake (keep_off).
  static constexpr uint32_t NIGHT_WAKE_MS=10000;
  static constexpr int NIGHT_WAKE_FALLBACK=5;
  struct Level {int level;bool idle;int wake;bool keep_off;};
  static int night_wake(int active,int nighttime) {return std::min(active,nighttime>0?nighttime:NIGHT_WAKE_FALLBACK);}
  static Level decide(uint32_t inactive,int delay,int active,int dim,bool off,bool scheduled,int minute,int start,int end,int nighttime) {
    const int low=night_wake(active,nighttime);
    const bool hours=scheduled&&night(minute,start,end);
    if(off&&hours)return inactive<NIGHT_WAKE_MS?Level{low,false,low,true}:Level{0,true,low,true};
    if(off)return {0,true,active,false};
    if(delay==0)return {active,false,active,false};
    const uint32_t delay_ms=uint32_t(delay)*1000;
    if(hours) {
      if(inactive<std::min(delay_ms,NIGHT_WAKE_MS))return {low,false,low,false};
      const int level=std::min(active,nighttime);
      return {level,level<active,low,false};
    }
    if(inactive<delay_ms)return {active,false,active,false};
    const int level=std::min(active,dim);
    return {level,level<active,active,false};
  }
  // Between sunset and sunrise the screen is never brighter than the evening limit. Unknown sun times: no limit.
  static int evening_cap(int active,bool enabled,int limit,int minute,int sunset,int sunrise) {
    if(!enabled||sunset<0||sunrise<0||sunset==sunrise||!night(minute,sunset,sunrise))return active;
    return std::min(active,limit);
  }
  static int brightness(uint32_t inactive,int delay,int active,int dim,bool scheduled,int minute,int start,int end,int nighttime) {
    return decide(inactive,delay,active,dim,false,scheduled,minute,start,end,nighttime).level;
  }
};
// Paused or stopped music keeps its hold for 3 minutes, then the display behaves normally again.
struct MusicHold {
  uint32_t last=0;bool any=false;
  bool held(bool playing,uint32_t now) {
    if(playing){last=now;any=true;return true;}
    return any&&uint32_t(now-last)<180000;
  }
};
// Music playing on a speaker assigned to this display keeps the Music page up instead of Home or the clock.
struct MusicFocus {
  bool was_playing=false,pending=false;
  // True when the Music page should open now. A start opens it once the screen has been untouched
  // for 5 s (not over Settings); after that, the return-to-Home time brings Music back instead of Home.
  bool open(bool playing,bool on_music,bool settings,bool busy,uint32_t inactive,uint32_t home_after_ms) {
    if(!playing){was_playing=pending=false;return false;}
    if(!was_playing){was_playing=true;pending=!on_music;}
    if(on_music){pending=false;return false;}
    if(busy)return false;
    if(pending&&!settings&&inactive>=5000){pending=false;return true;}
    return home_after_ms>0&&inactive>=home_after_ms;
  }
};
}
