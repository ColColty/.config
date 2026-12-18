"""Feedback loop: after a message that was auto-saved as a draft is sent, is the draft removed?

Throwaway profile (never the real one), a local SMTP sink, drafts in Local Folders/Drafts.
Exit code 1 = draft left behind (RED).

  python3 -I repro_draft.py [--undo] [--background] [--keep]
"""
import argparse
import json
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import threading

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from marionette import Marionette  # noqa: E402

TB = "/Applications/Thunderbird.app/Contents/MacOS/thunderbird"
REPO = pathlib.Path(os.environ.get("TB_REPO", pathlib.Path(__file__).resolve().parent.parent))
PORT = 2829
SMTP_PORT = 2526

ap = argparse.ArgumentParser()
ap.add_argument("--undo", action="store_true")
ap.add_argument("--background", action="store_true")
ap.add_argument("--undo-src", default=None, help="undo-send add-on source dir")
ap.add_argument("--keep", action="store_true")
ap.add_argument("--big", type=int, default=0, help="attach a file of N MB so a draft save is slow")
ap.add_argument("--undo-delay", type=int, default=None, help="countdown seconds in the test copy (0 = save outlasts it)")
ap.add_argument("--overlap", action="store_true", help="press Send while an autosave is still in flight")
args = ap.parse_args()

# --- minimal SMTP sink
received = []


def smtp_client(conn):
    f = conn.makefile("rb")
    w = lambda s: conn.sendall((s + "\r\n").encode())
    w("220 sink")
    data = False
    buf = []
    for raw in f:
        line = raw.decode("utf-8", "replace").rstrip("\r\n")
        if data:
            if line == ".":
                data = False
                received.append("\n".join(buf))
                buf = []
                w("250 ok")
            else:
                buf.append(line)
            continue
        cmd = line[:4].upper()
        if cmd in ("EHLO", "HELO"):
            conn.sendall(b"250-sink\r\n250 8BITMIME\r\n")
        elif cmd == "DATA":
            data = True
            w("354 go")
        elif cmd == "QUIT":
            w("221 bye")
            break
        else:
            w("250 ok")
    conn.close()


srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", SMTP_PORT))
srv.listen()
threading.Thread(target=lambda: [threading.Thread(target=smtp_client, args=(srv.accept()[0],), daemon=True).start() for _ in iter(int, 1)], daemon=True).start()

prof = pathlib.Path("/tmp/tbdebug-draft-profile")
shutil.rmtree(prof, ignore_errors=True)
(prof / "Mail/Local Folders").mkdir(parents=True)
(prof / "Mail/Local Folders/Inbox").write_text("")
(prof / "Mail/Local Folders/Drafts").write_text("")

prefs = {
    "marionette.port": PORT,
    "mail.provider.suppress_dialog_on_startup": True,
    "mail.spotlight.firstRunDone": True,
    "mail.shell.checkDefaultClient": False,
    "mail.shell.checkDefaultMail": False,
    "mailnews.start_page.enabled": False,
    "datareporting.policy.dataSubmissionPolicyBypassNotification": True,
    "app.update.disabledForTesting": True,
    "xpinstall.signatures.required": False,
    "extensions.autoDisableScopes": 0,
    "mail.accountmanager.accounts": "account1",
    "mail.accountmanager.localfoldersserver": "server1",
    "mail.accountmanager.defaultaccount": "account1",
    "mail.account.account1.server": "server1",
    "mail.account.account1.identities": "id1",
    "mail.server.server1.type": "none",
    "mail.server.server1.hostname": "Local Folders",
    "mail.server.server1.name": "Local Folders",
    "mail.server.server1.userName": "nobody",
    "mail.server.server1.directory-rel": "[ProfD]Mail/Local Folders",
    "mail.identity.id1.useremail": "me@example.test",
    "mail.identity.id1.fullName": "Me",
    "mail.identity.id1.valid": True,
    "mail.identity.id1.smtpServer": "smtp1",
    "mail.identity.id1.fcc": False,
    "mail.identity.id1.draft_folder": "mailbox://nobody@Local%20Folders/Drafts",
    "mail.identity.id1.compose_html": False,
    "mail.smtpservers": "smtp1",
    "mail.smtp.defaultserver": "smtp1",
    "mail.smtpserver.smtp1.hostname": "127.0.0.1",
    "mail.smtpserver.smtp1.port": SMTP_PORT,
    "mail.smtpserver.smtp1.authMethod": 1,
    "mail.smtpserver.smtp1.try_ssl": 0,
    "mailnews.sendInBackground": args.background,
    "mailnews.show_send_progress": False,
    "mail.warn_on_send_accel_key": False,
    "mailnews.message_warning_size": 2000000000,
}
(prof / "user.js").write_text("".join(f'user_pref("{k}", {json.dumps(v)});\n' for k, v in prefs.items()))
if args.undo:
    import zipfile
    (prof / "extensions").mkdir()
    src = pathlib.Path(args.undo_src) if args.undo_src else REPO / "addons/undo-send"
    with zipfile.ZipFile(prof / "extensions/undo-send-10s@local.xpi", "w") as z:
        for f in sorted(src.rglob("*")):
            if not f.is_file():
                continue
            data = f.read_bytes()
            if f.name == "background.js" and args.undo_delay is not None:
                data = data.replace(b"const DELAY_S = 10;", f"const DELAY_S = {args.undo_delay};".encode())
                assert f"DELAY_S = {args.undo_delay}".encode() in data
            z.writestr(f.relative_to(src).as_posix(), data)

