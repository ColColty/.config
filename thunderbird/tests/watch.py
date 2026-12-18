"""Read-only watcher for the REAL Thunderbird (started with --marionette, port 2828).
Every time the message list's row count drops (a delete), it compares each visible row's sender
in the DOM with the sender Thunderbird's view model has for that row, and prints mismatches.
Never changes anything.  python3 -I watch.py [seconds]
"""
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from marionette import Marionette  # noqa: E402

SNAP = r"""
  const a3 = Services.wm.getMostRecentWindow("mail:3pane")?.gTabmail?.currentAbout3Pane;
  const v = a3?.gViewWrapper?.dbView;
  if (!v) return null;
  const rows = [];
  for (const tr of a3.threadTree.table.body.children) {
    if (tr.index === undefined || tr.hidden || tr.dataset.properties?.includes("dummy")) continue;
    let model = null, hdrAuthor = null, hdrSubject = null;
    try {
      const cols = a3.threadPane.cardColumns;
      const d = v.cellDataForColumns(tr.index, cols, {}, {});
      model = { sender: d[1], subject: d[0] };
      const h = v.getMsgHdrAt(tr.index);
      hdrAuthor = h.mime2DecodedAuthor; hdrSubject = h.mime2DecodedSubject;
    } catch (e) { model = String(e); }
    rows.push({ i: tr.index, domSender: tr.querySelector(".sender")?.textContent,
                domSubject: tr.querySelector(".subject")?.textContent, model, hdrAuthor, hdrSubject,
                props: tr.dataset.properties });
  }
  const log = (a3.__dbg_tb1 || []).splice(0).map(e => `${e.name}(before=${e.before}) rc=${e.rc} @ ${e.stack || ""}`);
  return { log, inBatch: a3.threadPane._jsTree._inBatch, folder: a3.gFolder?.URI, rowCount: v.rowCount, viewType: v.viewType,
           unified: a3.threadTree.classList.contains("is-unified"), rows: rows.sort((a, b) => a.i - b.i) };
"""


def report(snap, label):
    for line in snap.get("log", []):
        print("   [DEBUG-tb1]", line[:400], flush=True)
    bad = [r for r in snap["rows"] if isinstance(r["model"], dict)
           and (r["domSender"] != r["model"]["sender"] or r["domSubject"] != r["model"]["subject"])]
    print(f"[{time.strftime('%H:%M:%S')}] {label}: folder={snap['folder']} unified={snap['unified']} "
          f"inBatch={snap['inBatch']} rowCount={snap['rowCount']} visibleRows={len(snap['rows'])} stale={len(bad)}", flush=True)
    for r in bad[:8]:
        print(f"   row {r['i']}: DOM sender={r['domSender']!r} subject={r['domSubject']!r} | "
              f"model sender={r['model']['sender']!r} subject={r['model']['subject']!r}", flush=True)
    return bad


m = Marionette(2828)
end = time.time() + float(sys.argv[1] if len(sys.argv) > 1 else 300)
last = m.js(SNAP)
report(last, "start")
while time.time() < end:
    time.sleep(0.25)
    snap = m.js(SNAP)
    if not snap or not last:
        last = snap
        continue
    if snap.get("log"):
        report(snap, "batch activity")
    if snap["rowCount"] != last["rowCount"] or snap["folder"] != last["folder"]:
        time.sleep(0.8)  # let the list repaint
        snap = m.js(SNAP)
        report(snap, "after change")
        # check again later in case it repaints late
        time.sleep(2)
        snap = m.js(SNAP)
        report(snap, "  +2s")
    last = snap
print("watch finished", flush=True)
