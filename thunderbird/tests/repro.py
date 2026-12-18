"""Feedback loop: after deleting a message in Thunderbird's message list, does every visible row
show its own sender? Test messages pair "Sender NN" with "Subject NN", so any row whose sender
number differs from its subject number is stale.

Runs a throwaway Thunderbird profile (never the real one). Exit code 1 = bug reproduced (RED).

  python3 -I repro.py [--theme] [--conversations] [--undo] [--unified] [--table]
                      [--format N] [--deletes N] [--keep]
"""
import argparse
import email.utils
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from marionette import Marionette  # noqa: E402

TB = "/Applications/Thunderbird.app/Contents/MacOS/thunderbird"
REPO = pathlib.Path(__file__).resolve().parent.parent  # thunderbird/ in the .config repo
def default_profile():
    """The profile Thunderbird uses by default: TB_PROFILE, else the [Install...] entry in profiles.ini."""
    import configparser
    import os
    if os.environ.get("TB_PROFILE"):
        return pathlib.Path(os.environ["TB_PROFILE"]).expanduser()
    base = pathlib.Path.home() / "Library/Thunderbird"
    ini = configparser.ConfigParser()
    ini.read(base / "profiles.ini")
    for section in ini.sections():
        if section.startswith("Install") and ini[section].get("Default"):
            return base / ini[section]["Default"]
    for section in ini.sections():
        if ini[section].get("Default") == "1" and ini[section].get("Path"):
            return base / ini[section]["Path"]
    sys.exit("No Thunderbird profile found (set TB_PROFILE=/path/to/profile)")


REAL = default_profile()  # only used for the installed (patched) Conversations add-on


def build_xpi(src, dest):
    import zipfile
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(src.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(src).as_posix())
PORT = 2829

ap = argparse.ArgumentParser()
ap.add_argument("--theme", action="store_true", help="install the real userChrome/userContent CSS")
ap.add_argument("--conversations", action="store_true", help="install the real (patched) Conversations")
ap.add_argument("--undo", action="store_true", help="install Undo Send")
ap.add_argument("--unified", action="store_true", help="view the Unified Inbox instead of the folder")
ap.add_argument("--threaded", action="store_true", help="threaded view + reply messages")
ap.add_argument("--two", action="store_true", help="two accounts feeding the unified inbox")
ap.add_argument("--delete-subject", default=None, help="delete the row with this subject instead of row 0")
ap.add_argument("--triage", action="store_true", help="install the Triage add-on built from addons/triage")
ap.add_argument("--table", action="store_true", help="table view instead of cards")
ap.add_argument("--format", type=int, default=2, help="mail.addressDisplayFormat (real: 2)")
ap.add_argument("--deletes", type=int, default=3)
ap.add_argument("--count", type=int, default=30)
ap.add_argument("--keep", action="store_true", help="leave Thunderbird running")
args = ap.parse_args()

prof = pathlib.Path("/tmp/tbdebug-profile")
shutil.rmtree(prof, ignore_errors=True)
(prof / "Mail/Local Folders").mkdir(parents=True)

# --- test mailbox: Sender NN <-> Subject NN, newest first by date
mbox = []
base = time.time() - 86400
for n in range(1, args.count + 1):
    date = email.utils.formatdate(base + (args.count - n) * 60, localtime=False)
    mbox.append(
        f"From - Thu Dec 17 10:00:00 2026\n"
        f"From: Sender {n:02d} <sender{n:02d}@example.test>\n"
        f"To: me@example.test\n"
        f"Subject: Subject {n:02d}\n"
        f"Date: {date}\n"
        f"Message-ID: <msg{n:02d}@example.test>\n"
        + (f"In-Reply-To: <msg{n-1:02d}@example.test>\nReferences: <msg{n-1:02d}@example.test>\n" if args.threaded and n % 4 == 0 else "")
        +
        f"Content-Type: text/plain; charset=utf-8\n\n"
        f"Body {n:02d}\n\n"
    )
if args.two:
    # second account: even-numbered messages live in its inbox, so the unified view interleaves two folders
    (prof / "Mail/Second").mkdir(parents=True)
    (prof / "Mail/Local Folders/Inbox").write_text("".join(x for i, x in enumerate(mbox, 1) if i % 2))
    (prof / "Mail/Second/Inbox").write_text("".join(x for i, x in enumerate(mbox, 1) if not i % 2))
    (prof / "Mail/Second/Trash").write_text("")
