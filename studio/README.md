# Studio bot: measuring, solving and recording in Roblox Studio

These scripts drive bot characters in a real Roblox Studio play session. They measure movement limits (`data/measured.json`), solve every practice stage (`practice/stages`) and record each attempt frame by frame (`practice/runs`). Everything happens in Play mode, far away from the place's own content (X ≥ 20000, Y = 1000), and nothing is saved to the place.

| File | What it does |
|---|---|
| `bot_bench.lua` | ModuleScript. Builds stages, spawns server-owned NPC rigs (R6 and R15 from a default HumanoidDescription, set to the StarterPlayer defaults), drives them with `Humanoid:Move` and `Humanoid.Jump` once per Heartbeat, records frames, and searches for controller settings that clear a stage (`solveStage`). |
| `run_queue.lua` | Script. Downloads the queue of stages from the local inbox server, solves each one for each rig and posts the results back. |
| `measure.lua` | Module returning measurement helpers: jump rise and air time, acceleration, the latest jump past an edge, the highest ledge you can climb, long-jump success by gap, and the thickest wrap or largest stickout the bot can clear. |

## The bot's controller

Stage coordinates: forward is +z, the start platform's front edge is z = 0. A heading angle `a` moves the character in direction (sin a, 0, cos a), so 0 is straight forward and π/2 is to the right.

| Setting | Meaning |
|---|---|
| `dx` | sideways start offset |
| `off` | jump when the root's forward position reaches this (negative = before the edge) |
| `a0` | heading while running up |
| `a1` for `t1` s, `a2` for `t2` s, then `a3` | headings while in the air |
| `jump = false` | never jump (walking stages) |

This is enough for straight jumps, corners, wraparounds and stickouts. It does not shift-lock, flick the camera, wallhop or use any glitch, so the bot's limits are a floor for what players can do.

## Running a session

1. Open any place in Studio (an empty baseplate is best). Start **Play**.
2. Start the inbox server on your PC (Studio cannot write files; it posts results to this server instead):

   ```
   python -I practice/import_studio.py --queue practice/queue.json
   python -I practice/inbox_server.py practice/inbox practice/queue.json studio
   ```

3. On the **Server** data model (Studio command bar in server view, or an MCP `execute_luau` call), run:

   ```lua
   game:GetService("HttpService").HttpEnabled = true -- this play session only
   local SSS = game:GetService("ServerScriptService")
   local fetch = Instance.new("Script")
   fetch.Source = [[local H = game:GetService("HttpService")
   for _, n in {"bot_bench.lua", "run_queue.lua"} do
     local v = Instance.new("StringValue") v.Name = n
     v.Value = H:GetAsync("http://127.0.0.1:8765/file/" .. n)
     v.Parent = game:GetService("ServerStorage")
   end]]
   fetch.Parent = SSS
   task.wait(3)
   local SS = game:GetService("ServerStorage")
   local m = Instance.new("ModuleScript") m.Name = "ObbyKnowledgeBench"
   m.Source = SS["bot_bench.lua"].Value m.Parent = SSS
   local q = Instance.new("Script") q.Name = "ObbyKnowledgeQueue"
   q.Source = SS["run_queue.lua"].Value q.Parent = SSS
   ```

   Setting `Source` needs plugin-level access, which the command bar and the Studio MCP have. A normal game script cannot do it. `loadstring` is not used because `LoadStringEnabled` cannot be set from a script.
4. Watch `workspace:GetAttribute("ObbyKnowledgeProgress")`. When it says `done`, stop Play and import the results:

   ```
   python -I practice/import_studio.py practice/inbox
   python -I practice/evaluate.py --fit-sim
   python -I scripts/build.py
   ```

`practice/inbox` and `practice/queue.json` are scratch files; they are not part of the dataset.

## Notes and limits

- NPCs are server-owned (`SetNetworkOwner(nil)`), so there is no network lag. A player's character is simulated on their own device, so real play adds latency, frame-rate differences and camera-relative controls.
- Inputs change once per Heartbeat (about 60 per second) while physics runs at 240 Hz, so take-off timing is quantised to about 0.27 studs of travel at 16 studs/s. This adds noise near the limits. That is why `data/measured.json` gives success rates rather than one exact limit.
- A stage counts as cleared once the character stands on the goal part. Touching a kill part, falling 25 studs below the spawn or running out of time counts as a failure.
