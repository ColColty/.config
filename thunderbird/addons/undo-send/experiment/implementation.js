"use strict";

// Why this exists: Thunderbird reuses one send object per compose window. If a send starts while
// a draft save is still uploading (Gmail can take 30s+), the send takes that object over, the
// save never records the new draft's id, and the draft is left behind after the message is sent.
// Thunderbird's autosave also keeps running while an onBeforeSend listener holds the send.
// So during the undo countdown we stop the autosave timer, and before letting the send go we wait
// for any draft save that is still running.

var { ExtensionCommon } = ChromeUtils.importESModule("resource://gre/modules/ExtensionCommon.sys.mjs");
var { ExtensionUtils } = ChromeUtils.importESModule("resource://gre/modules/ExtensionUtils.sys.mjs");

this.undoSend = class extends ExtensionCommon.ExtensionAPI {
  getAPI(context) {
    const composeWindow = (tabId) => {
      const win = context.extension.tabManager.get(tabId).nativeTab;
      if (!win || win.closed || !("gSaveOperationInProgress" in win)) {
        throw new ExtensionUtils.ExtensionError(`No compose window for tab ${tabId}`);
      }
      return win;
    };
    return {
      undoSend: {
        async pauseAutosave(tabId) {
          const win = composeWindow(tabId);
          if (win.gAutoSaveTimeout) {
            win.clearTimeout(win.gAutoSaveTimeout);
            win.gAutoSaveTimeout = null;
          }
        },
        async resumeAutosave(tabId) {
          const win = composeWindow(tabId);
          if (win.gAutoSaveInterval && !win.gAutoSaveTimeout) {
            win.gAutoSaveTimeout = win.setTimeout(win.AutoSave, win.gAutoSaveInterval);
          }
        },
        async waitForDraftSave(tabId, timeoutMs) {
          const win = composeWindow(tabId);
          const start = Date.now();
          while (!win.closed && win.gSaveOperationInProgress) {
            if (Date.now() - start > timeoutMs) {
              return false;
            }
            await new Promise((resolve) => win.setTimeout(resolve, 200));
          }
          return true;
        },
      },
    };
  }
};
