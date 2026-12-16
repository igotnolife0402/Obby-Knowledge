--[[
studio/split_screen_client.lua: split-screen viewer for parallel physics test lanes
===================================================================================

What it does
  While PAR.runAll (studio/physics_100.lua) runs many bots at once, this Client script shows a grid of
  live views (3 x 2 by default), one per running lane, so every test can be watched at the same time:
    - each tile is a ViewportFrame with its own WorldModel and Camera;
    - the tile clones its lane (bot + test parts) once and copies every part's CFrame each rendered frame,
      so the view is live; when the lane's parts change (a sweep clears and rebuilds them) it re-clones;
    - the tile title is the lane's "Label" attribute (the test name in proper terminology, set by runAll);
    - the bottom line shows live data: horizontal speed, vertical speed, height above the start floor;
    - when a lane finishes (its folder is destroyed) the tile takes the next lane still running.
  The title bar (top), live panel and result log (bottom right) from ReplicatedStorage OKTestLabel / OKLive /
  OKLog are kept, and the main camera shows an overview of all lanes (ReplicatedStorage.OKCamAt).

Limits
  - Terrain (water) is not drawn inside ViewportFrames; swim tests show the bot only.
  - With more lanes than tiles, tiles rotate: a tile that has shown one lane for SWAP seconds moves on to the next
    running lane nobody is showing (round robin), so every bot of a 100-lane batch gets seen.

How to run
  Studio Play, execute_luau on the Client datamodel with this whole file, after the server KIT is installed.
  Change COLS / ROWS for more or fewer tiles (3 x 2 stays smooth; 4 x 3 works on a fast PC).
]]

local COLS, ROWS = 4, 3
local SWAP = 8 -- seconds a tile stays on one lane while other lanes wait to be shown
local TOP = 51 -- start floor top used by every lane

local RS = game:GetService("RunService")
local Rep = game:GetService("ReplicatedStorage")
local lp = game.Players.LocalPlayer

local gui = lp.PlayerGui:FindFirstChild("OKLabel") or Instance.new("ScreenGui")
gui.Name = "OKLabel"; gui.ResetOnSpawn = false; gui.IgnoreGuiInset = true; gui.Parent = lp.PlayerGui
gui:ClearAllChildren()

local function label(name, parent)
	local l = Instance.new("TextLabel")
	l.Name = name; l.BackgroundColor3 = Color3.new(0, 0, 0); l.BackgroundTransparency = 0.35
	l.TextColor3 = Color3.new(1, 1, 1); l.Parent = parent
	return l
end

-- title bar
local title = label("T", gui)
title.Size = UDim2.new(1, 0, 0, 60); title.Font = Enum.Font.GothamBold; title.TextScaled = true

-- live panel and result log, bottom right
local live = label("Live", gui)
live.AnchorPoint = Vector2.new(1, 1); live.Position = UDim2.new(1, -10, 1, -10); live.Size = UDim2.new(0, 560, 0, 90)
live.Font = Enum.Font.Code; live.TextSize = 15; live.TextWrapped = true; live.TextColor3 = Color3.fromRGB(120, 255, 140)
live.TextXAlignment = Enum.TextXAlignment.Left; live.TextYAlignment = Enum.TextYAlignment.Top
local log = label("Log", gui)
log.AnchorPoint = Vector2.new(1, 1); log.Position = UDim2.new(1, -10, 1, -110); log.Size = UDim2.new(0, 560, 1, -190)
log.Font = Enum.Font.Code; log.TextSize = 14; log.TextWrapped = true
log.TextXAlignment = Enum.TextXAlignment.Left; log.TextYAlignment = Enum.TextYAlignment.Bottom

-- tile grid, left of the log
local grid = Instance.new("Frame")
grid.Name = "Grid"; grid.BackgroundTransparency = 1; grid.Parent = gui
grid.Position = UDim2.new(0, 8, 0, 68); grid.Size = UDim2.new(1, -590, 1, -76)

local tiles = {}
for i = 1, COLS * ROWS do
	local vf = Instance.new("ViewportFrame")
	vf.Size = UDim2.new(1 / COLS, -6, 1 / ROWS, -6)
	vf.Position = UDim2.new(((i - 1) % COLS) / COLS, 0, math.floor((i - 1) / COLS) / ROWS, 0)
	vf.BackgroundColor3 = Color3.fromRGB(150, 190, 230)
	vf.Ambient = Color3.fromRGB(190, 190, 190); vf.LightColor = Color3.new(1, 1, 1); vf.LightDirection = Vector3.new(-1, -2, -1)
	vf.Parent = grid
	local wm = Instance.new("WorldModel"); wm.Parent = vf
	local cam = Instance.new("Camera"); cam.FieldOfView = 60; cam.Parent = vf; vf.CurrentCamera = cam
	local t = label("Name", vf); t.Size = UDim2.new(1, 0, 0, 24); t.Font = Enum.Font.GothamBold; t.TextScaled = true; t.Text = "waiting for a lane"
	local s = label("Data", vf); s.Size = UDim2.new(1, 0, 0, 20); s.Position = UDim2.new(0, 0, 1, -20)
	s.Font = Enum.Font.Code; s.TextScaled = true; s.TextColor3 = Color3.fromRGB(120, 255, 140); s.Text = ""
	tiles[i] = { vf = vf, wm = wm, cam = cam, t = t, s = s }
