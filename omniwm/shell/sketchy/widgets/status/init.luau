-- Right-hand status pill, ported from sketchybar items/{calendar,airpods,wifi,battery,clock}.sh.
-- Left to right: AirPods (only while they are the default output), Wi-Fi,
-- battery, clock. Clicking the clock opens the calendar panel.

interval = 10

local look = require("../lib/look")
local actions = require("../lib/actions")
local battery = require("../lib/battery")
local wifi = require("../lib/wifi")
local calendar = require("../lib/calendar")

local WHITE = "#FFFFFFFF"
local PILL = "#1C1C1EFF"
local ORANGE = "#FF9F0AFF"
local RED = "#FF453AFF"
local HOVER = "#FFFFFF14"

local AIRPODS_MODES = { "Noise Cancellation", "Transparency", "Adaptive", "Off" }

-- Battery: on battery, time remaining (H:MM) next to the icon, plus the
-- percentage below 30 %; on AC, percentage until full. Orange < 30 %, red <= 15 %.
local function batteryModel(ctx)
    local pct = ctx.data.battery
    if not pct then
        return nil
    end
    local power = ctx.data.power or {}
    local onAC = ctx.data.charging == true or power.source == "ac"
    local symbol = if pct >= 80 then "battery.100percent"
        elseif pct >= 50 then "battery.75percent"
        elseif pct >= 30 then "battery.50percent"
        elseif pct >= 10 then "battery.25percent"
        else "battery.0percent"
    if onAC then
        symbol = "battery.100percent.bolt"
    end
    local color = WHITE
    local label = nil
    if not onAC then
        local parts = {}
        if pct < 30 then
            color = if pct <= 15 then RED else ORANGE
            parts[#parts + 1] = tostring(pct) .. "%"
        end
        if power.remaining and power.remaining > 0 then
            parts[#parts + 1] = string.format("%d:%02d", power.remaining // 60, power.remaining % 60)
        end
        label = if #parts > 0 then table.concat(parts, " · ") else nil
    elseif pct < 100 then
        label = tostring(pct) .. "%"
    end
    return { symbol = symbol, color = color, label = label }
end

-- Network: ~/.config/omniwm/net-status.sh publishes "ethernet" | "wifi" | "offline"
-- as the var "net" (ethernet wins even when Wi-Fi is also connected). If the var
-- is missing, fall back to the Wi-Fi feed plus a traffic heuristic.
local ETHERNET = { symbol = "rectangle.connected.to.line.below", color = WHITE }
local WIFI = { symbol = "wifi", color = WHITE }
local OFFLINE = { symbol = "wifi.slash", color = RED, label = "Offline" }

local function networkModel(ctx)
    local net = (ctx.data.vars or {}).net
    if net == "ethernet" then
        return ETHERNET
    elseif net == "wifi" then
        return WIFI
    elseif net == "offline" then
        return OFFLINE
    end
    local w = ctx.data.wifi
    if w and w.connected then
        return WIFI
    end
    local traffic = ctx.data.network
    if traffic and (traffic.down > 0 or traffic.up > 0) then
        return ETHERNET
    end
    return OFFLINE
end

local function airpodsActive(ctx): boolean
    for _, out in ipairs(ctx.data.outputs or {}) do
        if out.default and string.find(string.lower(out.name), "airpods", 1, true) then
            return true
        end
    end
    return false
end

local function cell(key: string, panel: string?, children)
    local props = { key = key, h = 22, gap = 4, radius = 6, animate = "smooth",
        ui.box{ w = 4, h = 1 } }
    for _, child in ipairs(children) do
        props[#props + 1] = child
    end
    props[#props + 1] = ui.box{ w = 4, h = 1 }
    if panel then
        props.hover = HOVER
        props.popout = true
        props.onClick = function(ctx)
            ctx.state.panel = panel
        end
    end
    return ui.row(props)
end

local function glyph(name: string, color: string, size: number?)
    return ui.symbol{ name = name, size = size or 13, weight = "regular", color = color }
end

local function label(text: string, color: string, weight: string?)
    return ui.text{ text = text, size = 11.5, weight = weight or "medium", color = color }
end

function render(ctx)
    local _ = ctx.data.seconds -- re-render on the interval tick so the clock stays current
    local items = { key = "status", h = 26, gap = 0, radius = 8, fill = PILL, animate = "smooth", ui.box{ w = 2, h = 1 } }

    if airpodsActive(ctx) then
        items[#items + 1] = cell("airpods", "airpods", { glyph("airpods", WHITE) })
    end

    local net = networkModel(ctx)
    local netChildren = { glyph(net.symbol, net.color, 16) }
    if net.label then
        netChildren[2] = label(net.label, net.color)
    end
    items[#items + 1] = cell("wifi", "wifi", netChildren)

    local batt = batteryModel(ctx)
    if batt then
        local battChildren = { glyph(batt.symbol, batt.color, 19) }
        if batt.label then
            battChildren[2] = label(batt.label, batt.color)
        end
        items[#items + 1] = cell("battery", "battery", battChildren)
    end

    items[#items + 1] = cell("clock", "calendar", { ui.text{ text = os.date("%H:%M"), size = 12.5,
        weight = "semibold", color = WHITE, reserve = "00:00" } })
    items[#items + 1] = ui.box{ w = 2, h = 1 }
    return ui.row(items)
end

local function airpodsPopout(ctx)
    local width = look.width
    local rows = { w = width, gap = 2, center = false }
    for _, mode in ipairs(AIRPODS_MODES) do
        -- Runs the Shortcut "AirPods <Mode>" (create it in Shortcuts.app with the
        -- "Set Noise Control Mode" action).
        local url = "shortcuts://run-shortcut?name=" .. string.gsub("AirPods " .. mode, " ", "%%20")
        rows[#rows + 1] = ui.row{ w = width, gap = 8, pad = 6, radius = 8, hover = look.hover,
            onClick = function()
                omniwm.open(url)
                ui.popout(ctx)
            end,
            look.text{ text = mode, size = 13 } }
    end
    rows[#rows + 1] = actions.row("gearshape", "Bluetooth Settings…", "bluetooth settings", width)
    return look.panel(ctx, { w = width + 28, look.heading("AirPods", width), ui.column(rows) })
end

function popout(ctx)
    local panel = ctx.state.panel
    if panel == "battery" then
        return battery.popout(ctx)
    elseif panel == "wifi" then
        return wifi.popout(ctx)
    elseif panel == "airpods" then
        return airpodsPopout(ctx)
    end
    return calendar.popout(ctx)
end
