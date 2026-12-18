// Starts the privileged part (folder, tags, row buttons) and wakes snoozed emails every minute.
browser.triage.start().catch(e => console.error("Triage: start failed", e));

browser.alarms.create("triage-wake", { periodInMinutes: 1 });
browser.alarms.onAlarm.addListener(alarm => {
  if (alarm.name == "triage-wake") {
    browser.triage.wakeDue().catch(e => console.error("Triage: wake failed", e));
  }
});
// Catch up right away on anything that came due while Thunderbird was closed.
browser.triage.wakeDue().catch(e => console.error("Triage: wake failed", e));