end

local function laneNumber(f) return tonumber(string.match(f.Name, "%d+")) or 0 end

-- clone a lane into a tile and remember which clone part follows which source part
local function build(tile, lane)
	tile.wm:ClearAllChildren()
	tile.lane, tile.map, tile.root = lane, {}, nil
	local src = {}
	for _, d in lane:GetDescendants() do
		d.Archivable = true
		if d:IsA("BasePart") then table.insert(src, d); d:SetAttribute("OKTile", #src) end
	end
	tile.count = #lane:GetDescendants()
	lane.Archivable = true
	local copy = lane:Clone()
	for _, d in copy:GetDescendants() do
		if d:IsA("LuaSourceContainer") or d:IsA("Humanoid") then
			d:Destroy()
		elseif d:IsA("BasePart") then
			d.Anchored = true
			local n = d:GetAttribute("OKTile")
			if n and src[n] then table.insert(tile.map, { src[n], d }) end
		end
	end
	copy.Parent = tile.wm
	local npc = lane:FindFirstChildWhichIsA("Model")
	tile.root = npc and npc:FindFirstChild("HumanoidRootPart")
	tile.t.Text = lane:GetAttribute("Label") or lane.Name
end

local onTile = {} -- lane folder -> tile showing it
local ptr = 0
local function pick(lanes)
	local n = #lanes
	for k = 1, n do
		local f = lanes[(ptr + k - 1) % n + 1]
		if not onTile[f] and f:FindFirstChildWhichIsA("Model") then ptr = (ptr + k) % n; return f end
	end
end
pcall(function() RS:UnbindFromRenderStep("OKCam") end)
RS:BindToRenderStep("OKCam", Enum.RenderPriority.Camera.Value + 1, function()
	local a, b, c = Rep:FindFirstChild("OKTestLabel"), Rep:FindFirstChild("OKLive"), Rep:FindFirstChild("OKLog")
	if a then title.Text = a.Value end
	if b then live.Text = b.Value end
	if c then log.Text = c.Value end

	local cam = workspace.CurrentCamera
	local at = Rep:FindFirstChild("OKCamAt")
	if at and at.Value.Magnitude > 0 then
		cam.CameraType = Enum.CameraType.Scriptable
		cam.CFrame = CFrame.lookAt(at.Value + Vector3.new(-200, 140, -260), at.Value)
	end

	local par = workspace:FindFirstChild("OKPar")
	local lanes = {}
	if par then
		for _, f in par:GetChildren() do table.insert(lanes, f) end
		table.sort(lanes, function(x, y) return laneNumber(x) < laneNumber(y) end)
	end

	for _, tile in tiles do
		-- lane finished: free the tile
		if tile.lane and not tile.lane.Parent then
			onTile[tile.lane] = nil; tile.lane = nil; tile.wm:ClearAllChildren()
			tile.t.Text = "waiting for a lane"; tile.s.Text = ""
		end
		-- empty tile, or shown long enough while other lanes wait: take the next running lane (round robin)
		if not tile.lane or os.clock() - (tile.since or 0) > SWAP then
			local f = pick(lanes)
			if f then
				if tile.lane then onTile[tile.lane] = nil end
				onTile[f] = tile; build(tile, f); tile.since = os.clock()
			end
		end
		if tile.lane then
			-- parts were cleared or added (a sweep step): clone again
			if #tile.lane:GetDescendants() ~= tile.count then build(tile, tile.lane) end
			for _, pair in tile.map do
				if pair[1].Parent then pair[2].CFrame = pair[1].CFrame end
			end
			local r = tile.root
			if r and r.Parent then
				local p, v = r.Position, r.AssemblyLinearVelocity
				tile.cam.CFrame = CFrame.lookAt(p + Vector3.new(-16, 7, -12), p)
				tile.s.Text = string.format("speed %.1f  vy %.1f  height %.2f", Vector3.new(v.X, 0, v.Z).Magnitude, v.Y, p.Y - TOP - 3)
			end
		end
	end
end)
return "split screen on: " .. COLS * ROWS .. " tiles"
