-- Workspace numbers, ported from sketchybar items/omniwm.sh + plugins/omniwm.sh.
-- Focused: white pill with a black number. Visible or occupied: grey number.
-- Empty: hidden. Click switches workspace.

local WHITE = "#FFFFFFFF"
local BLACK = "#000000FF"
local PILL = "#1C1C1EFF"
local DIM = "#D1D1D6FF"
local HOVER = "#FFFFFF14"

local function liveSet(ctx)
    local set = {}
    for _, ws in ipairs(ctx.data.workspaces or {}) do
        if ws.visible or ws.windows > 0 then
            set[ws.id] = true
            set[ws.name] = true
        end
    end
    return set
end

local function chip(ws)
    local focused = ws.focused
    return ui.row{ key = ws.id, h = 20, radius = 6, fill = if focused then WHITE else nil,
        hover = if focused then nil else HOVER, animate = "smooth",
        onClick = "switch-workspace " .. ws.id, help = "Focus workspace " .. ws.name,
        ui.box{ w = 8, h = 1 },
        ui.text{ text = ws.name, size = 12.5, weight = "bold", color = if focused then BLACK else DIM,
            reserve = "0" },
        ui.box{ w = 8, h = 1 } }
end

function render(ctx)
    local bar = ctx.data.bar
    local live = liveSet(ctx)
    local row = { key = "spaces", h = 26, gap = 2, radius = 8, fill = PILL, animate = "smooth",
        ui.box{ w = 1, h = 1 } }
    for _, ws in ipairs(bar.workspaces) do
        if ws.focused or #ws.windows > 0 or live[ws.id] or live[ws.name] then
            row[#row + 1] = chip(ws)
        end
    end
    row[#row + 1] = ui.box{ w = 1, h = 1 }
    return ui.row(row)
end
