include <params.scad>
module tray(){
 difference(){
  union(){
   cylinder(d=tray_d,h=floor_t);
   difference(){cylinder(d=tray_d,h=tray_h);translate([0,0,-1])cylinder(d=tray_d-2*outer_wall,h=tray_h+2);}
   cylinder(r=hub_r,h=tray_h);
   for(k=[0:N-1])rotate([0,0,(k+0.5)*360/N])translate([hub_r-1,-divider_t/2,floor_t])cube([tray_d/2-hub_r,divider_t,tray_h-floor_t]);
  }
  hole(shaft_d,50);
  for(k=[0:2])translate([14*cos(k*120),14*sin(k*120),0])hole(3.4,50);
  for(k=[0:2])translate([55*cos(k*120),55*sin(k*120),0])hole(3.4,50);
 }
}
module case_body(){
 difference(){
  union(){
   difference(){cylinder(d=case_d,h=case_h);translate([0,0,4])cylinder(d=case_d-2*case_wall,h=case_h+1);}
   for(a=[45,135,225,315])translate([99*cos(a),99*sin(a),case_h-14])cylinder(d=12,h=14);
   // TAL220 80mm body: fixed holes -65/-55, loaded holes -5/+5. Verify purchase drawing.
   translate([-80,-12,4])cube([40,24,6]);
  }
  for(a=[45,135,225,315])translate([99*cos(a),99*sin(a),case_h-8])hole(3.0,20);
  for(x=[-65,-55])translate([x,0,4])hole(5.4,30);
  for(a=[30,150,270])translate([75*cos(a),75*sin(a),0])hole(4.4,30);
  translate([-8,-110,12])cube([16,20,12]); // cable exit
 }
}
module lid(){
 difference(){
  cylinder(d=case_d,h=lid_t);
  translate([0,0,-1])sector(port_r0,port_r1,port_angle,lid_t+2);
  for(a=[45,135,225,315])translate([99*cos(a),99*sin(a),0])hole(3.5,20);
  // rails: x=15 / 101, only holes inside disk
  for(x=[18.15,97.85])for(y=[-20,20])translate([x,y,0])hole(3.4,20);
  // generic lock bracket mounting slots on opaque left half
  for(y=[-30,-10])translate([0,0,-1])slot([-50,y,0],[-20,y,0],3.4,lid_t+2);
 }
}
module shutter(){
 difference(){
  union(){cube([shutter_w,shutter_l,shutter_t]);translate([20,shutter_l-10,3])cube([36,8,12]);
   // elevated striker bridges ABOVE retaining rail; support stays inside rail lip
   translate([4,9,3])cube([8,16,17]);
   translate([-8,9,8])cube([20,16,12]);}
  translate([-5,17,14])rotate([0,90,0])hole(5.5,30);
 }
}
module rail(){ // print flat; lip retains shutter from lifting
 difference(){
  union(){cube([8,192,2]);cube([3,192,7.8]);translate([0,0,5.8])cube([6,192,2]);}
  for(y=[27,67,120,175])translate([1.5,y,0])hole(3.4,30);
 }
}
module shaft_hub(){
 difference(){
  cylinder(d=38,h=5);
  hole(shaft_d,20);
  for(k=[0:2])translate([14*cos(k*120),14*sin(k*120),0])hole(3.4,20);
  translate([0,0,2.5])rotate([0,90,0])hole(2.5,50);
 }
}
module weighing_plate(){
 difference(){
  cylinder(d=190,h=plate_t);
  for(x=[-5,5])translate([x,0,0])hole(4.5,30); // load side
  for(x=[-29,29])for(y=[-29,29])translate([x,y,0])hole(4.5,30); // tower supports
  for(x=[-35,35])for(y=[-16,16])translate([x,y,0])hole(3.5,30); // motor pedestal
  for(a=[0,120,240])translate([70*cos(a),70*sin(a),0])hole(3.4,30); // sensor/lock bracket attachment
 }
}
module motor_mount(){ // top z38, motor body fits inside; mount at z36
 difference(){
  union(){
   translate([-38,-23,0])cube([76,46,4]);
   for(x=[-28,24])translate([x,-23,0])cube([4,46,42]);
   translate([-28,-23,38])cube([56,46,4]);
  }
  translate([0,0,37])cylinder(d=motor_boss_d,h=8);
  translate([-21.6,-21.6,-1])cube([43.2,43.2,6]);
  for(x=[-1,1])for(y=[-1,1])translate([x*motor_hole_pitch/2,y*motor_hole_pitch/2,40])hole(3.4,12);
  for(x=[-35,35])for(y=[-16,16])translate([x,y,2])hole(3.4,12);
 }
}
module bearing_carrier(){ // at z108; seats110 and120; flange supports long rods
 difference(){
  union(){translate([-35,-35,0])cube([70,70,4]);cylinder(d=32,h=19);}
  translate([0,0,-1])cylinder(d=18,h=22);
  translate([0,0,-1])cylinder(d=bearing_d,h=10);
  translate([0,0,12])cylinder(d=bearing_d,h=bearing_h+1);
  for(x=[-29,29])for(y=[-29,29])translate([x,y,0])hole(4.5,50);
 }
}
module bearing_retainer(){
 difference(){translate([-35,-35,0])cube([70,70,2]);
 hole(18,10);
 for(x=[-29,29])for(y=[-29,29])translate([x,y,0])hole(4.5,20);}
}
module index_disk(){ // under tray, carries pin holes and optical flags
 difference(){
  cylinder(d=172,h=3);
  cylinder(d=46,h=10,center=true);
  for(k=[0:N-1])translate([72*cos(90+k*360/N),72*sin(90+k*360/N),0])hole(5.0,12);
  for(k=[0:2])translate([55*cos(k*120),55*sin(k*120),0])hole(3.4,12);
 }
 for(k=[0:N-1])rotate([0,0,k*360/N])translate([82,-1.5,-5])cube([4,3,6]);
 translate([61,-1.5,-9])cube([4,3,10]); // distinct inner home flag
}
module lock_bracket(){ // generic slotted plate; match purchased module before drilling
 difference(){cube([70,54,5]);for(y=[10,44])translate([0,0,-1])slot([8,y,0],[62,y,0],4.5,7);}
}
module sensor_bracket(){
 difference(){union(){cube([35,20,4]);cube([35,4,30]);}
 for(x=[8,27])translate([x,12,0])hole(3.4,12);
 for(x=[8,27])translate([x,0,18])rotate([90,0,0])hole(3.4,12);}
}
module camera_mount(){
 difference(){
  union(){cube([60,50,4]);translate([0,40,0])cube([60,10,18]);}
  translate([30,22,-1])cylinder(d=18,h=8);
  for(x=[19.5,40.5])translate([0,0,-1])slot([x,10,0],[x,34,0],2.4,7);
  for(x=[12,48])translate([x,45,10])rotate([90,0,0])hole(5.5,30);
 }
}
module fit_coupon(){
 difference(){cube([90,50,9]);
  for(i=[0:2])translate([15+i*27,28,-1])cylinder(d=22+i*0.2,h=12);
  for(i=[0:2])translate([15+i*27,7,-1])cylinder(d=8+i*0.2,h=12);
 }
}
module assembly(){
 color([0.8,0.85,0.9,0.25])case_body();
 color("silver")translate([-70,-cell_w/2,10])cube([cell_l,cell_w,cell_h]);
 color("orange")translate([0,0,plate_z])weighing_plate();
 color("gray")translate([0,0,36])motor_mount();
 color("black")translate([-21.15,-21.15,36])cube([42.3,42.3,38]);
 color("silver")translate([0,0,74])cylinder(d=5,h=22);
 color("silver")translate([0,0,78])cylinder(d=19,h=30);
 color("silver")translate([0,0,98])cylinder(d=8,h=50);
 for(x=[-29,29])for(y=[-29,29])color("silver")translate([x,y,36])cylinder(d=8,h=72);
 color("gray")translate([0,0,108])bearing_carrier();
 color("gray")translate([0,0,106])bearing_retainer();
 color("silver")translate([0,0,127])difference(){cylinder(d=16,h=5);hole(8,20);}
 color("orange")translate([0,0,132])shaft_hub();
 color("darkgray")translate([0,0,130])index_disk();
 color("teal")translate([0,0,tray_z])tray();
 color([0.8,0.8,0.8,0.6])translate([0,0,lid_z])lid();
 color("navy")translate([shutter_x,-42,lid_z+lid_t+2.4])shutter();
 color("gray")translate([16.65,-47,lid_z+lid_t])rail();
 color("gray")translate([99.35,-47,lid_z+lid_t])mirror([1,0,0])rail();
 // purchased rotor lock envelope: top below optical flags; extended guided pin
 color("purple")translate([-27,45,92])cube([54,42,28]);
 color("silver")translate([0,72,120])cylinder(d=4,h=13);
 color("gray")translate([-35,45,87])lock_bracket();
 color("purple")translate([-50,-46,159])cube([54,42,28]);
 color("silver")translate([4,-25,173.4])rotate([0,90,0])cylinder(d=5,h=16);
 // external camera tower; purchased extrusion envelope, not printable
 color("silver")translate([-10,130,0])cube([20,20,450]);
 color("silver")translate([-10,-10,435])cube([20,160,20]);
 color("black")translate([-30,-25,440])camera_mount();
}
