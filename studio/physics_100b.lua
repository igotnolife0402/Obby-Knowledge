--[[
studio/physics_100b.lua: a second batch of 100 brand-new physics tests, all run at the same time (parallel lanes)
================================================================================================================

Needs the KIT from studio/physics_100.lua installed first (PAR.lane / part / place / drive / runAll with the
never-stuck rules: guaranteed finish, per-lane timeout, safe result logging). Watch it with
studio/split_screen_client.lua (4 x 3 tiles that rotate every 8 s so every bot is seen).

How to run (Studio Play in an empty baseplate, nothing saved):
  1. execute_luau Server: the KIT section of studio/physics_100.lua.
  2. execute_luau Server: this whole file (defines _G.OKP.batch100b).
  3. execute_luau Client: studio/split_screen_client.lua.
  4. execute_luau Server:
       return table.concat(_G.OKP.PAR.runAll(_G.OKP.batch100b(), {laneTimeout = 150, linger = 2}), "\n")
  5. Stop Play.

What it covers (none of these were in physics_tests.lua, physics_suite.lua or the first 109):
  moving platforms moved by CFrame (sideways, up, down, rotating, with and without AssemblyLinearVelocity),
  jumping from an elevator, jumping on a conveyor, ramp launches, running jumps from uphill and downhill ramps,
  balls and lying cylinders, truss jump-off / strafe / jump-in, longest gap and highest ledge for every
  JumpHeight, headhitter gaps for every ceiling height, drop-jump landing distance, gaps up onto higher platforms,
  a wall pushing the bot, sideways and diagonal gaps, analog (thumbstick) movement, mid-air turns, bunny hopping,
  balance beams, stairs, very thin floors, walking over small gaps without jumping, pushing unanchored blocks, Ice
  jumps / slides / turns, swimming up and climbing out of water, and R15 checks.

Sweeps use bisection (maxOf): the low end must pass and the high end must fail, then the middle is tried until the
step (0.25 studs) is reached. Limits near a noisy edge (long jumps) can differ by a step or two between runs.

Results: see data/measured.json key "batch_100b" and docs/roblox_foundations.txt section "100 MORE TESTS (batch 2)".
]]

function _G.OKP.batch100b()
local P=_G.OKP local PAR=P.PAR local TOP=P.TOP local V=Vector3.new local Z=Vector3.zero
local AIR=Enum.Material.Air
local function hs(r) local v=r.AssemblyLinearVelocity return V(v.X,0,v.Z).Magnitude end
local function grounded(L) return L.hum.FloorMaterial~=AIR end
-- box by extents in lane coordinates
local function box(L,x0,x1,y0,y1,z0,z1,props,class)
	return PAR.part(L,V(x1-x0,y1-y0,z1-z0),V((x0+x1)/2,(y0+y1)/2,(z0+z1)/2),props,class)
end
-- ramp whose top surface ends at the edge (0, TOP, 0), rising toward +z (up) or falling toward +z
local function ramp(L,a,up)
	local p=Instance.new("Part") p.Anchored=true p.Size=V(30,2,60)
	p.CFrame=CFrame.new(PAR.v(L,V(0,TOP,0)))*CFrame.Angles(math.rad(up and -a or a),0,0)*CFrame.new(0,-1,-30)
	p.Parent=L.parts return p
end
local function rampFeet(a,up,z) local t=math.tan(math.rad(a)) return TOP+(up and z*t or -z*t)+0.1 end
-- one running jump across; o: g (gap), dh (target height), low (lower floor beyond the edge), ceil (ceiling height
-- above the start floor), side, move, ws, jh, startZ, pressZ, ramp {angle, up}, noJump, props (start floor)
local function across(L,o)
	PAR.clear(L)
	if o.ramp then ramp(L,o.ramp[1],o.ramp[2]) else box(L,-15,15,TOP-2,TOP,-150,0,o.props) end
	local dh=o.dh or 0
	if o.g then box(L,-15,15,TOP+dh-20,TOP+dh,o.g,o.g+40) end
	if o.low then box(L,-15,15,TOP+o.low-2,TOP+o.low,0,300) end
	if o.ceil then box(L,-15,15,TOP+o.ceil,TOP+o.ceil+1,-40,(o.g or 0)+40) end
	L.hum.WalkSpeed=o.ws or 16 L.hum.JumpHeight=o.jh or 7.2
	local sz=o.startZ or -8
	PAR.place(L,o.ramp and rampFeet(o.ramp[1],o.ramp[2],sz) or TOP,sz,o.side)
	local mv=o.move or V(0,0,1)
	local pressed,took,res,land
	-- lowest floor the bot can legally be on (a ramp start can be below the edge)
	local low=math.min(0,dh,o.low or 0)
	if o.ramp then low=math.min(low,rampFeet(o.ramp[1],o.ramp[2],sz)-TOP) end
	PAR.drive(L,function(f,root,hum)
		hum:Move(mv) local p=PAR.pos(L)
		if not o.noJump then
			if not pressed and p.Z>=(o.pressZ or 0) then hum.Jump=true pressed=f elseif pressed then hum.Jump=false end
		elseif not pressed and p.Z>0 then pressed=f end
		if pressed and not took and (o.noJump or root.AssemblyLinearVelocity.Y>5) then took=p land={peak=-99} end
		if took then land.peak=math.max(land.peak,p.Y-L.DOWN-TOP) end
		if p.Y<TOP+low+L.DOWN-6 then res=false return true end
		if o.g then
			-- success only when standing on the target (a bot wedged on a face or back on the start is not a landing)
			if pressed and grounded(L) and p.Z>o.g+0.3 and p.Y>TOP+dh+L.DOWN-0.6 then res=true if land then land.at=p end return true end
			if pressed and f>pressed+150 then res=false return true end
		elseif took and f>pressed+5 and grounded(L) then
			land.at=p res=true return true
		end
	end,o.maxF or 400)
	L.hum.WalkSpeed=16 L.hum.JumpHeight=7.2
	return res==true,land,took
