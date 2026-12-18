// Thunderbird prefs for this setup. Read at every startup; install.sh copies it into the profile.

// Load chrome/userChrome.css and chrome/userContent.css (without this the theme is ignored).
user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true);

// Blank reading pane instead of Thunderbird's start page when no message is open.
user_pref("mailnews.start_page.enabled", false);

// Message list shows sender names only ("Jane Doe", not "Jane Doe <jane@example.com>").
user_pref("mail.addressDisplayFormat", 2);

// Send in the background: no "Sending message" popup; progress shows in the main window.
user_pref("mailnews.show_send_progress", false);
user_pref("mailnews.sendInBackground", true);

// No calendar reminder popups, sounds or "missed reminders" catch-up.
user_pref("calendar.alarms.show", false);
user_pref("calendar.alarms.showmissed", false);
user_pref("calendar.alarms.playsound", false);

// Spell-check against several languages at once (install the dictionaries from the add-ons site).
user_pref("spellchecker.dictionary", "fr,en-US,es-ES,ca");
