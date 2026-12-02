// Bench integration skeleton. NOT an automatic medication product.
#include <Arduino.h>
#include <Wire.h>
#include <AccelStepper.h>
#include <HX711.h>
#include <RTClib.h>
#include "control_core.h"

namespace Pins {
constexpr int STEP=18,DIR=19,RUN=23,SHUTTER_RELEASE=25;
constexpr int HX_CLK=26,HX_DATA=27,HOME=32,INDEX=33;
constexpr int LID=34,SHUTTER=35,LATCH=36,ESTOP=39;
constexpr int ROTOR_ENGAGED=13,ROTOR_RETRACTED=14,ROTOR_RELEASE=17;
constexpr int BUZZER=16,LED=5,BUTTON=4;
}
// GPIO5 status LED is active LOW, wired via 330 ohm to 3.3V to preserve boot pull-up.
constexpr bool COMMISSIONED=false;
AccelStepper motor(AccelStepper::DRIVER,Pins::STEP,Pins::DIR);
HX711 scale;
RTC_DS3231 rtc;
pill::Controller controller;
bool rtcFound=false;
uint32_t lastPrint=0;

void safeOutputs(){
 digitalWrite(Pins::RUN,LOW);
 digitalWrite(Pins::SHUTTER_RELEASE,LOW);
 digitalWrite(Pins::ROTOR_RELEASE,LOW);
}
pill::Inputs readInputs(){
 pill::Inputs i;
 i.lid=digitalRead(Pins::LID)==LOW;
 i.shutter=digitalRead(Pins::SHUTTER)==LOW;
 i.latch=digitalRead(Pins::LATCH)==LOW;
 i.emergency_ok=digitalRead(Pins::ESTOP)==LOW;
 i.rotor_engaged=digitalRead(Pins::ROTOR_ENGAGED)==LOW;
 i.rotor_retracted=digitalRead(Pins::ROTOR_RETRACTED)==LOW;
 i.index=digitalRead(Pins::INDEX)==LOW;
 i.rtc_valid=rtcFound&&!rtc.lostPower();
 // TODO: timed, bounded home state machine; never assume position=0 at startup.
 i.homed=false;
 // TODO: calibrated sliding window (30 NEW samples), validity reset after access/motion.
 i.weight_calibrated=false;i.weight_stable=false;
 return i;
}
void setup(){
 for(int p:{Pins::RUN,Pins::SHUTTER_RELEASE,Pins::ROTOR_RELEASE,Pins::BUZZER,Pins::LED}){
   digitalWrite(p,LOW);pinMode(p,OUTPUT);
 }
 safeOutputs();Serial.begin(115200);
 for(int p:{Pins::LID,Pins::SHUTTER,Pins::LATCH,Pins::ESTOP,
            Pins::ROTOR_ENGAGED,Pins::ROTOR_RETRACTED,Pins::HOME,Pins::INDEX})pinMode(p,INPUT);
 pinMode(Pins::BUTTON,INPUT_PULLUP);
 Wire.begin(21,22);Wire.setTimeOut(20);rtcFound=rtc.begin();
 motor.setMaxSpeed(100);motor.setAcceleration(400);motor.setMinPulseWidth(4);
 scale.begin(Pins::HX_DATA,Pins::HX_CLK);
 controller.commissioned=COMMISSIONED;
 Serial.println("BENCH ONLY: no auto-home/schedule/unlock; calibrate and complete adapters first.");
}
void loop(){
 const auto i=readInputs();
 controller.tick(i,millis());
 // TODO: persist occurrence in NVS BEFORE begin(); persist interrupted state.
 // TODO: RTC schedule adapter, nonblocking home, motion target, ACK event queue.
 // Only controller output + hardware interlock can authorize any step.
 if(COMMISSIONED){
   digitalWrite(Pins::SHUTTER_RELEASE,controller.output.unlock_shutter);
   digitalWrite(Pins::ROTOR_RELEASE,controller.output.retract_rotor);
   digitalWrite(Pins::RUN,controller.output.motor&&controller.motionSafe(i));
   if(controller.output.motor&&controller.motionSafe(i))motor.run();
 }else safeOutputs();
 // Raw ADC diagnostic only. Never label raw counts as grams.
 if(scale.is_ready()){
   const long raw=scale.read();
   if(millis()-lastPrint>1000){lastPrint=millis();Serial.printf("raw=%ld lid=%d shutter=%d latch=%d index=%d rtc=%d\n",raw,i.lid,i.shutter,i.latch,i.index,i.rtc_valid);}
 }
 digitalWrite(Pins::LED,i.emergency_ok?LOW:HIGH);
}