end
-- bisection: lo must pass, hi must fail
local function maxOf(lo,hi,step,try)
	local log={}
	local a=try(lo) table.insert(log,lo..(a and "+" or "-"))
	if not a then return "FAILS even at "..lo.." (lower the range)" end
	local b=try(hi) table.insert(log,hi..(b and "+" or "-"))
	if b then return "PASSES at the top of the range "..hi.." (extend the range)" end
	while hi-lo>step do
		local m=math.floor((lo+hi)/2/step+0.5)*step
		if m<=lo or m>=hi then break end
		if try(m) then lo=m table.insert(log,m.."+") else hi=m table.insert(log,m.."-") end
	end
	return string.format("max %s, first fail %s (tries %s)",lo,hi,table.concat(log," "))
end
local function gapMax(o,lo,hi) return function(L) return maxOf(lo or 5,hi or 16,0.25,function(g) local oo=table.clone(o) oo.g=g return (across(L,oo)) end) end end
-- running jump at a ledge (wall face at z 6) of height h; o: jh, side, stand
local function climb(L,h,o)
	PAR.clear(L) PAR.floor(L) box(L,-15,15,TOP,TOP+h,6,40)
	L.hum.JumpHeight=o.jh or 7.2
	PAR.place(L,TOP,o.stand and 5.4 or -8,o.side)
	local pressed,res
	PAR.drive(L,function(f,root,hum) local p=PAR.pos(L)
		hum:Move(V(0,0,1))
		if not pressed and ((o.stand and f>=2) or (not o.stand and p.Z>=3)) then hum.Jump=true pressed=f elseif pressed then hum.Jump=false end
		if p.Z>6.4 and p.Y>TOP+h+L.DOWN-0.6 and grounded(L) then res=true return true end
		if pressed and f>pressed+90 then res=false return true end
	end,300)
	L.hum.JumpHeight=7.2
	return res==true
end
-- 12x1x12 platform moved by CFrame every frame; o: vel (Vector3 studs/s) or rot (deg/s), setVel, frames, after,
-- jumpAt, off (bot z offset from the centre)
local function platform(L,o)
	PAR.clear(L)
	local pl=box(L,-6,6,TOP-1,TOP,-6,6)
	PAR.place(L,TOP,o.off or 0,false)
	local c0,p0=L.root.Position,pl.Position
	local lv0=L.root.CFrame.LookVector
	local air,gap,relPeak,afterVy,afterRise=0,0,-99,0,-99
	local F=o.frames or 120
	PAR.drive(L,function(f,root,hum)
		if f<=F then
			if o.rot then
				pl.CFrame=pl.CFrame*CFrame.Angles(0,math.rad(o.rot/60),0)
				if o.setVel then pl.AssemblyAngularVelocity=V(0,math.rad(o.rot),0) end
			else
				pl.CFrame=pl.CFrame+o.vel/60
				if o.setVel then pl.AssemblyLinearVelocity=o.vel end
			end
		else pl.AssemblyLinearVelocity=Z pl.AssemblyAngularVelocity=Z end
		local feet=root.Position.Y-L.DOWN-(pl.Position.Y+0.5)
		if f<=F then if not grounded(L) then air+=1 end gap=math.max(gap,math.abs(feet)) end
		if o.jumpAt then
			if f==o.jumpAt then hum.Jump=true elseif f==o.jumpAt+1 then hum.Jump=false end
			if f>o.jumpAt then relPeak=math.max(relPeak,feet) end
		end
		if f>F then afterVy=math.max(afterVy,root.AssemblyLinearVelocity.Y) afterRise=math.max(afterRise,feet) end
		return f>=F+(o.after or 0)
	end,F+(o.after or 0)+5)
	local lv=L.root.CFrame.LookVector
	local yaw=math.deg(math.atan2(lv.X,lv.Z)-math.atan2(lv0.X,lv0.Z)) yaw=(yaw+540)%360-180
	local function flat(v) return V(v.X,0,v.Z) end
	return {c0=c0,c1=L.root.Position,p0=p0,p1=pl.Position,air=air,gap=gap,relPeak=relPeak,afterVy=afterVy,afterRise=afterRise,yaw=yaw,
		r0=(flat(c0)-flat(p0)).Magnitude,r1=(flat(L.root.Position)-flat(pl.Position)).Magnitude}
