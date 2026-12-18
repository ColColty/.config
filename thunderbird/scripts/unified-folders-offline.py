#!/usr/bin/env python3
"""Make Thunderbird's unified folders (Inbox, Drafts, Sent, Archives, Junk, Trash) search the
local copies of your mail instead of searching every IMAP server online.

Why: Thunderbird creates them with "Search Online" on. With several IMAP accounts, one server
search can hang forever; the unified view then stays in "update batch" mode and stops redrawing,
so after a delete or a new email each row keeps showing the previous email's sender/subject.

Run with Thunderbird CLOSED:   python3 -I unified-folders-offline.py
Profile: TB_PROFILE=/path/to/profile, else the default one from profiles.ini.
"""
import configparser
import os
import pathlib
import shutil
import subprocess
import sys


def default_profile():
    if os.environ.get("TB_PROFILE"):
        return pathlib.Path(os.environ["TB_PROFILE"]).expanduser()
    base = pathlib.Path.home() / "Library/Thunderbird"
    ini = configparser.ConfigParser()
    ini.read(base / "profiles.ini")
    for section in ini.sections():
        if section.startswith("Install") and ini[section].get("Default"):
            return base / ini[section]["Default"]
    sys.exit("No Thunderbird profile found (set TB_PROFILE=/path/to/profile)")


if subprocess.run(["pgrep", "-x", "thunderbird"], capture_output=True).returncode == 0:
    sys.exit("Thunderbird is running: quit it first.")

dat = default_profile() / "virtualFolders.dat"
lines = dat.read_text(encoding="utf-8").splitlines()
changed, in_smart = 0, False
for i, line in enumerate(lines):
    if line.startswith("uri="):
        in_smart = line.startswith("uri=mailbox://nobody@smart%20mailboxes/")
    elif in_smart and line == "searchOnline=true":
        lines[i] = "searchOnline=false"
        changed += 1
if changed:
    shutil.copy2(dat, dat.with_suffix(".dat.bak"))
    dat.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"{changed} unified folder(s) switched to local search" + (f" (backup: {dat.name}.bak)" if changed else ""))