if args.big:
    with open("/tmp/tbdebug-big.bin", "wb") as f:
        f.write(os.urandom(args.big * 1024 * 1024))
proc = subprocess.Popen(
    [TB, "--marionette", "--no-remote", "--profile", str(prof)],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    env={**os.environ, "MOZ_MARIONETTE": "1", "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS": "1"},
)
m = None
code = 2
try:
    m = Marionette(PORT)
    res = m.js(
        r"""
        const done = arguments[arguments.length - 1];
        (async () => {
          const log = [];
          const until = async (f, ms = 60000) => {
            const t = Date.now();
            while (!(await f())) {
              if (Date.now() - t > ms) throw new Error("timeout: " + f);
              await new Promise(r => setTimeout(r, 100));
            }
          };
          await until(() => Services.wm.getMostRecentWindow("mail:3pane")?.gTabmail?.currentAbout3Pane);
          const root = MailServices.accounts.localFoldersServer.rootFolder;
          const drafts = root.getChildNamed("Drafts");
          drafts.setFlag(Ci.nsMsgFolderFlags.Drafts);
          const count = () => [...drafts.messages].length;
          const identity = MailServices.accounts.getIdentity("id1");

          const params = Cc["@mozilla.org/messengercompose/composeparams;1"].createInstance(Ci.nsIMsgComposeParams);
          const fields = Cc["@mozilla.org/messengercompose/composefields;1"].createInstance(Ci.nsIMsgCompFields);
          fields.to = "them@example.test";
          fields.subject = "Draft test";
          fields.body = "first version\n";
          params.composeFields = fields;
          params.identity = identity;
          params.format = Ci.nsIMsgCompFormat.PlainText;
          params.type = Ci.nsIMsgCompType.New;
          MailServices.compose.OpenComposeWindowWithParams(null, params);
          let cw;
          await until(() => (cw = Services.wm.getMostRecentWindow("msgcompose")) && cw.gMsgCompose && cw.gMsgCompose.editor && cw.document.readyState == "complete");
          await new Promise(r => setTimeout(r, 1500));

          if (arguments[1]) {
            const a = Cc["@mozilla.org/messengercompose/attachment;1"].createInstance(Ci.nsIMsgAttachment);
            a.url = Services.io.newFileURI((() => { const f = Cc["@mozilla.org/file/local;1"].createInstance(Ci.nsIFile); f.initWithPath("/tmp/tbdebug-big.bin"); return f; })()).spec;
            a.name = "big.bin";
            await cw.AddAttachments([a]);
          }
          // autosave like the 5-minute timer does
          cw.gContentChanged = true;
          await cw.AutoSave();
          await until(() => count() == 1 && cw.gMsgCompose.compFields.draftId);
          log.push("after autosave: drafts=" + count() + " draftId=" + cw.gMsgCompose.compFields.draftId);

          const closed = new Promise(r => {
            const t = setInterval(() => { if (cw.closed) { clearInterval(t); r(); } }, 100);
          });
          if (arguments[0]) {
            // the next autosave is still being saved when Send is pressed
            cw.gContentChanged = true;
            const t0 = Date.now();
            cw.AutoSave().then(() => log.push("in-flight autosave took " + (Date.now() - t0) + " ms"));
            log.push("autosave in flight: " + cw.gSaveOperationInProgress);
          } else {
            cw.gContentChanged = true;
          }
          const timerBefore = !!cw.gAutoSaveTimeout;
          cw.goDoCommand("cmd_sendNow");
          if (arguments[2]) {
            await new Promise(r => setTimeout(r, 3000));
            log.push(`autosave timer before send: ${timerBefore}, during hold: ${!!cw.gAutoSaveTimeout}`);
          }
          await Promise.race([closed, new Promise(r => setTimeout(r, 40000))]);
          log.push("compose closed: " + cw.closed);
          await new Promise(r => setTimeout(r, 4000));
          const left = [...drafts.messages].map(h => h.subject);
          log.push("drafts after send: " + left.length);
          done({ log, left: left.length });
        })().catch(e => done({ error: String(e) + "\n" + e.stack }));
        """,
        [args.overlap, args.big, args.undo], async_=True, timeout_ms=300000,
    )
    print(json.dumps(res, indent=1))
    print("SMTP messages received:", len(received))
    if "error" in res:
        code = 2
    else:
        code = 1 if res["left"] else 0
        print("RED: draft left behind" if code else "GREEN: draft removed")
finally:
    if m:
        try:
            m.close()
        except Exception:
            pass
    if not args.keep:
        proc.terminate()
        try:
            proc.wait(20)
        except Exception:
            proc.kill()
sys.exit(code)
