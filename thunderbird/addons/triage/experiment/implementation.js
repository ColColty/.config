/* Triage (To Handle): privileged part.
 *
 * - Tags: triage_settled, triage_snoozed, triage_working, triage_woke (normal Thunderbird tags,
 *   stored as IMAP keywords, so they survive restarts and sync to the server).
 * - Folder "To Handle" (Local Folders, saved search over the unified inbox's folders):
 *   every email that is neither settled nor snoozed. Searches the local copies only (no online
 *   search: that is what used to hang the unified inbox).
 * - Hover buttons on each message-list row: Settle (S), Remind me / snooze (R), Working on it (W).
 * - Snooze wake times live in <profile>/triage-snoozes.json; wakeDue() swaps "snoozed" for "woke".
 */
"use strict";

var { ExtensionCommon } = ChromeUtils.importESModule("resource://gre/modules/ExtensionCommon.sys.mjs");
var { MailServices } = ChromeUtils.importESModule("resource:///modules/MailServices.sys.mjs");
var { VirtualFolderHelper } = ChromeUtils.importESModule("resource:///modules/VirtualFolderWrapper.sys.mjs");
var { setInterval, clearInterval } = ChromeUtils.importESModule("resource://gre/modules/Timer.sys.mjs");

const KW = {
  settled: "triage_settled",
  snoozed: "triage_snoozed",
  working: "triage_working",
  woke: "triage_woke",
};
const TAGS = [
  [KW.settled, "Settled", "#8e8e93"],
  [KW.snoozed, "Snoozed", "#8e7cf0"],
  [KW.working, "Working on it", "#ff9f0a"],
  [KW.woke, "Back from snooze", "#30b0c7"],
];
const FOLDER_NAME = "To Handle";
const SMART_INBOX = "mailbox://nobody@smart%20mailboxes/Inbox";
const TERMS = `AND (tag,doesn't contain,${KW.settled}) AND (tag,doesn't contain,${KW.snoozed})`;
const snoozeFile = () => PathUtils.join(PathUtils.profileDir, "triage-snoozes.json");

const ICON = {
  settle: `<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'><path d='M3 8.5l3.2 3L13 4.5' fill='none' stroke='black' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'/></svg>`,
  snooze: `<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'><circle cx='8' cy='9' r='5.2' fill='none' stroke='black' stroke-width='1.5'/><path d='M8 6.3V9l1.8 1.3M2.5 3.2 4.3 1.8M13.5 3.2l-1.8-1.4' fill='none' stroke='black' stroke-width='1.5' stroke-linecap='round'/></svg>`,
  working: `<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'><path d='M9.2 1.5 3.5 9h4l-1 5.5L12.5 7h-4z' fill='black'/></svg>`,
};
const svgUrl = svg => `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;

const STYLE = `
#threadTree .card-container .triage-actions { display: none; }
#threadTree tr.card-layout:not([data-properties~="dummy"]):hover .card-container .triage-actions {
  display: flex;
  position: absolute;
  inset-inline-end: 10px;
  inset-block-start: 50%;
  transform: translateY(-50%);
  gap: 2px;
  padding: 3px;
  border-radius: 999px;
  background: var(--g-hover-row, Canvas);
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.35);
  z-index: 5;
}
#threadTree .triage-actions button {
  appearance: none !important;
  inline-size: 28px !important;
  block-size: 28px !important;
  min-inline-size: 0 !important;
  margin: 0 !important;
  padding: 0 !important;
  border: none !important;
  border-radius: 50% !important;
  background: transparent !important;
  display: grid !important;
  place-items: center !important;
  cursor: pointer !important;
}
#threadTree .triage-actions button:hover { background: color-mix(in srgb, currentColor 16%, transparent) !important; }
#threadTree .triage-actions button::before {
  content: "" !important;
  inline-size: 16px !important;
  block-size: 16px !important;
  background: currentColor !important;
  mask: var(--triage-icon) center / contain no-repeat !important;
}
#threadTree .triage-actions .triage-settle { color: #34c759 !important; --triage-icon: ${svgUrl(ICON.settle)}; }
#threadTree .triage-actions .triage-snooze { color: #8e7cf0 !important; --triage-icon: ${svgUrl(ICON.snooze)}; }
#threadTree .triage-actions .triage-working { color: #ff9f0a !important; --triage-icon: ${svgUrl(ICON.working)}; }
#threadTree tr:has(thread-card-tags[tags~="${KW.working}"]) .triage-actions .triage-working {
  background: color-mix(in srgb, #ff9f0a 25%, transparent) !important;
}

