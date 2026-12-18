#!/usr/bin/env python3
"""Make Thunderbird Conversations' bottom Reply / Reply all / Reply to list buttons open the normal
Thunderbird reply window (signature, Undo Send, full editor) instead of the inline quick-reply box.

Run with Thunderbird CLOSED, after thunderbird-modern-theme/conversations/parchar.py (re-run both
if Conversations updates itself).
    python3 -I conversations-full-reply.py            apply
    python3 -I conversations-full-reply.py --check    only report whether it is applied
"""
import io
import json
import pathlib
import subprocess
import sys
import zipfile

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


PROFILE = default_profile()
XPI = PROFILE / "extensions" / "gconversation@xulforum.org.xpi"
MARKER = "full-reply-window.txt"
FILE = "content/stub.bundle.js"

OLD = '''  function expand(event) {
    if (event.currentTarget.classList.contains("replyList")) {
      return dispatch(quickReplyActions.expand({ id, type: "replyList" }));
    }
    if (event.currentTarget.classList.contains("replyAll")) {
      return dispatch(quickReplyActions.expand({ id, type: "replyAll" }));
    }
    return dispatch(quickReplyActions.expand({ id, type: "reply" }));
  }'''

NEW = '''  function expand(event) {
    // [full-reply-window] Open Thunderbird's normal reply window (signature, Undo Send) instead
    // of the inline quick-reply box. Same call as the message header's Reply button and Cmd+R.
    let type = "reply";
    if (event.currentTarget.classList.contains("replyList")) {
      type = "replyList";
    } else if (event.currentTarget.classList.contains("replyAll")) {
      type = "replyAll";
    }
    return messageUtils/* messageUtils */.B.replyMessage(id, event.shiftKey, type);
  }'''


def main():
    with zipfile.ZipFile(XPI) as z:
        files = {i.filename: z.read(i.filename) for i in z.infolist() if not i.is_dir()}
    if MARKER in files:
        print("Already applied.")
        return
    if "--check" in sys.argv:
        print("Not applied.")
        return
    if subprocess.run(["pgrep", "-x", "thunderbird"], capture_output=True).returncode == 0:
        sys.exit("Thunderbird is running: quit it first.")
    if "tema-moderno.txt" not in files:
        sys.exit("Run thunderbird-modern-theme/conversations/parchar.py first.")

    text = files[FILE].decode("utf-8")
    if text.count(OLD) != 1:
        sys.exit(f"Expected the quick-reply expand() block once in {FILE}, found {text.count(OLD)}. Nothing changed.")
    files[FILE] = text.replace(OLD, NEW).encode("utf-8")

    manifest = json.loads(files["manifest.json"])
    parts = manifest["version"].split(".")
    parts[-1] = str(int(parts[-1]) + 1)  # 4.3.18.1 -> 4.3.18.2 so Thunderbird reloads it
    manifest["version"] = ".".join(parts)
    files["manifest.json"] = json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")
    files[MARKER] = b"Bottom reply buttons open the normal reply window (conversations-full-reply.py).\n"

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files, key=lambda n: (n != "manifest.json", n)):
            z.writestr(name, files[name])
    tmp = XPI.with_suffix(".tmp")
    tmp.write_bytes(buf.getvalue())
    tmp.replace(XPI)
    print(f"Applied: Conversations {manifest['version']}.")


if __name__ == "__main__":
    main()
