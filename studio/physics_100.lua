--[[
studio/physics_100.lua: 109 Roblox character physics tests run AT THE SAME TIME, one bot per test
=====================================================================================================

What this is
  The third Obby-Knowledge Studio physics batch (2026-12-16). Every test gets its own lane: its own default
  NPC (R6 unless marked R15), its own parts folder, 45 studs apart on x from x 400, 25 lanes per row, rows
  400 studs apart on z (workspace.OKPar). All 109 tests ran in parallel in one call, each result was stored
  in its own slot and merged at the end (owner rule: "run multiple tests at the same time ... logged
  separately and merged at the end"). Studio is used only for numbers, never for videos.

How to run (empty baseplate, Play mode, never edit the place)
  1. start_stop_play true.
  2. execute_luau Server: the KIT section below (installs _G.OKP and _G.OKP.PAR; hides the player).
  3. execute_luau Client: studio/split_screen_client.lua (split screen: one live view per running lane, plus
     title bar, live panel and log bottom right and an overview camera). The older single-view CLIENT
     section at the end of this file still works.
  Never-stuck: runAll gives every lane a guaranteed finish, a watchdog timeout (default 60 s, logged as
  TIMEOUT with the stuck position) and safe result logging (NO RESULT / ERROR); see the comment above runAll.
  Keep Play running between batches and send only new jobs: installing the kit again costs time.
  4. execute_luau Server: return _G.OKP.batch109()   (about 2 minutes for all 109)
     and return _G.OKP.recheck()                      (tunnelling and slow walk-off rechecks)
  5. start_stop_play false.
  Settings in every lane: UseJumpPower false, JumpHeight 7.2, WalkSpeed 16, Gravity 196.2, network owner the
  server, inputs once per 60 Hz frame from RunService.PreSimulation, 0.8 s settle after every placement.

RESULTS (R6 unless marked)
  Running jump vs WalkSpeed: apex 7.53 and 33 frames (0.550 s) in the air at EVERY WalkSpeed 8..100;
    travel = WalkSpeed x 0.55 exactly (8: 4.40, 16: 8.8, 24: 13.2, 32: 17.6, 50: 27.5, 100: 55.0).
  Running jump vs JumpHeight (apex / air frames / travel at WalkSpeed 16):
    0: no jump | 2: 2.06/17/4.60 | 4: 4.08/24/6.40 | 6: 6.30/30/8.00 | 8: 8.34/34/9.07 | 10: 10.39/39/10.40
    12: 12.14/42/11.20 | 15: 15.48/47/12.53 | 20: 20.55/54/14.40 | 30: 30.22/66/17.60 | 50: 50.87/86/22.93
    The apex is 1-4% above JumpHeight; air time follows 2*sqrt(2h/196.2) plus about 1 frame.
  R15: running jump apex 7.31, 32 frames, 8.53 studs; standing jump the same apex.
    Ground start 0/0/13.9/16.0 (R6 0/0/14.1..14.5/16.0 on Plastic-like materials), stop 4 frames, slide 0.36.
  Air control (R6 and R15 identical): release 16,16,16,13.6,11.2,8.8,6.5,4.1,1.7,0.1,0 = -2.4 per frame
    from the 2nd frame after release; reversing reaches -15 after 15 frames (-2.4 per frame the whole way).
  Climbing speed = 0.7 x WalkSpeed: truss at WalkSpeed 8 / 16 / 32 / 50 = 5.6 / 11.2 / 22.4 / 35.0, R15 truss
    and R15 ladder 11.2 (same as R6). Ladder rungs 2 apart: 0.1 thick NOT climbable (8.6 then Freefall),
    0.2, 0.5 and 1 thick climb at 11.2; 0.2 deep rungs also climb.
  Swimming (terrain water): R6 speed per frame 0,0,7.0,10.1,11.5,12.2,12.6,12.9,13.1,13.2 (about 0.83 x
    WalkSpeed, 26.4 at WalkSpeed 32); R15 0,0,6.7,9.3,10.3,10.7,10.9,11.0,11.1 (0.69 x WalkSpeed, slower than
    R6). Idle in water: floats up about 1.1 (R6) / 2.2 (R15) studs/s.
  Materials (frames 1..7 of speed from standing, stop frames, slide): top speed 16 on every material.
    Ice 0,0,3.7,7.4,11.1,14.8,16 / 7 / 0.78 (slowest by far). Glass and ForceField 11.3 / 5 / 0.40. Marble
    10.3 / 5 / 0.42. Neon, Mud, Snow 12.4 / 5 / 0.38. Fabric, DiamondPlate 13.4 / 5 / 0.37. Grass, Slate,
    Pebble, Granite, Foil 14.1 / 4 / 0.36. Wood, Concrete 14.5 / 4 / 0.35. Brick 14.8, Cobblestone, Salt 14.6
    / 4 / 0.34. Sand 15.1 / 4 / 0.33 (grippiest).
  CustomPhysicalProperties Friction (FrictionWeight 100): 0 = cannot really walk (top 7.1 after 1 s, slides
    3.76 for 62 frames); 0.05 = 10 frames to 16, slide 1.19; 0.1 = 6 frames, 0.71; 0.5 = 0.32; 1 and 2 =
    0.29 (no gain above 1). Acceleration per frame = about 43 x Friction studs/s up to the cap.
  Falls 20 / 50 / 100 / 200 / 400 studs: impact 85 / 134 / 193 / 275 / 392 studs/s, NO fall damage (health
    100), states Freefall > Landed > Running, full speed again 4 frames after landing every time.
    1000-stud fall (621 studs/s) onto a 0.2-thick floor: lands, no tunnelling.
  Tunnelling through thin walls by WalkSpeed: 100 and 150 stop; 200 went through once; 250 and 300 stopped;
    400, 500 and 700 go through 0.05 and 1-stud walls; a 4-stud wall stops WalkSpeed 500. Unreliable
    between 200 and 400, reliable from about 500 for walls up to 1 stud.
  Conveyors (anchored part with AssemblyLinearVelocity 5 / 20 / 40): carried at exactly 5 / 20 / 40.
  Spinning platform (AssemblyAngularVelocity, standing 8 from the centre): 1 rad/s carried 7.84 of 8 studs
    and turned 57 deg; 3 rad/s 19.4 of 24 and turned 172 deg (slips behind at high spin).
  Seat: walking into a 2x1x2 Seat sits at once; jumping out rises 7.29 (a normal jump).
  Elasticity 1 vs 0 floor, 20-stud drop: no bounce on either (the humanoid cancels it).
  Double jump: a second press mid-air does nothing.
  Slopes (MaxSlopeAngle 89, walking speed along the ramp): 60, 62, 64, 66 deg 16.0 (full speed); 68 deg
    9.0 (stalling; 70 deg 4.33 earlier). Standing on a 30 deg Ice slope: no slide. MaxSlopeAngle 30 on a
    45 deg slope: stopped at the foot (0.13 studs/s).
  Automatic step-up by WalkSpeed: 8: 2.1, 16: 2.1, 32: 2.2, 50: 2.3. R15 step-up = HipHeight + 0.2
    (HipHeight 3: 3.2, 5: 5.2; default 2.19: 2.3 earlier).
  Longest running gap (jump pressed 0.8 past the edge): WalkSpeed 16: 10 (R6 and R15), 24: 16, 32: 21.
  Walking off an edge (body starts to drop / Freefall state, studs past the edge):
    WalkSpeed 8: 0.82 / 1.32 | 16: 1.08 / 2.15 | 24: 1.55 / 3.15 | 32: 1.49 / 3.63 | 50: 2.59 / 5.92
    R15 at 16: forward 0.97 / 2.04, sideways 1.50 / 2.57. The Freefall state starts about 0.12 s after the
    feet leave, so the coyote distance grows with WalkSpeed (about 0.12 s x speed + 0.3).
  Spinner bar (24 long, hinge motor, character 7 from the hub): 1 rad/s pushes 9.4, 3 rad/s 22.3, 8 rad/s
    97.8 (flung 20.6 studs), 12 rad/s 150.6 (27.5 studs). The bar at torso height also put the NPC into the
    Climbing state.
]]

-- ======================================== KIT (Server) ========================================
-- OKP100: parallel-lane kit for the 100-test batch (studio/physics_100.lua)
local Players=game:GetService("Players") local RS=game:GetService("RunService") local Rep=game:GetService("ReplicatedStorage")
local P={TOP=51,EDGE=20} _G.OKP=P
local function value(n,cls) local v=Rep:FindFirstChild(n) or Instance.new(cls or "StringValue") v.Name=n v.Parent=Rep return v end
P.labelV,P.liveV,P.logV,P.camV=value("OKTestLabel"),value("OKLive"),value("OKLog"),value("OKCamAt","Vector3Value")
function P.log(s) local l=string.split(P.logV.Value,"\n") table.insert(l,s) while #l>18 do table.remove(l,1) end P.logV.Value=table.concat(l,"\n") end
local plr=Players:GetPlayers()[1]
if plr and plr.Character and plr.Character:FindFirstChild("HumanoidRootPart") then plr.Character:PivotTo(CFrame.new(-500,100,-500)) plr.Character.HumanoidRootPart.Anchored=true end
local root=workspace:FindFirstChild("OKPar") or Instance.new("Folder") root.Name="OKPar" root.Parent=workspace
local PAR={} P.PAR=PAR
function PAR.lane(i,rig)
	local L={i=i,x=400+((i-1)%25)*45,z0=math.floor((i-1)/25)*400}
	L.folder=Instance.new("Folder") L.folder.Name="lane"..i L.folder.Parent=root
	L.parts=Instance.new("Folder",L.folder)
	local npc=Players:CreateHumanoidModelFromDescription(Instance.new("HumanoidDescription"),rig=="R15" and Enum.HumanoidRigType.R15 or Enum.HumanoidRigType.R6)
	npc.Name="OKLane"..i npc.Parent=L.folder
	L.ch,L.hum,L.root=npc,npc.Humanoid,npc.HumanoidRootPart
	L.hum.UseJumpPower=false L.hum.JumpHeight=7.2 L.hum.WalkSpeed=16
	L.DOWN=rig=="R15" and (L.hum.HipHeight+L.root.Size.Y/2) or 3
	L.root:SetNetworkOwner(nil)
	return L
end
function PAR.v(L,v) return v+Vector3.new(L.x,0,L.z0) end
function PAR.part(L,size,pos,props,class)
	local p=Instance.new(class or "Part") p.Anchored=true p.Size=size p.Position=PAR.v(L,pos)
	for k,val in props or {} do p[k]=val end
	p.Parent=L.parts return p
end
function PAR.floor(L,props) return PAR.part(L,Vector3.new(30,2,300),Vector3.new(0,P.TOP-1,0),props) end
function PAR.clear(L) L.parts:ClearAllChildren() end
function PAR.place(L,feetY,z,side,x)
	L.hum:Move(Vector3.zero) L.hum.Jump=false L.hum.AutoRotate=not side
	L.root.AssemblyLinearVelocity=Vector3.zero L.root.AssemblyAngularVelocity=Vector3.zero
	L.ch:PivotTo(CFrame.new(PAR.v(L,Vector3.new(x or 0,feetY+L.DOWN,z)))*CFrame.Angles(0,side and math.rad(90) or math.pi,0))
	task.wait(0.8)
end
function PAR.pos(L) return L.root.Position-Vector3.new(L.x,0,L.z0) end
-- drive: one controller call per 60 Hz frame until ctl returns true, maxF frames pass, or the lane is stopped
-- by the watchdog (L.stop). The connection is kept on the lane so a stopped lane never leaks it.
function PAR.drive(L,ctl,maxF)
	local f,done=0,false
	local c
	c=RS.PreSimulation:Connect(function()
		f+=1
		local ok,stop=pcall(ctl,f,L.root,L.hum)
		if not ok or stop or f>=maxF or L.stop then done=true c:Disconnect() end
	end)
	L.conn=c
	while not done and not L.stop do task.wait() end
	if c.Connected then c:Disconnect() end
	if L.hum.Parent then L.hum:Move(Vector3.zero) L.hum.Jump=false L.hum.AutoRotate=true end
end
-- runAll: every job in its own lane at the same time; results merged in job order at the end.
-- NEVER-STUCK RULES (a nil result once crashed a lane thread before it counted itself finished, and the batch
-- waited forever):
--   1. a lane is counted finished exactly once, in finish(), whatever happens (result, error, timeout);
--   2. every result is passed through tostring, so nil / numbers / tables can never crash the logging;
--   3. a watchdog per lane (opts.laneTimeout, default 60 s) stops a lane that never ends, records
--      "TIMEOUT after N s" with the last position, and frees it;
--   4. the whole batch also has a hard deadline (opts.batchTimeout, default laneTimeout + 30 s).
function PAR.runAll(jobs,opts)
	opts=opts or {}
	local LIMIT=opts.laneTimeout or 60
	local results,done,left,t0={},{},#jobs,os.clock()
	P.labelV.Value=string.format("TEST: %d physics tests at once, one bot per test (parallel lanes)",#jobs)
	P.camV.Value=Vector3.new(400+12*45,P.TOP,200)
	local function finish(i,job,L,r)
		if done[i] then return end
		done[i]=true
		if type(r)=="table" then local t={} for _,x in r do table.insert(t,tostring(x)) end r=table.concat(t,"; ") end
		results[i]=tostring(r)
		pcall(P.log,"#"..i.." "..tostring(job[1])..": "..results[i])
		if L then L.stop=true if L.conn and L.conn.Connected then L.conn:Disconnect() end task.delay(opts.linger or 0,function() L.folder:Destroy() end) end
		left-=1
		P.liveV.Value=string.format("%d of %d tests finished, %d bots still running\n%.0f s so far",#jobs-left,#jobs,left,os.clock()-t0)
	end
	for i,job in jobs do
		local L
		local th=task.spawn(function()
			local ok,r=pcall(function()
				L=PAR.lane(i,job[3])
				L.folder:SetAttribute("Label",job[1])
				return job[2](L)
			end)
			if not ok then r="ERROR "..tostring(r) elseif r==nil then r="NO RESULT (the test returned nothing: fix its end condition)" end
			finish(i,job,L,r)
		end)
		task.delay(job.timeout or LIMIT,function()
			if done[i] then return end
			local where=""
			if L and L.root and L.root.Parent then local p=PAR.pos(L) where=string.format(" (stuck at z %.1f, y %.1f above the floor top)",p.Z,p.Y-P.TOP-L.DOWN) end
			if L then L.stop=true end
			pcall(task.cancel,th)
			finish(i,job,L,"TIMEOUT after "..(job.timeout or LIMIT).." s"..where)
		end)
	end
	local deadline=os.clock()+(opts.batchTimeout or LIMIT+30)
	while left>0 and os.clock()<deadline do task.wait(0.25) end
	P.labelV.Value=string.format("TEST: %d tests finished in %.0f s",#jobs,os.clock()-t0)
	local out={}
	for i,job in jobs do table.insert(out,string.format("%03d %s | %s",i,job[1],results[i] or "LOST (batch deadline)")) end
	return out
end
function PAR.runJump(L,opts)
	opts=opts or {}
	PAR.clear(L) PAR.floor(L,opts.floorProps)
	if opts.ws then L.hum.WalkSpeed=opts.ws end
	if opts.jh then L.hum.JumpHeight=opts.jh end
	PAR.place(L,P.TOP,-120,opts.side)
	local y0,z0,t0,peak,res=L.root.Position.Y,nil,nil,-99,nil
	local mv=opts.move or Vector3.new(0,0,1)
	PAR.drive(L,function(f,root,hum)
		if f<(opts.standFrames or 0) then hum:Move(Vector3.zero) else hum:Move(mv) end
		if f==(opts.jumpAt or 30) then hum.Jump=true elseif f==(opts.jumpAt or 30)+1 then hum.Jump=false end
		local dy=root.Position.Y-y0 peak=math.max(peak,dy)
		if not t0 and dy>0.02 then t0=f z0=root.Position end
		if t0 and f>t0+3 and dy<0.02 then res={peak,f-t0,(root.Position-z0)} return true end
	end,300)
	L.hum.WalkSpeed=16 L.hum.JumpHeight=7.2
	return res
end
function PAR.walkSpeed(L,mv,frames,setup)
	PAR.clear(L) PAR.floor(L) if setup then setup(L) end
	PAR.place(L,P.TOP,-120,false)
	local a,b
	PAR.drive(L,function(f,root,hum) hum:Move(mv) if f==30 then a=root.Position elseif f==30+frames then b=root.Position return true end end,40+frames)
	return (b-a)*60/frames
end

-- ======================================== BATCH OF 109 (Server) ========================================
function _G.OKP.batch109()
local P=_G.OKP local PAR=P.PAR local TOP=P.TOP local V=Vector3.new local Z=Vector3.zero
local function f2(x) return string.format("%.2f",x) end
local function hs(r) local v=r.AssemblyLinearVelocity return V(v.X,0,v.Z).Magnitude end
local FREE=Enum.HumanoidStateType.Freefall
local function jump(o) return function(L) local r=PAR.runJump(L,o) if not r then return "no jump" end
 return string.format("apex %.2f, air %d frames (%.3f s), travel %.2f",r[1],r[2],r[2]/60,V(r[3].X,0,r[3].Z).Magnitude) end end
local function accel(o) return function(L)
 PAR.clear(L) PAR.floor(L,o.fp) if o.ws then L.hum.WalkSpeed=o.ws end PAR.place(L,TOP,-120,false)
 local ws=L.hum.WalkSpeed local sp,f95,stopF,rel,slide,top={},nil,nil,nil,nil,0
 PAR.drive(L,function(f,root,hum) local s=hs(root)
  if f<=60 then hum:Move(V(0,0,1)) if f<=7 then table.insert(sp,string.format("%.1f",s)) end if not f95 and s>=0.95*ws then f95=f end top=s
  else hum:Move(Z) if f==61 then rel=root.Position end if s<0.05 then slide=(root.Position-rel).Magnitude stopF=f-60 return true end end end,600)
 return string.format("speed per frame %s, 95%% at frame %s, top %.2f, stops in %s frames, slide %s",table.concat(sp,"/"),tostring(f95),top,tostring(stopF),slide and f2(slide) or "still sliding after 9 s") end end
local function fall(o) return function(L)
 PAR.clear(L) if o.thin then PAR.part(L,V(30,0.2,30),V(0,TOP-0.1,0)) else PAR.floor(L) end
 PAR.place(L,TOP,0,false) L.ch:PivotTo(CFrame.new(PAR.v(L,V(0,TOP+o.h+L.DOWN,0)))) L.root.AssemblyLinearVelocity=Z
 local st,land,vy,full={},nil,0,nil local con=L.hum.StateChanged:Connect(function(_,n) table.insert(st,n.Name) end)
 PAR.drive(L,function(f,root,hum)
  if not land then vy=math.min(vy,root.AssemblyLinearVelocity.Y) if f>3 and hum.FloorMaterial~=Enum.Material.Air then land=f end if root.Position.Y<TOP-20 then return true end
  else hum:Move(V(0,0,1)) if hs(root)>=15.2 then full=f-land return true end end end,900)
 con:Disconnect()
 if not land then return string.format("FELL THROUGH the floor at %.0f studs/s",-vy) end
 return string.format("impact %.1f studs/s, full speed %s frames after landing, health %d, states %s",-vy,tostring(full),L.hum.Health,table.concat(st,">")) end end
local function tunnel(ws,t) return function(L)
 PAR.clear(L) PAR.floor(L) PAR.part(L,V(30,20,t),V(0,TOP+10,0)) L.hum.WalkSpeed=ws PAR.place(L,TOP,-140,false)
 local m=0 PAR.drive(L,function(f,root,hum) hum:Move(V(0,0,1)) m=math.max(m,hs(root)) if f>150 then return true end end,160)
 local z=PAR.pos(L).Z return string.format("%s (root z %.1f, top speed %.0f)",z>t and "WENT THROUGH" or "stopped",z,m) end end
local function conveyor(v) return function(L)
 PAR.clear(L) local fl=PAR.floor(L) fl.AssemblyLinearVelocity=V(0,0,v) PAR.place(L,TOP,-100,false)
 local a,b PAR.drive(L,function(f,root) if f==30 then a=root.Position elseif f==90 then b=root.Position return true end end,100)
 return string.format("carried at %.2f studs/s",(b-a).Magnitude) end end
local function rot(w) return function(L)
 PAR.clear(L) local pl=PAR.part(L,V(30,2,30),V(0,TOP-1,0)) pl.AssemblyAngularVelocity=V(0,w,0) PAR.place(L,TOP,0,false,8)
 local a,b,la,lb PAR.drive(L,function(f,root) if f==30 then a=PAR.pos(L) la=root.CFrame.LookVector elseif f==90 then b=PAR.pos(L) lb=root.CFrame.LookVector return true end end,100)
 return string.format("moved %.2f studs in 1 s (riding would be %.1f), body turned %.0f deg",(b-a).Magnitude,w*8,math.deg(math.acos(math.clamp(la:Dot(lb),-1,1)))) end end
local function seat(L)
 PAR.clear(L) PAR.floor(L) PAR.part(L,V(2,1,2),V(0,TOP+0.5,0),nil,"Seat") PAR.place(L,TOP,-8,false)
 local sat,peak,y0 PAR.drive(L,function(f,root,hum)
  if not sat then hum:Move(V(0,0,1)) if hum.Sit then sat=f end
  else if f==sat+30 then hum.Jump=true y0=root.Position.Y peak=y0 elseif f==sat+31 then hum.Jump=false end
   if y0 then peak=math.max(peak,root.Position.Y) end if f>sat+80 then return true end end end,300)
 return string.format("sat: %s (frame %s); jump out of the seat rises %.2f",tostring(sat~=nil),tostring(sat),peak and peak-y0 or -1) end
local function bounce(e) return function(L)
 PAR.clear(L) PAR.floor(L,{CustomPhysicalProperties=PhysicalProperties.new(0.7,0.3,e,1,100)}) PAR.place(L,TOP,0,false)
 L.ch:PivotTo(CFrame.new(PAR.v(L,V(0,TOP+20+L.DOWN,0)))) L.root.AssemblyLinearVelocity=Z
 local land,peak PAR.drive(L,function(f,root) local y=root.Position.Y-(TOP+L.DOWN)
  if not land then if f>5 and y<1 then land=f peak=y end else peak=math.max(peak,y) if f>land+60 then return true end end end,300)
 return "rebound height "..f2(peak or -1) end end
local function dj(L)
 PAR.clear(L) PAR.floor(L) PAR.place(L,TOP,-120,false) local y0=L.root.Position.Y local second,peak=false,0
 PAR.drive(L,function(f,root,hum) hum:Move(V(0,0,1)) if f==30 or f==45 then hum.Jump=true elseif f==31 or f==46 then hum.Jump=false end
  if f>=46 and f<=54 and root.AssemblyLinearVelocity.Y>30 then second=true end peak=math.max(peak,root.Position.Y-y0) if f>90 then return true end end,100)
 return string.format("second press mid-air: extra jump %s, apex %.2f",tostring(second),peak) end
local function climb(o) return function(L)
 PAR.clear(L) PAR.floor(L) if o.ws then L.hum.WalkSpeed=o.ws end
 if o.truss then PAR.part(L,V(2,80,2),V(0,TOP+40,1),nil,"TrussPart") else local s=o.sp or 2 for y=TOP+s,TOP+80,s do PAR.part(L,V(4,o.t or 0.2,o.d or 1),V(0,y,(o.d or 1)/2)) end end
 PAR.place(L,TOP,-3,false) local y1,y2
 PAR.drive(L,function(f,root,hum) hum:Move(V(0,0,1)) if f==60 then y1=root.Position.Y elseif f==120 then y2=root.Position.Y return true end end,130)
 return string.format("climb %.2f studs/s, state %s",y2-y1,L.hum:GetState().Name) end end
local function swim(o) return function(L)
 PAR.clear(L) PAR.floor(L) if o.ws then L.hum.WalkSpeed=o.ws end
 local cf=CFrame.new(PAR.v(L,V(0,TOP+10,0))) workspace.Terrain:FillBlock(cf,V(28,20,120),Enum.Material.Water)
 PAR.place(L,TOP,-50,false) task.wait(1)
 local sp,top,y0,y1={},0 PAR.drive(L,function(f,root,hum) local s=hs(root)
  if f<=90 then hum:Move(V(0,0,1)) if f<=12 then table.insert(sp,string.format("%.1f",s)) end top=s
  else hum:Move(Z) if f==100 then y0=root.Position.Y elseif f==220 then y1=root.Position.Y return true end end end,230)
 local st=L.hum:GetState().Name workspace.Terrain:FillBlock(cf,V(28,20,120),Enum.Material.Air)
 return string.format("swim speed per frame %s, top %.2f, idle vertical drift %.2f studs/s, state %s",table.concat(sp,"/"),top,(y1-y0)/2,st) end end
local function air(rev) return function(L)
 PAR.clear(L) PAR.floor(L) PAR.place(L,TOP,-120,false) local sp,rf={},nil
 PAR.drive(L,function(f,root,hum) if f<40 then hum:Move(V(0,0,1)) else hum:Move(rev and V(0,0,-1) or Z) end
  if f==30 then hum.Jump=true elseif f==31 then hum.Jump=false end local vz=root.AssemblyLinearVelocity.Z
  if f>=39 and f<=54 then table.insert(sp,string.format("%.1f",rev and vz or hs(root))) end if rev and not rf and f>=40 and vz<=-15 then rf=f-40 end if f>56 then return true end end,60)
 return (rev and ("air reversal: -15 reached after "..tostring(rf).." frames; vz ") or "air release, speed per frame ")..table.concat(sp,"/") end end
local function slope(o) return function(L)
 PAR.clear(L) PAR.floor(L) local a=math.rad(o.a)
 local r=PAR.part(L,V(12,1,60),Z,o.props) r.CFrame=CFrame.new(PAR.v(L,V(0,TOP+30*math.sin(a)-0.5*math.cos(a),30*math.cos(a)+0.5*math.sin(a))))*CFrame.Angles(-a,0,0)
 if o.msa then L.hum.MaxSlopeAngle=o.msa end
 if o.stand then PAR.place(L,TOP+15*math.sin(a)+0.3,15*math.cos(a),false) else PAR.place(L,TOP,-10,false) end
 local p1,p2 PAR.drive(L,function(f,root,hum) if not o.stand then hum:Move(V(0,0,1)) end if f==70 then p1=root.Position elseif f==130 then p2=root.Position return true end end,140)
 local d=p2-p1 return string.format("speed %.2f studs/s (vertical %.2f/s), state %s",d.Magnitude,d.Y,L.hum:GetState().Name) end end
local function stepup(o) return function(L)
 if o.ws then L.hum.WalkSpeed=o.ws end if o.hip then L.hum.HipHeight=o.hip L.DOWN=o.hip+L.root.Size.Y/2 end
 local best=0 for h=o.from or 1.8,o.to or 3,o.step or 0.1 do
  PAR.clear(L) PAR.floor(L) PAR.part(L,V(20,h,10),V(0,TOP+h/2,5)) PAR.place(L,TOP,-12,o.side) local ok=false
  PAR.drive(L,function(f,root,hum) hum:Move(V(0,0,1)) if PAR.pos(L).Z>0.5 and root.Position.Y>TOP+h+L.DOWN-0.4 then ok=true return true end end,150)
  if ok then best=h else break end end
 return "highest automatic step-up "..f2(best) end end
local function gap(o) return function(L)
 if o.ws then L.hum.WalkSpeed=o.ws end local best
 for g=o.from,o.to do
  PAR.clear(L) PAR.part(L,V(30,2,150),V(0,TOP-1,-75)) PAR.part(L,V(30,2,60),V(0,TOP-1,g+30)) PAR.place(L,TOP,-70,false)
  local res,pressed PAR.drive(L,function(f,root,hum) hum:Move(V(0,0,1)) local p=PAR.pos(L)
   if not pressed and p.Z>=0.8 then hum.Jump=true pressed=true elseif pressed then hum.Jump=false end
   if p.Y<TOP-6 then res=false return true end
   if p.Z>g+1.5 and hum.FloorMaterial~=Enum.Material.Air then res=true return true end end,400)
  if res then best=g else break end end
 return "longest gap cleared "..tostring(best).." studs (jump pressed 0.8 past the edge)" end end
local function edge(o) return function(L)
 if o.ws then L.hum.WalkSpeed=o.ws end PAR.clear(L) PAR.part(L,V(30,2,150),V(0,TOP-1,-75)) PAR.place(L,TOP,-40,o.side)
 local z,drop PAR.drive(L,function(f,root,hum) hum:Move(V(0,0,1)) local p=PAR.pos(L)
  if not drop and p.Y<TOP+L.DOWN-0.05 then drop=p.Z end if hum:GetState()==FREE then z=p.Z return true end end,300)
 return string.format("body starts to drop %.2f past the edge, Freefall state at %.2f",drop or -1,z or -1) end end
local function spinner(w) return function(L)
 PAR.clear(L) PAR.floor(L) PAR.place(L,TOP,0,false,7)
 local hub=PAR.part(L,V(1,1,1),V(0,TOP+3,0)) hub.CanCollide=false local bar=PAR.part(L,V(1,1,24),V(0,TOP+3,0)) bar.Anchored=false
 local a0=Instance.new("Attachment",hub) a0.Axis=V(0,1,0) a0.SecondaryAxis=V(1,0,0) local a1=Instance.new("Attachment",bar) a1.Axis=V(0,1,0) a1.SecondaryAxis=V(1,0,0)
 local h=Instance.new("HingeConstraint",hub) h.Attachment0=a0 h.Attachment1=a1 h.ActuatorType=Enum.ActuatorType.Motor h.AngularVelocity=w h.MotorMaxTorque=1e9 h.MotorMaxAcceleration=1e9
 local st={} local con=L.hum.StateChanged:Connect(function(_,n) st[n.Name]=true end) local p0=PAR.pos(L) local m=0
 PAR.drive(L,function(f,root) m=math.max(m,hs(root)) if f>150 then return true end end,160) con:Disconnect()
 local n={} for k in st do table.insert(n,k) end
 return string.format("tip %.0f studs/s: max push %.1f, moved %.2f in 2.5 s, states %s",w*12,m,(PAR.pos(L)-p0).Magnitude,table.concat(n,",")) end end
local J={} local function add(n,fn,rig) table.insert(J,{n,fn,rig}) end
for _,ws in {8,12,20,24,28,32,40,50,75,100} do add("running jump at WalkSpeed "..ws,jump({ws=ws})) end
for _,jh in {0,2,4,6,8,10,12,15,20,30,50} do add("running jump at JumpHeight "..jh,jump({jh=jh})) end
add("R15 running jump",jump({}),"R15") add("R15 standing jump",jump({move=Z}),"R15") add("R15 ground acceleration and stop",accel({}),"R15")
add("R15 air control: input released mid-air",air(false),"R15") add("R15 air control: input reversed mid-air",air(true),"R15")
add("R6 air control: input released mid-air",air(false)) add("R6 air control: input reversed mid-air",air(true))
add("R15 TrussPart climb speed",climb({truss=true}),"R15") add("R15 ladder rungs 2 apart",climb({sp=2}),"R15") add("R15 swimming (terrain water)",swim({}),"R15")
add("R15 walk-off edge forward (coyote)",edge({}),"R15") add("R15 walk-off edge sideways (coyote)",edge({side=true}),"R15")
add("R15 longest running gap jump",gap({from=8,to=15}),"R15") add("R15 step-up with HipHeight 3",stepup({hip=3,from=1.8,to=6,step=0.2}),"R15") add("R15 step-up with HipHeight 5",stepup({hip=5,from=1.8,to=8,step=0.2}),"R15")
for _,m in {"Ice","Glass","Wood","Grass","Concrete","Neon","ForceField","Slate","Brick","Marble","Fabric","Pebble","Granite","DiamondPlate","Foil","Cobblestone","Sand","Mud","Snow","Salt"} do add("ground acceleration on "..m,accel({fp={Material=Enum.Material[m]}})) end
for _,fr in {0,0.05,0.1,0.5,1,2} do add("ground acceleration, CustomPhysicalProperties Friction "..fr,accel({fp={CustomPhysicalProperties=PhysicalProperties.new(0.7,fr,0.5,100,1)}})) end
for _,h in {20,50,100,200,400} do add("fall from "..h.." studs (landing recovery, fall damage)",fall({h=h})) end
add("fall 1000 studs onto a 0.2-thick floor (tunnelling)",fall({h=1000,thin=true}))
add("WalkSpeed 100 into a 0.05 wall (tunnelling)",tunnel(100,0.05)) add("WalkSpeed 500 into a 0.05 wall",tunnel(500,0.05)) add("WalkSpeed 1000 into a 0.05 wall",tunnel(1000,0.05)) add("WalkSpeed 500 into a 1-stud wall",tunnel(500,1))
for _,v in {5,20,40} do add("conveyor (AssemblyLinearVelocity) "..v,conveyor(v)) end
for _,w in {1,3} do add("spinning platform (AssemblyAngularVelocity) "..w.." rad/s",rot(w)) end
add("Seat: walk into it, then jump out",seat) add("bounce: Elasticity 1 floor, 20-stud drop",bounce(1)) add("bounce: Elasticity 0 floor, 20-stud drop",bounce(0))
add("double jump: second press mid-air",dj)
add("ladder rungs 0.1 thick, 2 apart",climb({t=0.1})) add("ladder rungs 0.5 thick, 2 apart",climb({t=0.5})) add("ladder rungs 1 thick, 2 apart",climb({t=1})) add("ladder rungs 0.2 deep, 2 apart",climb({d=0.2}))
for _,ws in {8,32,50} do add("TrussPart climb at WalkSpeed "..ws,climb({truss=true,ws=ws})) end
add("R6 swimming (terrain water)",swim({})) add("R6 swimming at WalkSpeed 32",swim({ws=32}))
for _,a in {60,62,64,66,68} do add("slope "..a.." deg walking speed (MaxSlopeAngle 89)",slope({a=a})) end
add("standing still on a 30 deg Ice slope",slope({a=30,stand=true,props={Material=Enum.Material.Ice}}))
add("45 deg slope with MaxSlopeAngle 30",slope({a=45,msa=30}))
for _,ws in {8,32,50} do add("automatic step-up at WalkSpeed "..ws,stepup({ws=ws})) end
add("longest running gap jump at WalkSpeed 24",gap({ws=24,from=12,to=26})) add("longest running gap jump at WalkSpeed 32",gap({ws=32,from=16,to=32}))
for _,ws in {8,32,50} do add("walk-off edge at WalkSpeed "..ws.." (coyote)",edge({ws=ws})) end
for _,w in {1,3,8,12} do add("spinner bar hit at "..w.." rad/s",spinner(w)) end
local out=PAR.runAll(J) table.insert(out,1,#J.." tests") return table.concat(out,"\n")
end

-- ======================================== RECHECK: tunnelling and slow walk-offs (Server) ========================================
function _G.OKP.recheck()
local P=_G.OKP local PAR=P.PAR local TOP=P.TOP local V=Vector3.new
local function tunnel(ws,t) return function(L)
 PAR.clear(L) PAR.part(L,V(30,2,1200),V(0,TOP-1,0)) PAR.part(L,V(30,20,t),V(0,TOP+10,0)) L.hum.WalkSpeed=ws PAR.place(L,TOP,-140,false)
 local maxz,miny,first=-999,999,nil
 PAR.drive(L,function(f,root,hum) hum:Move(V(0,0,1)) local p=PAR.pos(L) maxz=math.max(maxz,p.Z) miny=math.min(miny,p.Y) if not first and p.Z>t then first=f end if f>150 then return true end end,160)
 local p=PAR.pos(L) return string.format("%s; first past the wall at frame %s, end z %.1f y %.1f, lowest y %.1f",first and "WENT THROUGH" or "stopped",tostring(first),p.Z,p.Y-TOP,miny-TOP) end end
local function edge(ws) return function(L)
 L.hum.WalkSpeed=ws PAR.clear(L) PAR.part(L,V(30,2,150),V(0,TOP-1,-75)) PAR.place(L,TOP,-10,false)
 local z,drop PAR.drive(L,function(f,root,hum) hum:Move(V(0,0,1)) local p=PAR.pos(L)
  if not drop and p.Y<TOP+L.DOWN-0.05 then drop=p.Z end if hum:GetState()==Enum.HumanoidStateType.Freefall then z=p.Z return true end end,600)
 return string.format("body starts to drop %.2f past the edge, Freefall state at %.2f",drop or -1,z or -1) end end
local J={}
for _,ws in {150,200,250,300,400,500} do table.insert(J,{"WalkSpeed "..ws.." into a 0.05 wall",tunnel(ws,0.05)}) end
for _,ws in {300,500,700} do table.insert(J,{"WalkSpeed "..ws.." into a 1-stud wall",tunnel(ws,1)}) end
table.insert(J,{"WalkSpeed 500 into a 4-stud wall",tunnel(500,4)})
table.insert(J,{"walk-off edge at WalkSpeed 8",edge(8)}) table.insert(J,{"walk-off edge at WalkSpeed 16 (check)",edge(16)}) table.insert(J,{"walk-off edge at WalkSpeed 24",edge(24)})
return table.concat(PAR.runAll(J),"\n")
end

return "kit, batch109 and recheck installed"

--[[ ======================================== CLIENT (run on the Client datamodel) ========================================
local RS=game:GetService("RunService") local Rep=game:GetService("ReplicatedStorage") local lp=game.Players.LocalPlayer
local gui=lp.PlayerGui:FindFirstChild("OKLabel") or Instance.new("ScreenGui") gui.Name="OKLabel" gui.ResetOnSpawn=false gui.Parent=lp.PlayerGui
local title=gui:FindFirstChild("T") or Instance.new("TextLabel") title.Name="T" title.Parent=gui
title.Size=UDim2.new(1,0,0,70) title.Position=UDim2.new(0,0,0,10) title.BackgroundColor3=Color3.new(0,0,0) title.BackgroundTransparency=0.35 title.TextColor3=Color3.new(1,1,1) title.Font=Enum.Font.GothamBold title.TextScaled=true
local function box(n,pos,size,ay) local f=gui:FindFirstChild(n) or Instance.new("TextLabel") f.Name=n f.Parent=gui f.AnchorPoint=Vector2.new(1,1) f.Position=pos f.Size=size f.BackgroundColor3=Color3.new(0,0,0) f.BackgroundTransparency=0.3 f.TextColor3=Color3.new(1,1,1) f.Font=Enum.Font.Code f.TextSize=15 f.TextWrapped=true f.TextXAlignment=Enum.TextXAlignment.Left f.TextYAlignment=ay return f end
local live=box("Live",UDim2.new(1,-10,1,-10),UDim2.new(0,560,0,120),Enum.TextYAlignment.Top) live.TextColor3=Color3.fromRGB(120,255,140)
local log=box("Log",UDim2.new(1,-10,1,-140),UDim2.new(0,560,0,380),Enum.TextYAlignment.Bottom)
local cam=workspace.CurrentCamera
pcall(function() RS:UnbindFromRenderStep("OKCam") end)
cam.CameraType=Enum.CameraType.Scriptable
RS:BindToRenderStep("OKCam",Enum.RenderPriority.Camera.Value+1,function()
 local a,b,c=Rep:FindFirstChild("OKTestLabel"),Rep:FindFirstChild("OKLive"),Rep:FindFirstChild("OKLog")
 if a then title.Text=a.Value end if b then live.Text=b.Value end if c then log.Text=c.Value end
 local f=Rep:FindFirstChild("OKCamAt")
 if f and f.Value.Magnitude>0 then cam.CFrame=CFrame.lookAt(f.Value+Vector3.new(-200,140,-260),f.Value) end
end)
return "display on"
]]