end
local function water(L,on) workspace.Terrain:FillBlock(CFrame.new(PAR.v(L,V(0,TOP-10,0))),V(24,20,24),on and Enum.Material.Water or Enum.Material.Air) end
local function beam(L,w,side)
	PAR.clear(L) box(L,-w/2,w/2,TOP-2,TOP,-20,140) PAR.place(L,TOP,-15,side)
	local res
	PAR.drive(L,function(f,root,hum) hum:Move(V(0,0,1)) local p=PAR.pos(L)
		if p.Y<TOP+L.DOWN-3 then res=string.format("fell off after %.2f studs (x drift %.2f)",p.Z+15,p.X) return true end
		if f>=180 then res=string.format("stayed on for 3 s, %.2f studs walked, x drift %.2f",p.Z+15,p.X) return true end
	end,185)
	return res
end
local function stairs(L,h,d,side)
	PAR.clear(L) PAR.floor(L)
	for k=0,14 do box(L,-15,15,TOP,TOP+(k+1)*h,k*d,k*d+d) end
	PAR.place(L,TOP,-6,side)
	local top,res=15*h,nil
	PAR.drive(L,function(f,root,hum) hum:Move(V(0,0,1)) local up=PAR.pos(L).Y-L.DOWN-TOP
		if up>=top-0.3 then res=string.format("reached the top (15 steps, %g studs up) in %.2f s incl. 6 studs of approach, average %.2f studs/s up",top,f/60,top/(f/60)) return true end
		if f>=480 then res=string.format("STUCK at height %.2f of %g after 8 s",up,top) return true end
	end,490)
	return res
end
local function walkGap(L,g,side)
	PAR.clear(L) box(L,-15,15,TOP-2,TOP,-150,0) box(L,-15,15,TOP-2,TOP,g,150)
	PAR.place(L,TOP,-8,side)
	local res
	PAR.drive(L,function(f,root,hum) hum:Move(V(0,0,1)) local p=PAR.pos(L)
		if p.Y<TOP+L.DOWN-3 then res=string.format("fell into the gap (at z %.2f)",p.Z) return true end
		if p.Z>g+3 then res="walked across without jumping" return true end
	end,240)
	return res or "neither crossed nor fell in 4 s"
end
local function analog(L,mv)
	PAR.clear(L) PAR.floor(L) PAR.place(L,TOP,-120,false)
	local a,b
	PAR.drive(L,function(f,root) if f==10 then a=root.Position elseif f==40 then b=root.Position return true end
		L.hum:Move(mv) end,45)
	local v=(b-a)*2 return V(v.X,0,v.Z).Magnitude
end
local function truss(L) PAR.clear(L) PAR.floor(L) PAR.part(L,V(2,30,2),V(0,TOP+15,3),nil,"TrussPart") end

local J={}
local function add(name,fn,rig) table.insert(J,{name,fn,rig}) end

-- moving platforms moved by CFrame (no velocity) ----------------------------------------------------------
for _,s in {5,10,20,40,80} do
	add("platform moved sideways by CFrame at "..s.." studs/s, bot standing still",function(L)
		local r=platform(L,{vel=V(s,0,0)})
		local m,pm=r.c1.X-r.c0.X,r.p1.X-r.p0.X
		return string.format("bot moved %.2f of the platform's %.2f studs in 2 s (rides %.0f%%), air frames %d",m,pm,100*m/pm,r.air)
	end)
end
for _,s in {10,20} do
	add("platform moved by CFrame plus AssemblyLinearVelocity at "..s.." studs/s",function(L)
		local r=platform(L,{vel=V(s,0,0),setVel=true})
		local m,pm=r.c1.X-r.c0.X,r.p1.X-r.p0.X
		return string.format("bot moved %.2f of the platform's %.2f studs in 2 s (rides %.0f%%), air frames %d",m,pm,100*m/pm,r.air)
	end)
end
for _,s in {10,40} do
	add("platform moving down by CFrame at "..s.." studs/s",function(L)
		local r=platform(L,{vel=V(0,-s,0),frames=60})
		return string.format("bot dropped %.2f of %.2f in 1 s, air frames %d of 60, largest feet gap %.2f",r.c0.Y-r.c1.Y,r.p0.Y-r.p1.Y,r.air,r.gap)
	end)
