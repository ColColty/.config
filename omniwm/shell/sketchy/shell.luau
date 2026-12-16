-- Port of ~/.config/sketchybar: black full-width bar, workspace numbers on the
-- left, one status pill (AirPods, Wi-Fi, battery, clock) and the Control Center button on the right.
-- Activate: omniwmctl shell profile sketchy   Revert: omniwmctl shell profile default
-- (Luau port of shell.toml for OmniWM 0.9.5, 2026-12-16.)

return {
    theme = "sketchy",
    leading = { "spaces" },
    center = {},
    trailing = { "status", "control-center" },
    hiddenBarWidget = "hidden-bar",
    systemStatsWidget = "system-stats",
    workspaceBar = {
        position = "overlappingMenuBar",
        height = 38,
        fullWidth = true,
        fullWidthNotchMode = "splitAroundNotch",
        reserveLayoutSpace = false, -- [gaps.outer] top = 38 in settings already leaves room
        solidBlackBackground = true,
        transparentBackground = false,
        backgroundOpacity = 0,
        showItemBackgrounds = false,
        showAccentHighlights = false,
        showLabels = true,
        systemStatsButton = false,
        xOffset = 0,
        yOffset = 0,
    },
}
