"""Triage 1.1 checks: icons actually painted, Vim keys, left-bar buttons, folder column hidden.
Start the profile with: repro.py --theme --unified --two --triage --deletes 0 --keep"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from marionette import Marionette  # noqa: E402
from pre import PRE  # noqa: E402

m = Marionette(2829)
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail != "" else ""), flush=True)


def js(body, timeout=60000):
    r = m.js(PRE + body, async_=True, timeout_ms=timeout)
    if isinstance(r, str) and r.startswith("ERR"):
        raise RuntimeError(r)
    return r


r = js("""run(async () => {
  for (let i = 0; i < 40 && !a3.__triage; i++) await sleep(250);
  for (let i = 0; i < 40 && !w.__triageSpaces; i++) await sleep(250);
  return { folderPaneCollapsed: a3.paneLayout.folderPaneSplitter.isCollapsed,
           spaces: (w.__triageSpaces || []).map(b => b.id), inBar: !!w.document.querySelector('#spacesToolbarAddonsContainer #triageSpaceToHandle') };
})""")
check("folder column hidden on first run", r["folderPaneCollapsed"] is True, r["folderPaneCollapsed"])
check("left bar has To Handle / Inbox / Folders", r["spaces"] == ["triageSpaceToHandle", "triageSpaceInbox", "triageSpaceFolders"] and r["inBar"], r["spaces"])

r = js("""run(async () => {
  w.document.getElementById('triageSpaceToHandle').click(); await sleep(1500);
  const a = a3.gFolder?.URI;
  w.document.getElementById('triageSpaceInbox').click(); await sleep(1500);
  const b = a3.gFolder?.URI;
  w.document.getElementById('triageSpaceFolders').click(); await sleep(400);
  const shown = !a3.paneLayout.folderPaneSplitter.isCollapsed;
  w.document.getElementById('triageSpaceFolders').click(); await sleep(400);
  const hiddenAgain = a3.paneLayout.folderPaneSplitter.isCollapsed;
  w.document.getElementById('triageSpaceToHandle').click(); await sleep(1500);
  return { a, b, shown, hiddenAgain };
})""")
check("To Handle button opens To Handle", r["a"].endswith("/To%20Handle"), r["a"])
check("Inbox button opens the unified inbox", r["b"] == "mailbox://nobody@smart%20mailboxes/Inbox", r["b"])
check("Folders button toggles the folder column", r["shown"] and r["hiddenAgain"], r)

# icons: force the hover bar visible on row 0 and look at the painted pixels
r = js("""run(async () => {
  for (let i = 0; i < 40 && !(a3.gDBView?.rowCount); i++) await sleep(250);
  const row = a3.threadTree.getRowAtIndex(0);
  const bar = row.querySelector('.triage-actions');
  bar.style.setProperty('display', 'flex'); bar.style.setProperty('position', 'absolute');
  bar.style.setProperty('inset-inline-end', '10px'); bar.style.setProperty('top', '8px');
  await sleep(400);
  const out = {};
  for (const b of bar.querySelectorAll('button')) {
    const r = b.getBoundingClientRect();
    const bmp = await a3.browsingContext.currentWindowGlobal.drawSnapshot(new a3.DOMRect(r.x, r.y, r.width, r.height), 1, 'rgb(0,0,0)');
    const c = a3.document.createElement('canvas'); c.width = Math.ceil(r.width); c.height = Math.ceil(r.height);
    const ctx = c.getContext('2d'); ctx.drawImage(bmp, 0, 0);
    const d = ctx.getImageData(0, 0, c.width, c.height).data;
    let colored = 0; for (let i = 0; i < d.length; i += 4) { const [R, G, B] = [d[i], d[i+1], d[i+2]]; if (Math.max(R, G, B) - Math.min(R, G, B) > 60) colored++; }
    out[b.dataset.triage] = { colored, size: [Math.round(r.width), Math.round(r.height)] };
  }
  bar.removeAttribute('style');
  return out;
})""")
for k in ("settle", "snooze", "working"):
    check(f"{k} icon is painted", r[k]["colored"] > 15, r[k])

# Vim keys
r = js("""run(async () => {
  const key = (k, o = {}) => a3.document.activeElement.dispatchEvent(new a3.KeyboardEvent('keydown', { key: k, bubbles: true, cancelable: true, ...o }));
  a3.threadTree.selectedIndex = 0; a3.threadTree.table.body.focus(); await sleep(200);
  const first = subj(0);
  key('j'); await sleep(150); const afterJ = a3.threadTree.selectedIndex;
  key('j'); await sleep(150); key('k'); await sleep(150); const afterK = a3.threadTree.selectedIndex;
  key('G', { shiftKey: true }); await sleep(200); const afterG = a3.threadTree.selectedIndex;
  key('g'); await sleep(80); key('g'); await sleep(200); const afterGG = a3.threadTree.selectedIndex;
  key('d', { ctrlKey: true }); await sleep(200); const afterCtrlD = a3.threadTree.selectedIndex;
  const h = hdrBySubject(first);
  return { afterJ, afterK, afterG, last: a3.gDBView.rowCount - 1, afterGG, afterCtrlD,
           junk: h.getStringProperty('junkscore'), kw: h.getStringProperty('keywords'), killed: !!(h.flags & Ci.nsMsgMessageFlags.Ignored) };
})""")
check("j moves down", r["afterJ"] == 1, r["afterJ"])
check("k moves up", r["afterK"] == 1, r["afterK"])
check("G jumps to last", r["afterG"] == r["last"], r)
check("gg jumps to first", r["afterGG"] == 0, r["afterGG"])
check("Ctrl-d moves half a page", r["afterCtrlD"] > 1, r["afterCtrlD"])
check("j/k don't trigger junk or kill-thread", r["junk"] in ("", "0") and not r["killed"], r)

r = js("""run(async () => {
  const key = (k, o = {}) => a3.document.activeElement.dispatchEvent(new a3.KeyboardEvent('keydown', { key: k, bubbles: true, cancelable: true, ...o }));
  a3.threadTree.selectedIndex = 0; a3.threadTree.table.body.focus(); await sleep(200);
  key('r'); await sleep(500);
  const p = a3.document.getElementById('triageSnoozeMenu'); const state = p?.state; p?.hidePopup();
  return { state, windowActive: Services.focus.activeWindow === w };
})""")
check("r opens the remind-me menu", r["state"] == "open", r)

r = js("""run(async () => {
  const key = (k, o = {}) => a3.document.activeElement.dispatchEvent(new a3.KeyboardEvent('keydown', { key: k, bubbles: true, cancelable: true, ...o }));
  a3.threadTree.selectedIndex = 0; a3.threadTree.table.body.focus(); await sleep(600);
  key('j'); await sleep(50); key('r');          // R right after j, while the email is still loading
  await sleep(900);                             // the delayed load happens in here
  const p = a3.document.getElementById('triageSnoozeMenu'); const state = p?.state; p?.hidePopup();
  return { state, windowActive: Services.focus.activeWindow === w };
})""")
check("r right after j keeps the menu open while the email loads", r["state"] == "open", r)

print(f"\n{sum(results)}/{len(results)} checks passed")
m.quit()
sys.exit(0 if all(results) else 1)
