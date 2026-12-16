-- Monochrome palette from sketchybar/colors.sh. Same values in light and dark:
-- the Sketchybar bar was always black. (Luau port of sketchy.toml, 2026-12-16.)

local palette = {
    background = "#000000",
    surface = "#1C1C1E",
    elevatedSurface = "#2C2C2E",
    foreground = "#FFFFFF",
    secondaryForeground = "#D1D1D6",
    mutedForeground = "#8E8E93",
    border = "#3A3A3C",
    accent = "#FFFFFF",
    accentForeground = "#000000",
    success = "#FFFFFF",
    warning = "#FF9F0A",
    error = "#FF453A",
}

return {
    light = table.clone(palette),
    dark = table.clone(palette),
}
