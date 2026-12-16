return {
    profile = "sketchy",
    profiles = {
        default = {
            center = {},
            leading = {
                "workspaces",
            },
            theme = "gruvbox",
            trailing = {
                "system-stats",
                "media",
                "wifi",
                "battery-details",
                "clock",
            },
            widgets = {
                ["active-window"] = {
                    display = "icon_only",
                    maxWidth = 220.0,
                },
            },
            workspaceBar = {
                position = "overlappingMenuBar",
            },
        },
    },
}
