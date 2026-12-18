"""End-to-end test of the Triage add-on in the throwaway profile (start it with
repro.py --theme --unified --two --triage --deletes 0 --keep). Prints PASS/FAIL per check."""
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from marionette import Marionette  # noqa: E402

m = Marionette(2829)
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""), flush=True)


from pre import PRE  # noqa: E402



def js(body, timeout=60000):
    r = m.js(PRE + body, async_=True, timeout_ms=timeout)
    if isinstance(r, str) and r.startswith("ERR"):
        raise RuntimeError(r)
    return r


r = js("""run(async () => {
  for (let i = 0; i < 40 && !a3.__triage; i++) await sleep(250);
  a3.displayFolder(th.URI);
  for (let i = 0; i < 60 && !(a3.gViewWrapper?.dbView?.rowCount); i++) await sleep(250);
  await sleep(800);
  const row0 = a3.threadTree.getRowAtIndex(0);
  return { injected: !!a3.__triage, rows: a3.gDBView.rowCount, first: subj(0),
           buttons: [...row0.querySelectorAll('.triage-actions button')].map(b => b.dataset.triage),
           emptyRows: [...a3.threadTree.table.body.children].filter(tr => tr.index !== undefined && !tr.querySelector('.sender')?.textContent).length };
})""")
check("buttons on rows", r["buttons"] == ["settle", "snooze", "working"], r["buttons"])
check("To Handle shows all inbox mail", r["rows"] == 30, r["rows"])
check("rows filled after injection", r["emptyRows"] == 0, r["emptyRows"])

r = js("""run(async () => {
  const s = subj(0);
  a3.threadTree.getRowAtIndex(0).querySelector('.triage-settle').click();
  await sleep(1500);
  return { s, rows: a3.gDBView.rowCount, stillThere: subjects().includes(s), kw: kw(s) };
})""")
check("Settle (button) removes it from To Handle", r["rows"] == 29 and not r["stillThere"], r)
check("Settled email keeps its inbox + gets tag", r["kw"] == "triage_settled", r["kw"])

r = js("""run(async () => {
  a3.threadTree.selectedIndex = 0; a3.threadTree.table.body.focus(); await sleep(200);
  const s = subj(0), next = subj(1);
  a3.document.activeElement.dispatchEvent(new a3.KeyboardEvent('keydown', { key: 's', bubbles: true, cancelable: true }));
  await sleep(1500);
  return { s, next, rows: a3.gDBView.rowCount, gone: !subjects().includes(s), selected: a3.threadTree.selectedIndex >= 0 ? subj(a3.threadTree.selectedIndex) : null };
})""")
check("S key settles the selected email", r["rows"] == 28 and r["gone"], r)
check("selection moves to the next email", r["selected"] == r["next"], r)

r = js("""run(async () => {
  const s = subj(0);
  a3.threadTree.getRowAtIndex(0).querySelector('.triage-snooze').click();
  await sleep(500);
  const popup = a3.document.getElementById('triageSnoozeMenu');
  const labels = [...popup.children].map(i => i.getAttribute('label'));
  const state = popup.state;
  popup.children[0].doCommand(); popup.hidePopup();
  await sleep(1500);
  const file = await IOUtils.readJSON(PathUtils.join(PathUtils.profileDir, 'triage-snoozes.json'));
  return { s, state, labels, rows: a3.gDBView.rowCount, gone: !subjects().includes(s), kw: kw(s),
           wakeIn: Math.round((Object.values(file)[0].wakeAt - Date.now()) / 60000) };
})""")
check("Snooze menu opens with 4 options", r["state"] == "open" and len(r["labels"]) == 4, r["labels"])
check("Snooze removes it from To Handle", r["rows"] == 27 and r["gone"] and r["kw"] == "triage_snoozed", r)
check("'In 1 hour' wakes in ~60 min", 58 <= r["wakeIn"] <= 60, r["wakeIn"])
snoozed = r["s"]

# make it due now, then wait for the once-a-minute wake check
js("""run(async () => {
  const p = PathUtils.join(PathUtils.profileDir, 'triage-snoozes.json');
  const f = await IOUtils.readJSON(p); for (const k in f) f[k].wakeAt = Date.now() - 1000;
  await IOUtils.writeJSON(p, f); return true;
})""")
deadline = time.time() + 75
while time.time() < deadline:
    time.sleep(5)
    r = js(f"""run(async () => ({{ kw: kw({json.dumps(snoozed)}), back: subjects().includes({json.dumps(snoozed)}), rows: a3.gDBView.rowCount }}))""")
    if r["back"]:
        break
check("Snoozed email wakes up and returns", r["back"] and r["kw"] == "triage_woke", r)

r = js(f"""run(async () => {{
  await sleep(500);
  const i = subjects().indexOf({json.dumps(snoozed)}); a3.threadTree.scrollToIndex(i); await sleep(400);
  const row = a3.threadTree.getRowAtIndex(i);
  const pill = a3.getComputedStyle(row.querySelector('.date'), '::before').content;
  const bar = a3.getComputedStyle(row.querySelector('.card-container')).boxShadow;
  return {{ pill, bar, read: hdrBySubject({json.dumps(snoozed)}).isRead }};
}})""")
check("woken email shows 'Back from snooze' pill + teal bar", "Back from snooze" in r["pill"] and "48, 176, 199" in r["bar"], r)

r = js("""run(async () => {
  const s = subj(1);
  a3.threadTree.getRowAtIndex(1).querySelector('.triage-working').click(); await sleep(1500);
  const i = subjects().indexOf(s); const row = a3.threadTree.getRowAtIndex(i);
  const on = { kw: kw(s), stays: i >= 0, pill: a3.getComputedStyle(row.querySelector('.date'), '::before').content,
               bar: a3.getComputedStyle(row.querySelector('.card-container')).boxShadow };
  a3.threadTree.getRowAtIndex(i).querySelector('.triage-working').click(); await sleep(1500);
  return { s, on, offKw: kw(s) };
})""")
check("Working on it: tag on, stays in To Handle, orange pill + bar", r["on"]["kw"] == "triage_working" and r["on"]["stays"] and "Working on it" in r["on"]["pill"] and "255, 159, 10" in r["on"]["bar"], r["on"])
check("Working on it toggles off", r["offKw"] == "", r["offKw"])

r = js("""run(async () => {
  a3.displayFolder('mailbox://nobody@smart%20mailboxes/Inbox');
  for (let i = 0; i < 40 && !(a3.gViewWrapper?.dbView?.rowCount); i++) await sleep(250);
  await sleep(800);
  return { rows: a3.gDBView.rowCount };
})""")
check("normal unified inbox still has every email", r["rows"] == 30, r["rows"])

print(f"\n{sum(results)}/{len(results)} checks passed")
m.quit()
sys.exit(0 if all(results) else 1)