else:
    (prof / "Mail/Local Folders/Inbox").write_text("".join(mbox))
(prof / "Mail/Local Folders/Trash").write_text("")

prefs = {
    "marionette.port": PORT,
    "mail.provider.suppress_dialog_on_startup": True,
    "mail.spotlight.firstRunDone": True,
    "mail.shell.checkDefaultClient": False,
    "mail.shell.checkDefaultMail": False,
    "mailnews.start_page.enabled": False,
    "datareporting.policy.dataSubmissionPolicyBypassNotification": True,
    "app.update.disabledForTesting": True,
    "mail.accountmanager.accounts": "account1",
    "mail.accountmanager.localfoldersserver": "server1",
    "mail.account.account1.server": "server1",
    "mail.server.server1.type": "none",
    "mail.server.server1.hostname": "Local Folders",
    "mail.server.server1.name": "Local Folders",
    "mail.server.server1.userName": "nobody",
    "mail.server.server1.directory-rel": "[ProfD]Mail/Local Folders",
    "mail.addressDisplayFormat": args.format,
    "mail.threadpane.listview": 1 if args.table else 0,
    "toolkit.legacyUserProfileCustomizations.stylesheets": True,
    "xpinstall.signatures.required": False,
    "extensions.autoDisableScopes": 0,
    "mail.uidensity": 1,
}
if args.two:
    prefs.update({
        "mail.accountmanager.accounts": "account1,account2",
        "mail.account.account2.server": "server2",
        "mail.server.server2.type": "none",
        "mail.server.server2.hostname": "Second",
        "mail.server.server2.name": "Second",
        "mail.server.server2.userName": "nobody2",
        "mail.server.server2.directory-rel": "[ProfD]Mail/Second",
    })
(prof / "user.js").write_text(
    "".join(f'user_pref("{k}", {json.dumps(v)});\n' for k, v in prefs.items())
)
if args.theme:
    (prof / "chrome").mkdir()
    for f in ("userChrome.css", "userContent.css"):
        shutil.copy(REPO / "chrome" / f, prof / "chrome" / f)
exts = []
if args.conversations:
    exts.append("gconversation@xulforum.org.xpi")
if args.undo:
    (prof / "extensions").mkdir(exist_ok=True)
    build_xpi(REPO / "addons/undo-send", prof / "extensions" / "undo-send-10s@local.xpi")
if args.triage:
    (prof / "extensions").mkdir(exist_ok=True)
    build_xpi(REPO / "addons/triage", prof / "extensions" / "triage-to-handle@local.xpi")
if exts:
    (prof / "extensions").mkdir(exist_ok=True)
    for x in exts:
        shutil.copy(REAL / "extensions" / x, prof / "extensions" / x)

