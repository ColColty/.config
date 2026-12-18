"""Triage focus behaviour: j/k/G with nothing selected, and 'next email' focus after Settle/Snooze.
Start the profile with: repro.py --theme --unified --two --triage --deletes 0 --keep"""
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from marionette import Marionette  # noqa: E402
from pre import PRE  # noqa: E402

m = Marionette(2829)
for _ in range(40):
    if m.js("return !!Services.wm.getMostRecentWindow('mail:3pane')?.gTabmail?.currentAbout3Pane?.__triage"
            " && !!Services.wm.getMostRecentWindow('mail:3pane').__triageSpaces"
            " && [...MailServices.accounts.localFoldersServer.rootFolder.subFolders].some(f => f.name == 'To Handle')"):
        break
    time.sleep(1)
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail != "" else ""), flush=True)


HELP = """
const fire = (el, k, o = {}) => el.dispatchEvent(new el.ownerDocument.defaultView.KeyboardEvent('keydown', { key: k, bubbles: true, cancelable: true, ...o }));
const reset = async () => { a3.threadTree.selectedIndices = []; a3.document.activeElement?.blur(); a3.document.body.focus(); await sleep(200); };
const focusInList = () => a3.threadTree.contains(a3.document.activeElement);
const show = async uri => { a3.displayFolder(uri); for (let i = 0; i < 40 && !(a3.gViewWrapper?.dbView?.rowCount); i++) await sleep(250); await sleep(600); };
"""


def js(body, timeout=60000):
    r = m.js(PRE + HELP + body, async_=True, timeout_ms=timeout)
    if isinstance(r, str) and r.startswith("ERR"):
        raise RuntimeError(r)
    return r


r = js("""run(async () => {
  await show(th.URI);
  const out = {};
  await reset(); fire(a3.document.body, 'j'); await sleep(300); out.j = [a3.threadTree.selectedIndex, focusInList()];
  await reset(); fire(a3.document.body, 'k'); await sleep(300); out.k = a3.threadTree.selectedIndex;
  await reset(); fire(a3.document.body, 'G', { shiftKey: true }); await sleep(300); out.G = [a3.threadTree.selectedIndex, a3.gDBView.rowCount - 1];
  await reset(); const btn = w.document.getElementById('mailButton'); btn.focus(); await sleep(100);
  fire(btn, 'j'); await sleep(400); out.toolbar = [a3.threadTree.selectedIndex, focusInList()];
  await reset(); const input = a3.document.createElement('input'); a3.document.body.append(input); input.focus();
  fire(input, 'j'); await sleep(300); out.typing = a3.threadTree.selectedIndices.length; input.remove();
  a3.threadTree.selectedIndex = 0; a3.threadTree.table.body.focus(); await sleep(100);
  fire(a3.document.activeElement, 'j'); await sleep(200); out.normal = a3.threadTree.selectedIndex;
  return out;
})""")
check("j with nothing selected selects the first email and focuses the list", r["j"] == [0, True], r["j"])
check("k with nothing selected selects the first email", r["k"] == 0, r["k"])
check("G with nothing selected selects the last email", r["G"][0] == r["G"][1], r["G"])
check("j from the toolbar jumps into the list", r["toolbar"] == [0, True], r["toolbar"])
check("typing j in a text field does nothing", r["typing"] == 0, r["typing"])
check("j in the list still moves down one", r["normal"] == 1, r["normal"])

# Settle by button on row 2 of To Handle -> the email that was row 3 is selected + focused
r = js("""run(async () => {
  await show(th.URI);
  a3.threadTree.selectedIndex = 0; a3.threadTree.table.body.focus(); await sleep(300);
  const t0 = performance.now(); fire(a3.document.activeElement, 'j');
  const jSync = a3.threadTree.selectedIndex, jMs = performance.now() - t0;
  const rowHighlighted = a3.threadTree.getRowAtIndex(1)?.classList.contains('selected');
  await sleep(400);
  const s1 = subj(1), s2 = subj(2);
  fire(a3.document.activeElement, 's');
  const sSync = subj(a3.threadTree.selectedIndex);
  await sleep(1500);
  return { jSync, jMs, rowHighlighted, s1, s2, sSync, after: subj(a3.threadTree.selectedIndex), gone: !subjects().includes(s1) };
})""")
check("j moves the highlight instantly (same tick)", r["jSync"] == 1 and r["rowHighlighted"] and r["jMs"] < 50, r)
check("S jumps to the next email instantly, before the list rebuilds", r["sSync"] == r["s2"], r)
check("after the rebuild the same next email stays selected", r["gone"] and r["after"] == r["s2"], r)

r = js("""run(async () => {
  await show(th.URI);
  a3.threadTree.selectedIndex = 0; await sleep(100);
  const s2 = subj(2), s3 = subj(3);
  a3.threadTree.getRowAtIndex(2).querySelector('.triage-settle').click(); await sleep(1500);
  return { s2, s3, selected: subj(a3.threadTree.selectedIndex), focus: focusInList(), gone: !subjects().includes(s2) };
})""")
check("Settle (button) in To Handle selects the email right under it", r["gone"] and r["selected"] == r["s3"] and r["focus"], r)

# Snooze with Z on the selected email -> next one selected
r = js("""run(async () => {
  a3.threadTree.selectedIndex = 1; a3.threadTree.table.body.focus(); await sleep(100);
  const s1 = subj(1), s2 = subj(2);
  fire(a3.document.activeElement, 'r'); await sleep(500);
  const p = a3.document.getElementById('triageSnoozeMenu'); p.children[2].doCommand(); p.hidePopup(); await sleep(1500);
  return { s1, s2, selected: subj(a3.threadTree.selectedIndex), focus: focusInList(), gone: !subjects().includes(s1) };
})""")
check("Remind me (R) in To Handle selects the email right under it", r["gone"] and r["selected"] == r["s2"] and r["focus"], r)

# In the normal unified inbox the settled email stays, so the next row is selected
r = js("""run(async () => {
  await show('mailbox://nobody@smart%20mailboxes/Inbox');
  a3.threadTree.selectedIndex = 5; a3.threadTree.table.body.focus(); await sleep(100);
  const s5 = subj(5), s6 = subj(6);
  fire(a3.document.activeElement, 's'); await sleep(1200);
  const h5 = hdrBySubject(s5);
  return { s5, s6, selected: subj(a3.threadTree.selectedIndex), stays: subjects().includes(s5), focus: focusInList(), starred: h5.isFlagged };
})""")
check("Settle (S) in the inbox keeps the email and moves to the next one", r["stays"] and r["selected"] == r["s6"] and r["focus"], r)
check("S does not also star the email (Thunderbird's own 's' key)", r["starred"] is False, r["starred"])

# Working on it does not move the selection
r = js("""run(async () => {
  a3.threadTree.selectedIndex = 7; a3.threadTree.table.body.focus(); await sleep(100);
  fire(a3.document.activeElement, 'w'); const immediate = a3.threadTree.selectedIndex; await sleep(1000);
  return { immediate, selected: a3.threadTree.selectedIndex };
})""")
check("Working on it (W) jumps to the next email instantly", r["immediate"] == 8 and r["selected"] == 8, r)

print(f"\n{sum(results)}/{len(results)} checks passed")
m.quit()
sys.exit(0 if all(results) else 1)
