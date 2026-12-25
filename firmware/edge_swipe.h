#pragma once
#include <cstdint>
#include <cstdlib>
#include <algorithm>
namespace alcove_display {
// Coordinates are calibrated display pixels. Only edge-start gestures count.
class EdgeSwipe {
 public:
  enum Action {NONE=0,SETTINGS=1,HOME=2};
  static EdgeSwipe &instance(){static EdgeSwipe value;return value;}
  // Opt-in hardware profile; the existing portrait build retains its 800px default.
  void configure_height(int height){height_=std::max(2*20+72,height);active_=false;action_=NONE;}
  // A flipped display reports touches in panel coordinates; gestures work in what the user sees.
  void set_rotation(int degrees){rotation_=degrees;}
  // Mirrors LvglComponent::rotate_coordinates, which does the same for widgets.
  void display_point(int &x,int &y) const {
    int was_x=x,was_y=y;
    if(rotation_==180){x=479-was_x;y=height_-1-was_y;}
    else if(rotation_==90){x=was_y;y=479-was_x;}
    else if(rotation_==270){x=height_-1-was_y;y=was_x;}
  }
  int display_y(int x,int y) const {display_point(x,y);return y;}
  void begin(int x,int y,uint32_t now,bool allowed,int fingers){
    display_point(x,y);action_=NONE;active_=allowed&&fingers==1&&y>=0&&y<height_&&(y<20||y>=height_-20);
    if(!active_)return;
    action_=y<20?SETTINGS:HOME;x_=x;y_=y;last_x_=x;last_y_=y;started_=now;
  }
  void update(int x,int y,int fingers){
    if(!active_)return;
    if(fingers!=1){active_=false;return;}
    display_point(x,y);last_x_=x;last_y_=y;
    if(std::abs(x-x_)>64)active_=false;
  }
  int pull_distance() const {return active_&&action_==SETTINGS?std::max(0,std::min(height_,last_y_-y_)):0;}
  Action finish(uint32_t now,bool allowed){
    bool active=active_;active_=false;
    int dy=last_y_-y_;
    if(!active||!allowed||uint32_t(now-started_)>1500||std::abs(dy)<72||std::abs(dy)<2*std::abs(last_x_-x_))return NONE;
    return (action_==SETTINGS&&dy>0)||(action_==HOME&&dy<0)?action_:NONE;
  }
 private:
  bool active_=false;Action action_=NONE;
  int rotation_=0;
  int height_=800;
  int x_=0,y_=0,last_x_=0,last_y_=0;uint32_t started_=0;
};
}