end
for _,s in {5,10,20,40} do
	add("elevator: platform moving up by CFrame at "..s.." studs/s, then stops",function(L)
		local r=platform(L,{vel=V(0,s,0),frames=60,after=40})
		return string.format("rode up %.2f of %.2f, air frames %d, largest feet gap %.2f; after the stop: max upward speed %.1f, max feet above platform %.2f",r.c1.Y-r.c0.Y,r.p1.Y-r.p0.Y,r.air,r.gap,r.afterVy,r.afterRise)
	end)
end
for _,s in {10,20} do
	add("jump from an elevator moving up at "..s.." studs/s",function(L)
		local r=platform(L,{vel=V(0,s,0),frames=90,jumpAt=30})
		return string.format("highest feet above the moving platform %.2f (jump on a still floor rises about 7.5)",r.relPeak)
	end)
end
for _,d in {45,180} do
	add("platform rotated by CFrame at "..d.." deg/s, bot 4 studs off centre",function(L)
		local r=platform(L,{rot=d,frames=180,off=4})
		return string.format("platform turned %d deg in 3 s; bot turned %.0f deg, distance from centre %.2f -> %.2f",d*3,r.yaw,r.r0,r.r1)
	end)
end
-- conveyors and ramps -----------------------------------------------------------------------------------
for _,s in {10,20,40} do
	add("standing jump on a conveyor (AssemblyLinearVelocity "..s.." along z)",function(L)
		PAR.clear(L) local fl=PAR.floor(L) fl.AssemblyLinearVelocity=V(0,0,s) PAR.place(L,TOP,-100,false)
		local z0,t,res,stand
		PAR.drive(L,function(f,root,hum)
			if f==20 then stand=root.AssemblyLinearVelocity.Z end
			if f==30 then hum.Jump=true z0=root.Position.Z elseif f==31 then hum.Jump=false end
			if f>36 and grounded(L) then t=f res=root.Position.Z-z0 return true end
		end,200)
		return string.format("standing speed on the belt %.2f, air drift %.2f studs over %s frames (belt speed x air time = %.2f)",stand or 0,res or 0,t and t-30 or "?",s*(t and (t-30)/60 or 0))
	end)
end
for _,a in {15,30,45} do
	add("ramp launch: run up a "..a.." deg ramp and off the top without jumping",function(L)
		local _,land=across(L,{ramp={a,true},low=-20,noJump=true})
		if not land or not land.at then return "did not leave the ramp" end
		return string.format("peak %.2f above the ramp top, landed %.2f past the top edge (floor 20 below)",land.peak,land.at.Z)
	end)
end
for _,a in {15,30,45} do add("longest running jump from an uphill "..a.." deg ramp to a platform level with its top",gapMax({ramp={a,true}},2,16)) end
for _,a in {20,40} do add("longest running jump from a downhill "..a.." deg ramp to a platform level with its edge",gapMax({ramp={a,false}},2,20)) end
-- balls, cylinders, trusses -----------------------------------------------------------------------------
add("standing still on top of a 4-stud Ball part",function(L)
	PAR.clear(L) PAR.part(L,V(4,4,4),V(0,TOP+2,0),{Shape=Enum.PartType.Ball}) PAR.place(L,TOP+4,0,false)
	local res
	PAR.drive(L,function(f,root) local p=PAR.pos(L)
		if p.Y<TOP+L.DOWN-6 then res=string.format("slid off after %d frames",f) return true end
		if f>=120 then res=string.format("stayed on top 2 s: feet %.2f vs ball top, drift %.2f",p.Y-L.DOWN-TOP-4,V(p.X,0,p.Z).Magnitude) return true end
	end,125)
	return res
end)
for _,shape in {"Ball","Cylinder"} do
	add("running jump onto a 6-stud "..(shape=="Ball" and "Ball" or "lying Cylinder").." part",function(L)
		PAR.clear(L) PAR.floor(L) PAR.part(L,V(shape=="Ball" and 6 or 30,6,6),V(0,TOP+3,0),{Shape=Enum.PartType[shape]})
		PAR.place(L,TOP,-12,false)
		local pf,res
		PAR.drive(L,function(f,root,hum) hum:Move(V(0,0,1)) local p=PAR.pos(L)
			if not pf and p.Z>=-4.5 then hum.Jump=true pf=f elseif pf then hum.Jump=false end
			if pf and f>=pf+100 then res=string.format("100 frames after the jump: feet %.2f above the floor at z %.2f, state %s",p.Y-L.DOWN-TOP,p.Z,hum:GetState().Name) return true end
		end,400)
		return res
	end)
