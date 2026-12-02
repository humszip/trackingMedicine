#include "../include/control_core.h"
#include <cassert>
#include <iostream>
using namespace pill;
Inputs good(){Inputs i;i.lid=i.shutter=i.latch=i.emergency_ok=true;
 i.rotor_engaged=i.index=i.homed=i.rtc_valid=i.weight_calibrated=true;return i;}
int main(){
 const int targets[]={0,457,914,1371,1829,2286,2743};
 for(int k=0;k<7;k++)assert(target(k)==targets[k]);
 Controller c;auto i=good();assert(!c.arm(i));c.commissioned=true;assert(c.arm(i));
 assert(!c.begin(7,1,i,0));assert(c.begin(1,1,i,0));
 c.tick(i,1);assert(c.output.retract_rotor&&!c.output.motor);
 i.rotor_engaged=false;i.rotor_retracted=true;c.tick(i,2);c.tick(i,3);assert(c.output.motor);
 i.arrived=true;c.tick(i,4);assert(!c.output.motor&&!c.output.unlock_shutter);
 i.rotor_engaged=true;i.rotor_retracted=false;c.tick(i,5);
 i.weight_stable=true;i.grams=1000;i.sample_time=3000;c.tick(i,3000);
 c.tick(i,3001);assert(c.output.unlock_shutter&&!c.output.motor);
 i.shutter=false;i.latch=false;c.tick(i,3100);assert(!c.output.unlock_shutter);
 i.shutter=true;i.latch=true;c.tick(i,4000);assert(c.state==State::VERIFYING);
 i.grams=999;i.sample_time=6100;c.tick(i,6100);
 assert(c.state==State::READY&&c.result==Result::REMOVAL_ESTIMATED);
 assert(!c.begin(1,1,i,6200)); // duplicate occurrence must not reopen
 assert(c.begin(2,2,i,6200));i.rotor_engaged=false;i.rotor_retracted=true;c.tick(i,6201);
 i.shutter=false;c.tick(i,6202);assert(c.state==State::ERROR&&!c.output.motor);
 assert(!c.reset(i,true));i.shutter=true;assert(c.reset(i,true));
 i.emergency_ok=false;c.tick(i,6300);assert(c.state==State::EMERGENCY&&!c.output.unlock_shutter);
 Controller t;t.commissioned=true;i=good();assert(t.arm(i));assert(t.begin(0,1,i,0));
 t.tick(i,2001);assert(t.state==State::ERROR); // stuck rotor pin
 Controller s;s.commissioned=true;i=good();assert(s.arm(i));i.rtc_valid=false;s.tick(i,0);
 assert(s.state==State::ERROR);
 Controller n;n.commissioned=true;i=good();i.rotor_retracted=true;assert(!n.arm(i));
 std::cout<<"PASS: targets, uncommissioned gate, access cycle, duplicate, interlock, emergency, timeout, RTC, contradictory pin sensors\n";
}
