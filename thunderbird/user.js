// Thunderbird prefs for this setup. Read at every startup; install.sh copies it into the profile.

// Load chrome/userChrome.css and chrome/userContent.css (without this the theme is ignored).
user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true);

// Blank reading pane instead of Thunderbird's start page when no message is open.
user_pref("mailnews.start_page.enabled", false);

// Message list shows sender names only ("Jane Doe", not "Jane Doe <jane@example.com>").
user_pref("mail.addressDisplayFormat", 2);
