// mm. Supplier dimensions MUST be checked before printing production parts.
$fn=96;
N=7; tray_d=180; tray_h=15; floor_t=3; outer_wall=2.4; divider_t=2;
hub_r=20; case_d=210; case_wall=3; case_h=153;
tray_z=137; lid_z=153; lid_t=4; plate_z=30; plate_t=6;
shaft_d=8.2; bearing_d=22.2; bearing_h=7;
port_angle=38; port_r0=30; port_r1=86;
slide_clear=0.35; shutter_x=20; shutter_w=76; shutter_l=84; shutter_t=3;
// output coupler is purchased metal 5-to-8 mm; printed part is upper tray hub.
motor_hole_pitch=31; motor_boss_d=23;
cell_l=80; cell_w=12.7; cell_h=12.7; cell_hole_pitch=10;
function polar(r,a)=[r*cos(a),r*sin(a)];
module hole(d,h=100){cylinder(d=d,h=h,center=true);}
module sector(r0,r1,a,h){
 linear_extrude(h) polygon(concat(
 [for(t=[-a/2:1:a/2]) [r1*cos(t),r1*sin(t)]],
 [[r1*cos(a/2),r1*sin(a/2)]],
 [for(t=[a/2:-1:-a/2]) [r0*cos(t),r0*sin(t)]],
 [[r0*cos(-a/2),r0*sin(-a/2)]]));
}
module slot(p1,p2,d,h){hull(){translate(p1)cylinder(d=d,h=h);translate(p2)cylinder(d=d,h=h);}}
