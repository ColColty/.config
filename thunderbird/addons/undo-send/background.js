// Undo Send (10s)
//
// Thunderbird waits for every onBeforeSend listener before it sends. We keep that wait open for
// DELAY_S seconds: the compose window is minimised (Thunderbird locks it meanwhile) and a
// countdown shows on the toolbar button. If the user clicks the button (or presses Cmd+Shift+U)
// we answer {cancel: true} and bring the window back; otherwise we answer {} and Thunderbird
// sends the message through its normal path. Nothing is sent by this add-on itself.
//
// While the send is held, the window's autosave timer is paused, and when the countdown ends we
// wait for any draft save that is still uploading before letting the send go. Otherwise the send
// overlaps the save and Thunderbird leaves the newest draft behind (see experiment/).

const DELAY_S = 10;
const SAVE_WAIT_MS = 120000;

/** @type {Array<{tabId: number, windowId: number, deadline: number, resolve: Function, saving?: boolean}>} */
const pending = [];
let ticker = null;

async function refreshButton() {
  if (!pending.length) {
    clearInterval(ticker);
    ticker = null;
    await browser.browserAction.setBadgeText({ text: "" });
    await browser.browserAction.setTitle({ title: "Undo send" });
    await browser.browserAction.disable();
    return;
  }
  const latest = pending[pending.length - 1];
  const left = Math.max(0, Math.ceil((latest.deadline - Date.now()) / 1000));
  await browser.browserAction.enable();
  await browser.browserAction.setBadgeText({ text: latest.saving ? "…" : String(left) });
  await browser.browserAction.setTitle({
    title: (latest.saving ? "Waiting for the draft to finish saving, click to undo" : `Sending in ${left}s, click to undo`) +
      (pending.length > 1 ? ` (${pending.length} waiting)` : ""),
  });
}

function settle(entry, result) {
  const i = pending.indexOf(entry);
  if (i == -1) {
    return; // already settled
  }
  pending.splice(i, 1);
  clearTimeout(entry.timer);
  entry.resolve(result);
  refreshButton();
}

// Countdown over: let the send go once no draft save is running in that window.
async function release(entry) {
  if (!pending.includes(entry)) {
    return;
  }
  entry.saving = true;
  refreshButton();
  try {
    if (!(await browser.undoSend.waitForDraftSave(entry.tabId, SAVE_WAIT_MS))) {
      console.warn("Undo Send: draft save still running, sending anyway");
    }
  } catch (e) {
    console.error("Undo Send: could not check the draft save", e);
  }
  settle(entry, {});
}

async function undoLatest() {
  const entry = pending[pending.length - 1];
  if (!entry) {
    return;
  }
  settle(entry, { cancel: true });
  browser.undoSend.resumeAutosave(entry.tabId).catch((e) => console.error("Undo Send: could not restart autosave", e));
  try {
    await browser.windows.update(entry.windowId, { state: "normal", focused: true });
  } catch (e) {
    console.error("Undo Send: could not restore the compose window", e);
  }
}

browser.compose.onBeforeSend.addListener(async (tab) => {
  const result = new Promise((resolve) => {
    const entry = { tabId: tab.id, windowId: tab.windowId, deadline: Date.now() + DELAY_S * 1000, resolve };
    entry.timer = setTimeout(() => release(entry), DELAY_S * 1000);
    pending.push(entry);
  });

  try {
    await browser.undoSend.pauseAutosave(tab.id);
  } catch (e) {
    console.error("Undo Send: could not pause autosave", e);
  }

  if (!ticker) {
    ticker = setInterval(refreshButton, 500);
  }
  refreshButton();

  try {
    await browser.windows.update(tab.windowId, { state: "minimized" });
  } catch (e) {
    console.error("Undo Send: could not minimise the compose window", e);
  }
  return result;
});

// If the compose window disappears while waiting, stop waiting for it.
browser.windows.onRemoved.addListener((windowId) => {
  for (const entry of pending.filter((e) => e.windowId == windowId)) {
    settle(entry, { cancel: true });
  }
});

browser.browserAction.onClicked.addListener(undoLatest);
browser.commands.onCommand.addListener((name) => {
  if (name == "undo-send") {
    undoLatest();
  }
});

refreshButton();