proc = subprocess.Popen(
    [TB, "--marionette", "--no-remote", "--profile", str(prof)],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    env={**os.environ, "MOZ_MARIONETTE": "1", "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS": "1"},
)
m = None
try:
    m = Marionette(PORT)
    setup = m.js(
        r"""
        const [unified, done] = [arguments[0], arguments[arguments.length - 1]];
        (async () => {
          const until = async (f, ms = 110000) => {
            const t = Date.now();
            while (!(await f())) {
              if (Date.now() - t > ms) throw new Error("timeout: " + f);
              await new Promise(r => setTimeout(r, 100));
            }
          };
          await until(() => Services.wm.getMostRecentWindow("mail:3pane")?.gTabmail?.currentAbout3Pane?.threadTree);
          const win = Services.wm.getMostRecentWindow("mail:3pane");
          win.resizeTo(1400, 1000);
          const a3 = win.gTabmail.currentAbout3Pane;
          await until(() => a3.folderPane && a3.paneLayout);
          const root = MailServices.accounts.localFoldersServer.rootFolder;
          const inbox = root.getChildNamed("Inbox");
          if (unified) {
            for (const srv of MailServices.accounts.allServers) {  // parse each mbox first
              const ib = srv.rootFolder.getChildNamed("Inbox");
              if (!ib) continue;
              a3.displayFolder(ib.URI);
              await until(() => a3.gDBView && a3.gDBView.rowCount >= 5);
            }
            a3.folderPane.activeModes = ["smart"];
            const smartURI = "mailbox://nobody@smart%20mailboxes/Inbox";
            await until(() => MailServices.folderLookup.getFolderForURL(smartURI));
            a3.displayFolder(smartURI);
          } else {
            a3.displayFolder(inbox.URI);
          }
          await until(() => a3.gViewWrapper?.dbView && a3.gViewWrapper.dbView.rowCount >= 5
                            && (!unified || a3.threadTree.classList.contains("is-unified")));
          if (arguments[1]) {
            a3.gViewWrapper.showThreaded = true;
            await until(() => a3.gViewWrapper.showThreaded);
            a3.gViewWrapper.dbView.doCommand(Ci.nsMsgViewCommandType.expandAll);
            await new Promise(r => setTimeout(r, 500));
          }
          done({ rows: a3.gDBView.rowCount, rowsAttr: a3.threadTree.getAttribute("rows") });
        })().catch(e => done({ error: String(e) }));
        """,
        [args.unified, args.threaded], async_=True, timeout_ms=120000,
    )
    print("setup:", setup)
    if "error" in setup:
        sys.exit(2)

    SNAP = r"""
      const a3 = Services.wm.getMostRecentWindow("mail:3pane").gTabmail.currentAbout3Pane;
      const out = [];
      for (const tr of a3.threadTree.table.body.children) {
        if (tr.index === undefined || tr.hidden) continue;
        const cell = (sel, col) => tr.querySelector(sel)?.textContent
          ?? tr.querySelector(`td.${col}`)?.textContent;
        out.push({ i: tr.index, sender: cell(".sender", "correspondentcol-column") ?? cell(".sender", "sendercol-column"),
                   subject: cell(".subject", "subjectcol-column") });
      }
      return { rowCount: a3.gDBView.rowCount, rows: out.sort((x, y) => x.i - y.i) };
    """
    DELETE = r"""
      const done = arguments[arguments.length - 1];
      const a3 = Services.wm.getMostRecentWindow("mail:3pane").gTabmail.currentAbout3Pane;
      const before = a3.gDBView.rowCount;
      const want = arguments[0];
      let target = 0;
      if (want) {
        for (let i = 0; i < a3.gDBView.rowCount; i++) {
          try { if (a3.gDBView.getMsgHdrAt(i).mime2DecodedSubject == want) { target = i; break; } } catch (e) {}
        }
      }
      a3.threadTree.selectedIndex = target;
      a3.commandController.doCommand("cmd_delete");
      const t = Date.now();
      (function wait() {
        if (a3.gDBView.rowCount < before) {
          // let the tree process the change and paint twice
          a3.requestAnimationFrame(() => a3.requestAnimationFrame(() => setTimeout(() => done(true), 300)));
        } else if (Date.now() - t > 15000) done(false);
        else setTimeout(wait, 50);
      })();
    """

    import re

    def num(s):
        m_ = re.search(r"(\d\d)", s or "")
        return m_.group(1) if m_ else None

    def check(label):
        snap = m.js(SNAP)
        bad = [r for r in snap["rows"] if num(r["sender"]) != num(r["subject"]) or not (r["sender"] or "").strip()]
        shown = ", ".join(f'{r["i"]}:{r["sender"]}|{r["subject"]}' for r in snap["rows"][:5])
        print(f"{label}: rowCount={snap['rowCount']} visible={len(snap['rows'])} first: {shown}")
        if bad:
            print(f"  STALE {len(bad)} rows, e.g. " + "; ".join(f'row {r["i"]}: sender={r["sender"]!r} subject={r["subject"]!r}' for r in bad[:4]))
        return not bad

    time.sleep(1.5)  # let add-ons that rebuild the list (Triage) finish refilling rows
    ok = check("before")
    for k in range(args.deletes):
        if not m.js(DELETE, [args.delete_subject], async_=True):
            print("delete did not complete"); sys.exit(2)
        ok = check(f"after delete {k + 1}") and ok
    print("RESULT:", "GREEN (rows consistent)" if ok else "RED (stale rows after delete)")
    code = 0 if ok else 1
finally:
    if m and not args.keep:
        m.quit()
    if not args.keep:
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
sys.exit(code)
