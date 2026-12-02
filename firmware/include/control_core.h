#pragma once
#include <cmath>
#include <cstdint>

namespace pill {
constexpr int SLOTS=7, PULSES=3200;
inline int target(int slot) { return (slot*PULSES+SLOTS/2)/SLOTS; }
enum class State { IDLE, REFILL, INSPECTION, READY, DISPENSING, VERIFYING, ERROR, EMERGENCY };
enum class Phase { NONE, RETRACT, MOVE, ENGAGE, BASELINE, UNLOCK, WAIT_CLOSE };
enum class Result { NONE, NO_CHANGE, REMOVAL_ESTIMATED, PARTIAL_OR_UNCERTAIN };
struct Inputs {
 bool lid=false, shutter=false, latch=false, emergency_ok=false;
 bool rotor_engaged=false, rotor_retracted=false, index=false;
 bool homed=false, rtc_valid=false, arrived=false, weight_stable=false;
 bool weight_calibrated=false;
 float grams=0;
 uint32_t sample_time=0;
};
struct Outputs {
 bool motor=false, retract_rotor=false, unlock_shutter=false;
 int slot=-1;
};
class Controller {
public:
 State state=State::IDLE;
 Phase phase=Phase::NONE;
 Result result=Result::NONE;
 const char* fault="";
 float delta=0;
 // Must be set from validation, not claims of sensor performance.
 float min_delta=0.2f, expected=1.0f, tolerance=0.1f;
 bool commissioned=false;
 uint32_t last_occurrence=0;
 Outputs output{};
 bool closed(const Inputs& i) const {return i.lid&&i.shutter&&i.latch&&i.emergency_ok;}
 bool motionSafe(const Inputs& i) const {
   return closed(i)&&i.rotor_retracted&&!i.rotor_engaged;
 }
 bool fresh(const Inputs& i,uint32_t now) const {
   return i.weight_calibrated&&i.weight_stable&&std::isfinite(i.grams)&&
          uint32_t(now-i.sample_time)<500;
 }
 bool arm(const Inputs& i) {
   if(!commissioned || !closed(i)||!i.homed||!i.rtc_valid||!i.rotor_engaged||i.rotor_retracted)
     return false;
   if(state!=State::IDLE) return false;
   state=State::READY; return true;
 }
 bool begin(int slot,uint32_t occurrence,const Inputs& i,uint32_t now) {
   if(state!=State::READY||!commissioned||slot<0||slot>=7||occurrence==0||
      occurrence<=last_occurrence||!closed(i)||!i.homed||!i.rtc_valid||
      !i.rotor_engaged||i.rotor_retracted||!i.weight_calibrated) return false;
   last_occurrence=occurrence; // adapter MUST persist before calling begin in deployment
   output.slot=slot; result=Result::NONE; state=State::DISPENSING;
   setPhase(Phase::RETRACT,now); return true;
 }
 bool refill(const Inputs& i) {
   if((state!=State::IDLE&&state!=State::READY)||!i.emergency_ok) return false;
   output={}; state=State::REFILL; return true;
 }
 bool inspect() {if(state!=State::REFILL)return false; state=State::INSPECTION;return true;}
 void inspected() {if(state==State::INSPECTION)state=State::REFILL;}
 bool endRefill(const Inputs& i) {
   if(state!=State::REFILL||!closed(i)) return false;
   state=State::IDLE;return true; // adapter invalidates home/content and explicitly confirms them
 }
 void fail(const char* why) { fault=why;state=State::ERROR;phase=Phase::NONE;output={}; }
 bool reset(const Inputs& i,bool local_confirm) {
   if(!local_confirm||!closed(i)||(state!=State::ERROR&&state!=State::EMERGENCY))return false;
   output={};state=State::IDLE;fault="";return true; // no implicit re-arm/home
 }
 void tick(const Inputs& i,uint32_t now) {
   output.motor=false;output.unlock_shutter=false;output.retract_rotor=false;
   if(!i.emergency_ok){state=State::EMERGENCY;phase=Phase::NONE;output={};return;}
   if(!commissioned){output={};return;}
   if(i.rotor_engaged&&i.rotor_retracted){fail("rotor_sensor_contradiction");return;}
   if(state==State::ERROR||state==State::EMERGENCY||state==State::IDLE||
      state==State::REFILL||state==State::INSPECTION)return;
   if(!i.rtc_valid){fail("rtc_invalid");return;}
   if(!i.lid){fail("lid_open");return;}
   if(state==State::READY){if(!i.shutter||!i.latch)fail("unexpected_access");return;}
   if(state==State::VERIFYING){
     if(!closed(i)||!i.rotor_engaged||!i.index){fail("verification_interlock");return;}
     if(elapsed(now)>20000){fail("weight_unstable");return;}
     if(elapsed(now)>2000&&fresh(i,now)&&uint32_t(i.sample_time-entered)<0x80000000u){
       delta=before-i.grams;
       if(delta < -min_delta) result=Result::PARTIAL_OR_UNCERTAIN;
       else if(delta<min_delta)result=Result::NO_CHANGE;
       else if(std::fabs(delta-expected)<=tolerance)result=Result::REMOVAL_ESTIMATED;
       else result=Result::PARTIAL_OR_UNCERTAIN;
       state=State::READY;phase=Phase::NONE;output={};
     } return;
   }
   switch(phase){
   case Phase::RETRACT:
     if(!closed(i)){fail("retract_interlock");return;}
     output.retract_rotor=true;
     if(i.rotor_retracted&&!i.rotor_engaged)setPhase(Phase::MOVE,now);
     else if(elapsed(now)>2000)fail("rotor_retract_timeout");
     break;
   case Phase::MOVE:
     if(!motionSafe(i)){fail("motion_interlock");return;}
     output.retract_rotor=true;output.motor=true;
     if(i.arrived){output.motor=false;output.retract_rotor=false;
       if(!i.index){fail("index_missing");return;}setPhase(Phase::ENGAGE,now);}
     else if(elapsed(now)>40000)fail("move_timeout");
     break;
   case Phase::ENGAGE:
     if(!closed(i)||!i.index){fail("engage_interlock");return;}
     if(i.rotor_engaged&&!i.rotor_retracted)setPhase(Phase::BASELINE,now);
     else if(elapsed(now)>2000)fail("rotor_engage_timeout");
     break;
   case Phase::BASELINE:
     if(!closed(i)||!i.rotor_engaged||!i.index){fail("baseline_interlock");return;}
     if(elapsed(now)>20000){fail("baseline_timeout");return;}
     if(elapsed(now)>2000&&fresh(i,now)){before=i.grams;setPhase(Phase::UNLOCK,now);}
     break;
   case Phase::UNLOCK:
     if(!i.rotor_engaged||!i.index){fail("rotor_not_locked");return;}
     output.unlock_shutter=elapsed(now)<2000;
     if(!i.shutter){output.unlock_shutter=false;setPhase(Phase::WAIT_CLOSE,now);}
     else if(elapsed(now)>10000){
       if(!i.latch){fail("shutter_not_relocked");return;}
       result=Result::NO_CHANGE;state=State::READY;phase=Phase::NONE;
     } break;
   case Phase::WAIT_CLOSE:
     if(!i.rotor_engaged||!i.index){fail("rotor_moved_during_access");return;}
     if(i.shutter&&i.latch){state=State::VERIFYING;entered=now;}
     else if(elapsed(now)>120000)fail("access_timeout");
     break;
   default: fail("invalid_phase");break;
   }
 }
private:
 uint32_t entered=0;
 float before=0;
 uint32_t elapsed(uint32_t now)const{return uint32_t(now-entered);}
 void setPhase(Phase p,uint32_t now){phase=p;entered=now;}
};
}
