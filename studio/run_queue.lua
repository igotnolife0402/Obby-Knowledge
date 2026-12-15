--[[
  Solve every practice stage with the bot and send the results to the local inbox server.

  Runs as a Script on the Play-mode server (see studio/README.md), next to a ModuleScript
  named ObbyKnowledgeBench whose source is bot_bench.lua. It needs HttpService.HttpEnabled for this
  play session only; studio/README.md sets it at runtime so the place file is not changed.

  The inbox server (practice/inbox_server.py) serves:
    GET  /file/<name>          this folder's files (used to load the scripts)
    GET  /queue                [{rig, json}] built by practice/import_studio.py --queue
    POST /result/<id>__<rig>   one solved stage, saved to the inbox folder
]]
local HttpService = game:GetService("HttpService")
local BASE = "http://127.0.0.1:8765"

local AB = require(game:GetService("ServerScriptService"):WaitForChild("ObbyKnowledgeBench"))
local queue = HttpService:JSONDecode(HttpService:GetAsync(BASE .. "/queue"))

for i, item in queue do
	local stage = HttpService:JSONDecode(item.json)
	local ok, res = pcall(AB.solveStage, stage, item.rig, { seed = i, n = 100, rounds = 4 })
	local out = { id = stage.id, split = stage.split, rig = item.rig, ok = ok, result = ok and res or tostring(res) }
	pcall(function()
		HttpService:PostAsync(BASE .. "/result/" .. stage.id .. "__" .. item.rig, HttpService:JSONEncode(out))
	end)
	workspace:SetAttribute("ObbyKnowledgeProgress", i .. "/" .. #queue)
	task.wait(0.2)
end
workspace:SetAttribute("ObbyKnowledgeProgress", "done")