/* Row states: a pill before the date, and a coloured bar on the left edge */
#threadTree tr.card-layout:is(:has(thread-card-tags[tags~="${KW.working}"]), :has(thread-card-tags[tags~="${KW.woke}"])) .date::before {
  display: inline-block;
  margin-inline-end: 6px;
  padding: 0 7px;
  border-radius: 999px;
  font-size: 0.75rem;
  font-weight: 600;
  line-height: 1.5;
}
#threadTree tr.card-layout:has(thread-card-tags[tags~="${KW.woke}"]) .date::before {
  content: "Back from snooze";
  color: #30b0c7;
  background: color-mix(in srgb, #30b0c7 18%, transparent);
}
#threadTree tr.card-layout:has(thread-card-tags[tags~="${KW.working}"]) .date::before {
  content: "Working on it";
  color: #ff9f0a;
  background: color-mix(in srgb, #ff9f0a 18%, transparent);
}
/* specific enough to beat the theme's unread bar: the state matters more than "unread" here */
#threadTree[rows="thread-card"] tr.card-layout.card-layout.card-layout:has(thread-card-tags[tags~="${KW.woke}"]):not([data-properties~="dummy"]) > td > .card-container {
  box-shadow: inset 3px 0 0 #30b0c7 !important;
}
/* specific enough to beat the theme's unread bar: the state matters more than "unread" here */
#threadTree[rows="thread-card"] tr.card-layout.card-layout.card-layout:has(thread-card-tags[tags~="${KW.working}"]):not([data-properties~="dummy"]) > td > .card-container {
  box-shadow: inset 3px 0 0 #ff9f0a !important;
}
`;

// ---------------------------------------------------------------- tags, folder, snooze store

function ensureTags() {
  for (const [key, label, color] of TAGS) {
    if (!MailServices.tags.isValidKey(key)) {
      MailServices.tags.addTagForKey(key, label, color, "");
    }
  }
}

function inboxSources() {
  const smart = MailServices.folderLookup.getFolderForURL(SMART_INBOX);
  if (smart) {
    try {
      const uris = VirtualFolderHelper.wrapVirtualFolder(smart).searchFolderURIs;
      if (uris) {
        return uris;
      }
    } catch (e) {
      console.warn("Triage: could not read the unified inbox's folders", e);
    }
  }
  const uris = [];
  for (const account of MailServices.accounts.accounts) {
    const inbox = account.incomingServer?.rootFolder?.getFolderWithFlags(Ci.nsMsgFolderFlags.Inbox);
    if (inbox) {
      uris.push(inbox.URI);
    }
  }
  return uris.join("|");
}

function findChild(parent, name) {
  for (const f of parent.subFolders) {
    if (f.name == name) {
      return f;
    }
  }
  return null;
}

function ensureFolder() {
  const root = MailServices.accounts.localFoldersServer.rootFolder;
  const sources = inboxSources();
  let folder = findChild(root, FOLDER_NAME);
  if (!folder) {
    folder = VirtualFolderHelper.createNewVirtualFolder(FOLDER_NAME, root, sources, TERMS, false).virtualFolder;
  } else if (folder.getFlag(Ci.nsMsgFolderFlags.Virtual)) {
    const w = VirtualFolderHelper.wrapVirtualFolder(folder);
    if (w.searchFolderURIs != sources || w.searchString != TERMS || w.onlineSearch) {
      w.searchFolders = sources;
      w.searchString = TERMS;
      w.onlineSearch = false;
      MailServices.accounts.saveVirtualFolders();
    }
  }
  folder.setFlag(Ci.nsMsgFolderFlags.Favorite);
  return folder;
}

async function readSnoozes() {
  try {
    return await IOUtils.readJSON(snoozeFile());
  } catch (e) {
    return {};
  }
}
async function writeSnoozes(map) {
  await IOUtils.writeJSON(snoozeFile(), map, { tmpPath: snoozeFile() + ".tmp" });
}
const snoozeKey = hdr => hdr.folder.URI + "\n" + hdr.messageId;

// ---------------------------------------------------------------- actions

function byFolder(hdrs) {
  const map = new Map();
  for (const h of hdrs) {
    if (!map.has(h.folder)) {
      map.set(h.folder, []);
    }
    map.get(h.folder).push(h);
  }
  return map;
}
function addKw(hdrs, kw) {
  for (const [folder, list] of byFolder(hdrs)) {
    folder.addKeywordsToMessages(list, kw);
  }
}
function removeKw(hdrs, kw) {
  const having = hdrs.filter(h => hasKw(h, kw));
  for (const [folder, list] of byFolder(having)) {
    folder.removeKeywordsFromMessages(list, kw);
  }
}
const hasKw = (h, kw) => (h.getStringProperty("keywords") || "").split(" ").includes(kw);

async function dropSnoozes(hdrs) {
  const map = await readSnoozes();
  let changed = false;
  for (const h of hdrs) {
    if (delete map[snoozeKey(h)]) {
      changed = true;
    }
  }
  if (changed) {
    await writeSnoozes(map);
  }
}

async function settle(hdrs) {
  removeKw(hdrs, KW.snoozed);
  removeKw(hdrs, KW.working);
  removeKw(hdrs, KW.woke);
  addKw(hdrs, KW.settled);
  await dropSnoozes(hdrs);
}

async function snooze(hdrs, wakeAt) {
  removeKw(hdrs, KW.settled);
  removeKw(hdrs, KW.working);
  removeKw(hdrs, KW.woke);
  addKw(hdrs, KW.snoozed);
  const map = await readSnoozes();
  for (const h of hdrs) {
    map[snoozeKey(h)] = { folder: h.folder.URI, messageId: h.messageId, wakeAt };
  }
  await writeSnoozes(map);
}

async function toggleWorking(hdrs) {
  if (hdrs.every(h => hasKw(h, KW.working))) {
    removeKw(hdrs, KW.working);
    return;
  }
  removeKw(hdrs, KW.settled);
  removeKw(hdrs, KW.snoozed);
  removeKw(hdrs, KW.woke);
  addKw(hdrs, KW.working);
  await dropSnoozes(hdrs);
}

async function wakeDue(now = Date.now()) {
  const map = await readSnoozes();
  let woke = 0;
  let changed = false;
  for (const [key, entry] of Object.entries(map)) {
    if (entry.wakeAt > now) {
      continue;
    }
    delete map[key];
    changed = true;
    try {
      const folder = MailServices.folderLookup.getFolderForURL(entry.folder);
      const hdr = folder?.msgDatabase?.getMsgHdrForMessageID(entry.messageId);
      if (hdr && hasKw(hdr, KW.snoozed)) {
        removeKw([hdr], KW.snoozed);
        addKw([hdr], KW.woke);
        woke++;
      }
    } catch (e) {
      console.warn("Triage: could not wake", entry, e);
    }
  }
  if (changed) {
    await writeSnoozes(map);
  }
  return woke;
}

function snoozeOptions(now = new Date()) {
  const at = (days, h) => new Date(now.getFullYear(), now.getMonth(), now.getDate() + days, h, 0, 0).getTime();
  const daysToMonday = ((8 - now.getDay()) % 7) || 7;
  const fmt = new Intl.DateTimeFormat(undefined, { weekday: "short", hour: "2-digit", minute: "2-digit" });
  const options = [
    ["In 1 hour", now.getTime() + 3600e3],
    ["In 3 hours", now.getTime() + 3 * 3600e3],
    ["Tomorrow, 9:00", at(1, 9)],
    ["Next week, Monday 9:00", at(daysToMonday, 9)],
  ];
  return options.map(([label, t]) => ({ label: `${label}  (${fmt.format(new Date(t))})`, wakeAt: t }));
}

// ---------------------------------------------------------------- message-list UI

/** Messages a row stands for: the whole thread when it is a collapsed thread. */
function hdrsForIndex(win, index) {
  const view = win.gDBView;
  try {
    if (view.isContainer(index) && !view.isContainerOpen(index)) {
      const thread = view.getThreadContainingIndex(index);
      const out = [];
      for (let i = 0; i < thread.numChildren; i++) {
        const h = thread.getChildHdrAt(i);
        if (h) {
          out.push(h);
        }
      }
      if (out.length) {
        return out;
      }
    }
  } catch (e) {
    // not threaded or a dummy row
  }
  return [view.getMsgHdrAt(index)];
}

/** The row's messages, or every selected row's messages if the row is part of the selection. */
function targetHdrs(win, index) {
  const tree = win.threadTree;
  const indices = index == null || tree.selectedIndices.includes(index) ? tree.selectedIndices : [index];
  const seen = new Set();
  const out = [];
  for (const i of indices) {
    for (const h of hdrsForIndex(win, i)) {
      const k = snoozeKey(h);
      if (!seen.has(k)) {
        seen.add(k);
        out.push(h);
      }
    }
  }
  return out;
}

function openSnoozeMenu(win, anchor, index) {
  const doc = win.document;
  let popup = doc.getElementById("triageSnoozeMenu");
  if (!popup) {
    popup = doc.createXULElement("menupopup");
    popup.id = "triageSnoozeMenu";
    doc.body.append(popup);
  }
  popup.replaceChildren();
  for (const opt of snoozeOptions()) {
    const item = doc.createXULElement("menuitem");
    item.setAttribute("label", opt.label);
    item.addEventListener("command", () => {
      const hdrs = targetHdrs(win, index);
      const nextHdr = jumpToNext(win, actedIndices(win, index));
      snooze(hdrs, opt.wakeAt)
        .then(() => afterAction(win, nextHdr))
        .catch(console.error);
    });
    popup.append(item);
  }
  popup.openPopup(anchor, "after_end", 0, 2, false, false);
}

function act(win, kind, index, anchor) {
  if (kind == "snooze") {
    openSnoozeMenu(win, anchor, index);
    return;
  }
  const hdrs = targetHdrs(win, index);
  if (!hdrs.length) {
    return;
  }
  const nextHdr = jumpToNext(win, actedIndices(win, index));
  (kind == "settle" ? settle(hdrs) : toggleWorking(hdrs))
    .then(() => afterAction(win, nextHdr))
    .catch(console.error);
}

/** True while the user is typing somewhere (search box, quick filter, editor...). */
function isTyping(event) {
  const el = event.composedTarget ?? event.target;
  return !!(
    el &&
    (el.isContentEditable ||
      /^(input|textarea|select)$/i.test(el.localName ?? "") ||
      el.closest?.("[contenteditable], global-search-bar, search-bar, input, textarea"))
  );
}

/**
 * Select one row the way Thunderbird's arrow keys do: the highlight moves at once and the email
 * itself loads after a short pause (mailnews.threadpane_select_delay), so fast j/k stays instant.
 */
function selectRow(tree, index) {
  if (typeof tree._selectSingle == "function") {
    tree._selectSingle(index, true);
  } else {
    tree.selectedIndex = index;
  }
  tree.scrollToIndex(index);
}

/** Put keyboard focus in the message list and select a row (first, or last for `toEnd`). */
function focusList(a3, toEnd = false) {
  const tree = a3.threadTree;
  const count = a3.gDBView?.rowCount ?? 0;
  if (!tree || !count) {
    return false;
  }
  const index = toEnd ? count - 1 : 0;
  tree.table.body.focus();
  selectRow(tree, index);
  return true;
}

function makeActions(doc) {
  const box = doc.createElement("div");
  box.className = "triage-actions";
  for (const [kind, title] of [
    ["settle", "Settle (S)"],
    ["snooze", "Remind me later (R)"],
    ["working", "Working on it (W)"],
  ]) {
    const b = doc.createElement("button");
    b.type = "button";
    b.className = `triage-${kind}`;
    b.dataset.triage = kind;
    b.title = title;
    b.tabIndex = -1;
    box.append(b);
  }
  return box;
}

function inject(win) {
  if (win.__triage || win.document.readyState != "complete" || !win.threadTree || !win.gDBView) {
    return;
  }
  const doc = win.document;
  const template = doc.getElementById("threadPaneCardTemplate");
  const container = template?.content.querySelector(".card-container");
  if (!container) {
    return;
  }
  // A user-level sheet loaded after userChrome.css, so its !important rules beat the theme's.
  const style = "data:text/css;charset=utf-8," + encodeURIComponent(STYLE);
  win.windowUtils.loadSheetUsingURIString(style, win.windowUtils.USER_SHEET);
  container.append(makeActions(doc));

  const onDown = event => {
    if (event.target.closest?.(".triage-actions")) {
      event.preventDefault();
      event.stopPropagation();
    }
  };
  const onClick = event => {
    const button = event.target.closest?.(".triage-actions button");
    if (!button) {
      return;
    }
    event.preventDefault();
    event.stopPropagation();
    const row = button.closest("tr");
    act(win, button.dataset.triage, row.index, button);
  };
  const onKey = event => {
    const tree = win.threadTree;
    if (event.metaKey || event.altKey || isTyping(event)) {
      return;
    }
    const key = event.key;
    if (!event.ctrlKey && (key == "j" || key == "k" || key == "G") &&
        (!tree.contains(doc.activeElement) || tree.currentIndex < 0 || !tree.selectedIndices.length)) {
      // Nothing selected yet, or focus is elsewhere in the window: jump into the list.
      if (focusList(win, key == "G")) {
        event.preventDefault();
        event.stopPropagation();
      }
      return;
    }
    if (!tree.contains(doc.activeElement)) {
      return;
    }
    const count = w => w.gDBView?.rowCount ?? 0;
    const cur = Math.max(tree.currentIndex, 0);
    const goTo = index => {
      const n = count(win);
      if (!n) {
        return;
      }
      index = Math.max(0, Math.min(index, n - 1));
      selectRow(tree, index);
    };
    const halfPage = () => Math.max(1, Math.floor((tree.getLastVisibleIndex() - tree.getFirstVisibleIndex()) / 2));
    let handled = true;
    if (event.ctrlKey) {
      if (key == "d") {
        goTo(cur + halfPage());
      } else if (key == "u") {
        goTo(cur - halfPage());
      } else {
        handled = false;
      }
    } else if (key == "j") {
      goTo(tree.currentIndex < 0 ? 0 : cur + 1);
    } else if (key == "k") {
      goTo(cur - 1);
    } else if (key == "G") {
      goTo(count(win) - 1);
    } else if (key == "g") {
      const t = win.__triage;
      if (t.lastG && Date.now() - t.lastG < 600) {
        t.lastG = 0;
        goTo(0);
      } else {
        t.lastG = Date.now();
      }
    } else if (key == "l") {
      if (tree.currentIndex >= 0 && win.gDBView.isContainer(cur) && !win.gDBView.isContainerOpen(cur)) {
        tree.expandRowAtIndex(cur);
      }
    } else if (key == "h") {
      if (tree.currentIndex >= 0) {
        if (win.gDBView.isContainer(cur) && win.gDBView.isContainerOpen(cur)) {
          tree.collapseRowAtIndex(cur);
        } else {
          const parent = win.gDBView.getParentIndex(cur);
          if (parent >= 0) {
            goTo(parent);
            tree.collapseRowAtIndex(parent);
          }
        }
      }
    } else if (!event.repeat && { s: 1, S: 1, r: 1, R: 1, w: 1, W: 1 }[key] && tree.currentIndex >= 0) {
      // s/r/w replace Thunderbird's star / mark-thread-read / watch-thread keys in the list.
      const kind = { s: "settle", r: "snooze", w: "working" }[key.toLowerCase()];
      const row = tree.getRowAtIndex(tree.currentIndex);
      // anchor the Remind-me menu to the hover button if it's showing, else to the row itself
      const button = row?.querySelector(".triage-snooze");
      const visible = button && button.getBoundingClientRect().width > 0;
      act(win, kind, null, visible ? button : row ?? tree);
    } else {
      handled = false;
    }
    if (handled) {
      // Also stops Thunderbird's own single-key shortcuts (j = junk, k = kill thread).
      event.preventDefault();
      event.stopPropagation();
    }
  };
  doc.addEventListener("mousedown", onDown, true);
  doc.addEventListener("click", onClick, true);
  doc.addEventListener("dblclick", onDown, true);
  doc.addEventListener("keydown", onKey, true);
  win.__triage = { style, onDown, onClick, onKey };
  win.threadTree.reset(); // rebuild rows from the updated template
  applyLayoutOnce(win);
}

function uninject(win) {
  const t = win.__triage;
  if (!t) {
    return;
  }
  const doc = win.document;
  try {
    win.windowUtils.removeSheetUsingURIString(t.style, win.windowUtils.USER_SHEET);
  } catch (e) {
    // already gone
  }
  doc.getElementById("threadPaneCardTemplate")?.content.querySelector(".triage-actions")?.remove();
  doc.getElementById("triageSnoozeMenu")?.remove();
  doc.removeEventListener("mousedown", t.onDown, true);
  doc.removeEventListener("click", t.onClick, true);
  doc.removeEventListener("dblclick", t.onDown, true);
  doc.removeEventListener("keydown", t.onKey, true);
  delete win.__triage;
  try {
    win.threadTree?.reset();
  } catch (e) {
    // window going away
  }
}

function* about3Panes() {
  for (const win of Services.wm.getEnumerator("mail:3pane")) {
    const tabmail = win.document.getElementById("tabmail");
    for (const tab of tabmail?.tabInfo ?? []) {
      const w = tab.chromeBrowser?.contentWindow;
      if (w?.location?.href?.startsWith("about:3pane")) {
        yield w;
      }
    }
  }
}

/**
 * Saved-search views don't re-check their filter when a tag changes, so rebuild every message list
 * that shows To Handle. In `actingWin`, keep the cursor where it was (the next email moves up into
 * the acted-on row's place), like Archive does.
 */
/** Saved-search views don't re-check their filter when a tag changes, so rebuild every message
 * list that shows To Handle. */
function refreshToHandleViews() {
  const toHandle = findChild(MailServices.accounts.localFoldersServer.rootFolder, FOLDER_NAME);
  if (!toHandle) {
    return;
  }
  for (const w of about3Panes()) {
    if (w.gFolder?.URI == toHandle.URI && w.gViewWrapper) {
      w.gViewWrapper.refresh();
    }
  }
}

/** The rows an action applies to: the clicked row, or the whole selection if it is part of it. */
function actedIndices(win, index) {
  const selected = win.threadTree.selectedIndices;
  return index == null || selected.includes(index) ? [...selected] : [index];
}

/** Is `win` showing the To Handle folder (where acted-on emails disappear)? */
function showsToHandle(win) {
  const toHandle = findChild(MailServices.accounts.localFoldersServer.rootFolder, FOLDER_NAME);
  return !!toHandle && win.gFolder?.URI == toHandle.URI;
}

/**
 * Instantly select and focus the email right under the acted-on row(s), before any tagging or
 * list rebuild happens. Returns that email's header so it can be re-selected after the rebuild.
 */
function jumpToNext(win, acted) {
  const tree = win.threadTree;
  const count = win.gDBView?.rowCount ?? 0;
  if (!acted.length || !count) {
    return null;
  }
  let next = Math.max(...acted) + 1;
  if (next >= count) {
    // nothing below: in To Handle take the one above (the acted rows will vanish), elsewhere stay
    if (!showsToHandle(win)) {
      return null;
    }
    next = Math.min(...acted) - 1;
  }
  if (next < 0) {
    return null;
  }
  const hdr = win.gDBView.getMsgHdrAt(next);
  tree.table.body.focus();
  selectRow(tree, next);
  return hdr;
}

/** After the tags are written: rebuild To Handle lists and keep `nextHdr` selected in `win`. */
function afterAction(win, nextHdr) {
  const rebuilt = showsToHandle(win);
  refreshToHandleViews();
  if (!rebuilt || !nextHdr) {
    return;
  }
  const reselect = () => {
    let index = -1;
    try {
      index = win.gDBView.findIndexOfMsgHdr(nextHdr, true);
    } catch (e) {
      // not in the view any more
    }
    if (index >= 0) {
      selectRow(win.threadTree, index);
      win.threadTree.table.body.focus();
    }
  };
  const started = Date.now();
  const wait = () => {
    if (win.gViewWrapper?.searching && Date.now() - started < 3000) {
      win.setTimeout(wait, 20);
    } else {
      reselect();
    }
  };
  wait();
}

// ---------------------------------------------------------------- left bar (spaces toolbar)

const SPACE_ICON = {
  toHandle: `<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20' fill='none' stroke='#a8abaf' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round'><path d='M3 11.5 5 4.5h10l2 7v4H3z'/><path d='M3 11.5h4l1 2h4l1-2h4'/><path d='m7.5 8 1.8 1.8L12.8 6.3' stroke='#34c759'/></svg>`,
  inbox: `<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20' fill='none' stroke='#a8abaf' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round'><path d='M3 11.5 5 4.5h10l2 7v4H3z'/><path d='M3 11.5h4l1 2h4l1-2h4'/></svg>`,
  folders: `<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20' fill='none' stroke='#a8abaf' stroke-width='1.6' stroke-linejoin='round'><rect x='3' y='4' width='14' height='12' rx='2'/><path d='M8 4v12'/></svg>`,
};