end
add("TrussPart: jump off while climbing (forward held)",function(L)
	truss(L) PAR.place(L,TOP,-4,false)
	local pf,p0,v1,res
	PAR.drive(L,function(f,root,hum) hum:Move(V(0,0,1)) local p=PAR.pos(L)
		if not pf and p.Y-L.DOWN>TOP+8 then hum.Jump=true pf=f p0=p elseif pf then hum.Jump=false end
		if pf and f==pf+3 then v1=root.AssemblyLinearVelocity end
		if pf and f==pf+30 then res=string.format("jump at feet %.2f: velocity 3 frames later z %.1f y %.1f; 30 frames later moved z %.2f y %.2f, state %s",p0.Y-L.DOWN-TOP,v1.Z,v1.Y,p.Z-p0.Z,p.Y-p0.Y,hum:GetState().Name) return true end
	end,400)
	return res or "never climbed to 8"
end)
add("TrussPart: input sideways while climbing",function(L)
	truss(L) PAR.place(L,TOP,-4,false)
	local s0,p0,res
	PAR.drive(L,function(f,root,hum) local p=PAR.pos(L)
		if not s0 and p.Y-L.DOWN>TOP+6 then s0=f p0=p end
		hum:Move(s0 and V(1,0,0) or V(0,0,1))
		if s0 and f==s0+60 then res=string.format("1 s of sideways input: moved x %.2f, y %.2f, z %.2f, state %s",p.X-p0.X,p.Y-p0.Y,p.Z-p0.Z,hum:GetState().Name) return true end
	end,400)
	return res or "never climbed to 6"
end)
add("TrussPart: jump into it from the ground (forward held)",function(L)
	truss(L) PAR.place(L,TOP,1.3,false)
	local h30,res
	PAR.drive(L,function(f,root,hum) hum:Move(V(0,0,1)) local up=root.Position.Y-L.DOWN-TOP
		if f==3 then hum.Jump=true elseif f==4 then hum.Jump=false end
		if f==33 then h30=up end
		if f==63 then res=string.format("feet %.2f up after 0.5 s, %.2f after 1 s, state %s (climb alone is 8.29 studs/s)",h30,up,hum:GetState().Name) return true end
	end,70)
	return res
end)
-- limits for every JumpHeight --------------------------------------------------------------------------
for _,jh in {3,5,10,12,15} do add("longest running gap jump at JumpHeight "..jh,gapMax({jh=jh},2,26)) end
for _,jh in {3,5,10,12,15,20} do
	add("highest ledge climbed with a running jump at JumpHeight "..jh,function(L) return maxOf(0.5,jh*1.6+4,0.25,function(h) return climb(L,h,{jh=jh}) end) end)
end
add("highest ledge climbed sideways at JumpHeight 10",function(L) return maxOf(0.5,20,0.25,function(h) return climb(L,h,{jh=10,side=true}) end) end)
add("highest ledge climbed with a standing jump (touching the wall)",function(L) return maxOf(0.5,14,0.25,function(h) return climb(L,h,{stand=true}) end) end)
-- headhitters -------------------------------------------------------------------------------------------
for _,c in {6.5,7,8,9,10} do add("headhitter: longest gap with a ceiling "..c.." studs above the floor",gapMax({ceil=c},1,16)) end
add("headhitter sideways: longest gap with a ceiling 8 studs above the floor",gapMax({ceil=8,side=true},1,16))
-- drops and higher targets ------------------------------------------------------------------------------
for _,d in {5,10,20,40} do
	add("running jump off an edge down to a floor "..d.." studs lower",function(L)
		local _,land=across(L,{low=-d,maxF=600})
		if not land or not land.at then return "no landing" end
		return string.format("landed %.2f past the edge, peak %.2f above the start",land.at.Z,land.peak)
	end)