function mailTabOf(win) {
  return win.document.getElementById("tabmail")?.tabInfo.find(t => t.mode.name == "mail3PaneTab");
}

/** Show a folder in the first mail tab (switching to the Mail space if needed). */
function showFolder(win, uri) {
  const tabmail = win.document.getElementById("tabmail");
  const tab = mailTabOf(win);
  if (!tab) {
    return;
  }
  tabmail.switchToTab(tab);
  const a3 = tab.chromeBrowser.contentWindow;
  const folder = MailServices.folderLookup.getFolderForURL(uri);
  if (folder && a3.gFolder?.URI != uri) {
    a3.displayFolder(folder);
  }
}

function injectSpaces(win) {
  if (win.__triageSpaces) {
    return;
  }
  const doc = win.document;
  const container = doc.getElementById("spacesToolbarAddonsContainer");
  if (!container) {
    return;
  }
  const toHandleURI = () => findChild(MailServices.accounts.localFoldersServer.rootFolder, FOLDER_NAME)?.URI;
  const buttons = [
    ["triageSpaceToHandle", "To Handle", SPACE_ICON.toHandle, () => showFolder(win, toHandleURI())],
    ["triageSpaceInbox", "Inbox (all accounts)", SPACE_ICON.inbox, () => showFolder(win, SMART_INBOX)],
    ["triageSpaceFolders", "Show / hide folders", SPACE_ICON.folders, () => {
      const tab = mailTabOf(win);
      if (tab) {
        win.document.getElementById("tabmail").switchToTab(tab);
        tab.chromeBrowser.contentWindow.paneLayout?.folderPaneSplitter.toggleCollapsed();
      }
    }],
  ].map(([id, title, svg, onClick]) => {
    const b = doc.createElement("button");
    b.id = id;
    b.className = "spaces-toolbar-button";
    b.title = title;
    b.setAttribute("aria-label", title);
    b.tabIndex = -1;
    const img = doc.createElement("img");
    img.src = "data:image/svg+xml," + encodeURIComponent(svg);
    img.alt = "";
    b.append(img);
    b.addEventListener("click", onClick);
    return b;
  });
  container.prepend(...buttons);

  const onOuterKey = event => {
    const key = event.key;
    if (event.ctrlKey || event.metaKey || event.altKey || !["j", "k", "G"].includes(key) ||
        event.target?.ownerDocument != doc || isTyping(event)) {
      return;
    }
    const tabmail = doc.getElementById("tabmail");
    if (tabmail?.currentTabInfo?.mode.name != "mail3PaneTab") {
      return;
    }
    const a3 = tabmail.currentTabInfo.chromeBrowser.contentWindow;
    if (a3 && focusList(a3, key == "G")) {
      event.preventDefault();
      event.stopPropagation();
    }
  };
  win.addEventListener("keydown", onOuterKey, true);
  buttons.onOuterKey = onOuterKey;
  win.__triageSpaces = buttons;
}