end
for _,dh in {3,5,7} do add("longest running jump up onto a platform "..dh.." studs higher",gapMax({dh=dh},1,14)) end
-- pushes, facings, analog input -------------------------------------------------------------------------
add("wall moved by CFrame at 20 studs/s pushing a standing bot",function(L)
	PAR.clear(L) PAR.floor(L) local w=box(L,-15,15,TOP,TOP+10,-3,-2) PAR.place(L,TOP,0,false)
	local z0,states=L.root.Position.Z,{}
	PAR.drive(L,function(f,root,hum) w.CFrame=w.CFrame+V(0,0,20/60)
		local s=hum:GetState().Name if states[#states]~=s then table.insert(states,s) end return f>=90 end,95)
	return string.format("wall moved 30.00; bot moved %.2f, final speed %.1f, states %s",L.root.Position.Z-z0,hs(L.root),table.concat(states,">"))
end)
add("longest running gap jump sideways (shift-lock style)",gapMax({side=true},5,16))
add("longest running gap jump diagonally (45 deg, gap measured straight across)",gapMax({move=V(1,0,1).Unit},4,16))
add("walk speed with Move(1,0,1) not normalised (diagonal input)",function(L) return string.format("speed %.2f studs/s",analog(L,V(1,0,1))) end)
for _,m in {0.25,0.5,0.75} do
	add("walk speed with a "..m.." analog input (half-pushed thumbstick)",function(L) local v=analog(L,V(0,0,m)) return string.format("speed %.2f studs/s (%.0f%% of 16)",v,v/0.16) end)
end
add("running jump with a 0.5 analog input",function(L) local r=PAR.runJump(L,{move=V(0,0,0.5)}) if not r then return "no jump" end
	return string.format("apex %.2f, air %d frames, travel %.2f",r[1],r[2],V(r[3].X,0,r[3].Z).Magnitude) end)
add("standing jump, forward pressed 1 frame after the jump",function(L) local r=PAR.runJump(L,{standFrames=31}) if not r then return "no jump" end
	return string.format("apex %.2f, air %d frames, travel %.2f",r[1],r[2],V(r[3].X,0,r[3].Z).Magnitude) end)
add("standing jump, forward pressed on the same frame as jump",function(L) local r=PAR.runJump(L,{standFrames=30}) if not r then return "no jump" end
	return string.format("apex %.2f, air %d frames, travel %.2f",r[1],r[2],V(r[3].X,0,r[3].Z).Magnitude) end)
add("running jump, input turned 90 deg at the apex",function(L)
	PAR.clear(L) PAR.floor(L) PAR.place(L,TOP,-60,false)
	local t0,p0,res
	PAR.drive(L,function(f,root,hum)
		hum:Move((t0 and f>=t0+16) and V(1,0,0) or V(0,0,1))
		if f==30 then hum.Jump=true elseif f==31 then hum.Jump=false end
		if not t0 and root.AssemblyLinearVelocity.Y>5 then t0=f p0=root.Position end
		if t0 and f>t0+5 and grounded(L) then res=root.Position-p0 res=string.format("landed %.2f forward and %.2f sideways after %d frames",res.Z,res.X,f-t0) return true end
	end,200)
	return res or "no landing"
end)
add("bunny hop: forward and jump held for 5 s",function(L)
	PAR.clear(L) PAR.floor(L) PAR.place(L,TOP,-120,false)
	local z0,jumps,inAir=L.root.Position.Z,0,false
	PAR.drive(L,function(f,root,hum) hum:Move(V(0,0,1)) hum.Jump=true
		if grounded(L) then inAir=false elseif not inAir then inAir=true jumps+=1 end
		return f>=300 end,305)
	L.hum.Jump=false
	return string.format("%d jumps, average speed %.2f studs/s (walking is 16)",jumps,(L.root.Position.Z-z0)/5)
end)
-- balance beams, stairs, thin floors, small gaps ------------------------------------------------------
for _,w in {0.25,0.5,1} do add("walking along a "..w.."-stud-wide beam",function(L) return beam(L,w,false) end) end
add("walking sideways along a 0.5-stud-wide beam",function(L) return beam(L,0.5,true) end)
add("stairs: 1-stud steps, 1 deep",function(L) return stairs(L,1,1) end)
add("stairs: 2-stud steps, 2 deep",function(L) return stairs(L,2,2) end)
add("stairs: 1-stud steps, 2 deep",function(L) return stairs(L,1,2) end)
add("stairs sideways: 1-stud steps, 1 deep",function(L) return stairs(L,1,1,true) end)
add("standing and walking on a 0.05-stud-thick floor",function(L)
	PAR.clear(L) PAR.part(L,V(30,0.05,300),V(0,TOP-0.025,0)) PAR.place(L,TOP,-100,false)
	local lo=99
	PAR.drive(L,function(f,root,hum) if f>60 then hum:Move(V(0,0,1)) end lo=math.min(lo,root.Position.Y-L.DOWN-TOP) return f>=180 or lo<-3 end,185)
	return lo<-3 and "FELL THROUGH" or string.format("held: lowest feet %.3f vs the floor top",lo)
end)
for _,g in {0.5,1,1.5,2,3} do add("walking over a "..g.."-stud gap without jumping",function(L) return walkGap(L,g,false) end) end
add("walking sideways over a 1.5-stud gap without jumping",function(L) return walkGap(L,1.5,true) end)
-- unanchored blocks -------------------------------------------------------------------------------------
for _,s in {2,4,8} do
	add("walking into an unanchored "..s.."-stud Plastic cube",function(L)
		PAR.clear(L) PAR.floor(L) local b=PAR.part(L,V(s,s,s),V(0,TOP+s/2,2+s/2),{Anchored=false})
		pcall(function() b:SetNetworkOwner(nil) end)
		PAR.place(L,TOP,0,false)
		local bz,z0,sp=b.Position.Z,nil,nil
		PAR.drive(L,function(f,root,hum) hum:Move(V(0,0,1)) if f==60 then z0=root.Position.Z end if f==180 then sp=(root.Position.Z-z0)/2 return true end end,185)
		return string.format("cube mass %.1f: pushed %.2f studs in 3 s, bot speed while pushing %.2f studs/s",b.AssemblyMass,b.Position.Z-bz,sp or 0)
	end)
end
-- Ice ---------------------------------------------------------------------------------------------------
add("running jump on Ice",function(L) local r=PAR.runJump(L,{floorProps={Material=Enum.Material.Ice}}) if not r then return "no jump" end
	return string.format("apex %.2f, air %d frames, travel %.2f",r[1],r[2],V(r[3].X,0,r[3].Z).Magnitude) end)
add("slide on Ice after a running jump, input released at landing",function(L)
	PAR.clear(L) PAR.floor(L,{Material=Enum.Material.Ice}) PAR.place(L,TOP,-120,false)
	local t0,landF,lz,res
	PAR.drive(L,function(f,root,hum)
		hum:Move(landF and Z or V(0,0,1))
		if f==30 then hum.Jump=true elseif f==31 then hum.Jump=false end
		if not t0 and root.AssemblyLinearVelocity.Y>5 then t0=f end
		if t0 and not landF and f>t0+5 and grounded(L) then landF=f lz=root.Position.Z end
		if landF and hs(root)<0.1 then res=string.format("slid %.2f studs in %d frames",root.Position.Z-lz,f-landF) return true end
	end,900)
	return res or "still sliding after 15 s"
end)
add("180 deg turn on Ice at full speed",function(L)
	PAR.clear(L) PAR.floor(L,{Material=Enum.Material.Ice}) PAR.place(L,TOP,-100,false)
	local t,res
	PAR.drive(L,function(f,root,hum)
		hum:Move(f<90 and V(0,0,1) or V(0,0,-1))
		if f==89 then t=root.AssemblyLinearVelocity.Z end
		if f>=90 and root.AssemblyLinearVelocity.Z<=-15 then res=string.format("from %.2f forward to -15 in %d frames",t,f-90) return true end
	end,600)
	return res or "never reached -15 in 8.5 s"
end)
-- water -------------------------------------------------------------------------------------------------
add("swimming up with jump held, from 14 studs deep",function(L)
	PAR.clear(L) water(L,true) task.wait(0.2) PAR.place(L,TOP-14,0,false)
	local vys,peak,tS={}, -99,nil
	PAR.drive(L,function(f,root,hum) hum.Jump=true
		if f>20 and f<=40 then table.insert(vys,root.AssemblyLinearVelocity.Y) end
		peak=math.max(peak,root.Position.Y-L.DOWN-TOP)
		if not tS and root.Position.Y>=TOP then tS=f end
		return f>=300 end,305)
	L.hum.Jump=false water(L,false)
	local s=0 for _,v in vys do s+=v end
	return string.format("swim-up speed %.2f studs/s, root reached the surface after %s frames, highest feet above the surface %.2f",s/math.max(#vys,1),tS or "never",peak)
end)
add("climbing out of water: highest ledge above the surface",function(L)
	water(L,true)
	local r=maxOf(0,10,0.5,function(h)
		PAR.clear(L) box(L,-15,15,TOP-20,TOP+h,6,12) task.wait(0.1) PAR.place(L,TOP-3,0,false)
		local ok=false
		PAR.drive(L,function(f,root,hum) hum:Move(V(0,0,1)) hum.Jump=true local p=PAR.pos(L)
			if p.Z>6.4 and p.Y>TOP+h+L.DOWN-0.6 and grounded(L) then ok=true return true end
			return f>=240 end,245)
		L.hum.Jump=false return ok
	end)
	water(L,false) return r
end)
-- R15 ---------------------------------------------------------------------------------------------------
add("R15 highest ledge climbed with a running jump",function(L) return maxOf(0.5,14,0.25,function(h) return climb(L,h,{}) end) end,"R15")
add("R15 walking along a 0.5-stud-wide beam",function(L) return beam(L,0.5,false) end,"R15")
add("R15 headhitter: longest gap with a ceiling 8 studs above the floor",gapMax({ceil=8},1,16),"R15")
add("R15 running jump off an edge down to a floor 10 studs lower",function(L)
	local _,land=across(L,{low=-10,maxF=600})
	if not land or not land.at then return "no landing" end
	return string.format("landed %.2f past the edge, peak %.2f above the start",land.at.Z,land.peak)
end,"R15")
add("R15 walking over a 1.5-stud gap without jumping",function(L) return walkGap(L,1.5,false) end,"R15")
return J
end
return "batch100b installed"

-- ======================================== FPS AND WATER (Server, after batch100b is installed) ========================================
-- Input only every m frames (m = 2 / 3 = 30 / 20 fps); a result counts only when it passes at EVERY input phase
-- (the run-up start is shifted by one frame of movement per phase), so the numbers are the reliable limits.
-- Run: return table.concat(_G.OKP.PAR.runAll(_G.OKP.batch100bFps(), {laneTimeout = 300, batchTimeout = 360, linger = 2}), "\n")
function _G.OKP.batch100bFps()
local P=_G.OKP local PAR=P.PAR local TOP=P.TOP local V=Vector3.new
local AIR=Enum.Material.Air
local function grounded(L) return L.hum.FloorMaterial~=AIR end
local function box(L,x0,x1,y0,y1,z0,z1) return PAR.part(L,V(x1-x0,y1-y0,z1-z0),V((x0+x1)/2,(y0+y1)/2,(z0+z1)/2)) end
local function across(L,o,m,ph)
	PAR.clear(L) box(L,-15,15,TOP-2,TOP,-150,0)
	if o.g then box(L,-15,15,TOP-20,TOP,o.g,o.g+40) end
	if o.ceil then box(L,-15,15,TOP+o.ceil,TOP+o.ceil+1,-40,(o.g or 0)+40) end
	PAR.place(L,TOP,-8-ph*(16/60/m),o.side)
	local pressed,res
	PAR.drive(L,function(f,root,hum) local p=PAR.pos(L)
		if f%m==0 then hum:Move(V(0,0,1))
			if not pressed and p.Z>=0 then hum.Jump=true pressed=f elseif pressed and f>=pressed+m then hum.Jump=false end end
		if p.Y<TOP+L.DOWN-6 then res=false return true end
		if pressed and grounded(L) and p.Z>o.g+0.3 and p.Y>TOP+L.DOWN-0.6 then res=true return true end
		if pressed and f>pressed+150 then res=false return true end
	end,400)
	return res==true
end
local function climb(L,h,side,m,ph)
	PAR.clear(L) PAR.floor(L) box(L,-15,15,TOP,TOP+h,6,40)
	PAR.place(L,TOP,-8-ph*(16/60/m),side)
	local pressed,res
	PAR.drive(L,function(f,root,hum) local p=PAR.pos(L)
		if f%m==0 then hum:Move(V(0,0,1))
			if not pressed and p.Z>=3 then hum.Jump=true pressed=f elseif pressed and f>=pressed+m then hum.Jump=false end end
		if p.Z>6.4 and p.Y>TOP+h+L.DOWN-0.6 and grounded(L) then res=true return true end
		if pressed and f>pressed+90 then res=false return true end
	end,300)
	return res==true
end
local function all(m,fn) for ph=0,m-1 do if not fn(ph) then return false end end return true end
local function maxOf(lo,hi,step,try)
	local log={}
	if not try(lo) then return "FAILS even at "..lo end
	if try(hi) then return "PASSES at the top "..hi end
	while hi-lo>step do local mm=math.floor((lo+hi)/2/step+0.5)*step if mm<=lo or mm>=hi then break end
		if try(mm) then lo=mm table.insert(log,mm.."+") else hi=mm table.insert(log,mm.."-") end end
	return string.format("max %s, first fail %s (tries %s)",lo,hi,table.concat(log," "))
end
local function water(L,on) workspace.Terrain:FillBlock(CFrame.new(PAR.v(L,V(0,TOP-10,0))),V(24,20,24),on and Enum.Material.Water or Enum.Material.Air) end
local J={}
local function add(n,fn,rig) table.insert(J,{n,fn,rig}) end
for _,m in {2,3} do local fps=60/m
	for _,side in {false,true} do local fc=side and "sideways" or "forward"
		add(fps.." fps input, "..fc..": longest gap reliable at every input phase",function(L) return maxOf(5,14,0.25,function(g) return all(m,function(ph) return across(L,{g=g,side=side},m,ph) end) end) end)
		add(fps.." fps input, "..fc..": highest ledge climbed at every input phase",function(L) return maxOf(0.5,14,0.25,function(h) return all(m,function(ph) return climb(L,h,side,m,ph) end) end) end)
	end
	add(fps.." fps input, forward: headhitter gap with a ceiling 8 above the floor",function(L) return maxOf(1,10,0.25,function(g) return all(m,function(ph) return across(L,{g=g,ceil=8},m,ph) end) end) end)
end
add("60 fps CONTROL sideways: highest ledge climbed (jump 3 from the wall)",function(L) return maxOf(0.5,14,0.25,function(h) return climb(L,h,true,1,0) end) end)
-- water: terrain water fills 4-stud voxels, so with the floor top at 51 the surface is at 52 (+1)
for _,h in {-3,-2,-1.5,-1,-0.5,0,0.5,1} do
	add("swimming (forward + jump held) to a ledge "..h.." vs start floor (water surface +1)",function(L)
		PAR.clear(L) water(L,true) box(L,-15,15,TOP-20,TOP+h,6,40) task.wait(0.2) PAR.place(L,TOP-3,0,false)
		local res
		PAR.drive(L,function(f,root,hum) hum:Move(V(0,0,1)) hum.Jump=true local p=PAR.pos(L)
			if p.Z>14 and grounded(L) then res=string.format("GOT OUT: standing on the ledge %d frames after the start, state %s",f,hum:GetState().Name) return true end
			if f>=300 then res=string.format("STUCK after 5 s at z %.2f, feet %.2f vs start floor, state %s",p.Z,p.Y-L.DOWN-TOP,hum:GetState().Name) return true end
		end,305)
		L.hum.Jump=false water(L,false) return res
	end)
end
return J
end