function uninjectSpaces(win) {
  if (win.__triageSpaces?.onOuterKey) {
    win.removeEventListener("keydown", win.__triageSpaces.onOuterKey, true);
  }
  for (const b of win.__triageSpaces ?? []) {
    b.remove();
  }
  delete win.__triageSpaces;
}

/** First run only: hide the folder column (the Folders button in the left bar brings it back). */
function applyLayoutOnce(a3) {
  const pref = "extensions.triage.folderPaneHiddenOnce";
  if (Services.prefs.getBoolPref(pref, false) || !a3.paneLayout?.folderPaneSplitter) {
    return;
  }
  a3.paneLayout.folderPaneSplitter.isCollapsed = true;
  Services.prefs.setBoolPref(pref, true);
}

let scanTimer = null;
function scan() {
  for (const win of Services.wm.getEnumerator("mail:3pane")) {
    try {
      injectSpaces(win);
    } catch (e) {
      console.error("Triage: left bar buttons failed", e);
    }
  }
  for (const w of about3Panes()) {
    try {
      inject(w);
    } catch (e) {
      console.error("Triage: inject failed", e);
    }
  }
}

this.triage = class extends ExtensionCommon.ExtensionAPI {
  onShutdown(isAppShutdown) {
    if (scanTimer) {
      clearInterval(scanTimer);
      scanTimer = null;
    }
    if (isAppShutdown) {
      return;
    }
    for (const w of about3Panes()) {
      uninject(w);
    }
    for (const win of Services.wm.getEnumerator("mail:3pane")) {
      uninjectSpaces(win);
    }
  }

  getAPI() {
    return {
      triage: {
        async start() {
          ensureTags();
          ensureFolder();
          scan();
          if (!scanTimer) {
            scanTimer = setInterval(scan, 2000);
          }
        },
        async wakeDue() {
          const woke = await wakeDue();
          if (woke) {
            refreshToHandleViews();
          }
          return woke;
        },
      },
    };
  }
};
