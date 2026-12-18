# Thunderbird

Thunderbird 161/162 on macOS, set up as a keyboard-driven triage inbox:
a Gmail-style theme, a **To Handle** list with Settle / Remind me / Working-on-it, Vim keys,
a 10-second Undo Send, and a few fixes for problems found along the way.

## Install

```bash
./thunderbird/install.sh          # then quit (⌘Q) and reopen Thunderbird; enable the add-ons it asks about
./thunderbird/install.sh remove   # undo
```

`install.sh` symlinks `chrome/*.css` into the default profile, copies `user.js`, and zips each
`addons/<name>/` into the profile. The add-ons are unsigned and local, so Thunderbird asks once
to enable each one. `TB_PROFILE=/path/to/profile` picks another profile.

Then, with Thunderbird closed:

```bash
python3 -I thunderbird/scripts/unified-folders-offline.py   # see "Unified inbox stops redrawing"
```

In Thunderbird: message list display options → **Cards view**; **View → Layout → Vertical View**.

## What's here

| Path | What it is |
|------|------------|
| `chrome/userChrome.css` | [thunderbird-modern-theme](https://github.com/AndresGB1/thunderbird-modern-theme) by AndresGB1 (MIT, `LICENSE-modern-theme`) + local tweaks at the end (`AJUSTES LOCALES` block) |
| `chrome/userContent.css` | Same theme: message-content styles |
| `user.js` | Prefs (custom CSS on, names-only senders, background send, no calendar reminders, 4 spelling dictionaries) |
| `addons/triage/` | **Triage (To Handle)**: folder, row buttons, keys, left-bar buttons (privileged add-on) |
| `addons/undo-send/` | **Undo Send (10s)**: holds every sent email for 10 s; never lets a send overlap a draft save (small privileged API) |
| `scripts/unified-folders-offline.py` | Switch the unified folders to local search (fix below) |
| `scripts/conversations-full-reply.py` | Make the Thunderbird Conversations bottom Reply buttons open the normal reply window |
| `tests/` | Throwaway-profile test harness (Marionette): `repro.py`, `repro_draft.py` + `test_triage*.py` |

### Theme tweaks (`AJUSTES LOCALES` in `userChrome.css`)

- Subjects no longer clipped on the left; sender > subject > date hierarchy.
- Dark mode: read rows recede; unread rows get bold text, a blue dot, a blue date and an accent bar.
  A **collapsed thread with unread replies** gets the same unread style.
- Thread replies indented with a thin line; no account marker or Gmail "important" chevron.
- **Loading bar**: Thunderbird's status-bar progress meter becomes a thin sliding bar across the
  top of the window while mail is being fetched.

### Undo Send: leftover drafts

Thunderbird reuses one send object per compose window. If you press Send while an autosave is still
uploading (Gmail drafts can take 30 s+), the send takes it over and the newest draft is never
deleted. Background sending makes this easy to hit. During the 10 s hold the add-on pauses autosave,
and when the countdown ends it waits for any draft save still running (badge shows "…").
`tests/repro_draft.py --undo --undo-delay 0 --background --overlap --big 40` checks it.

### Triage (To Handle)

- **To Handle** (Local Folders, favourite): a saved search over the unified inbox's folders
  showing everything that is neither settled nor snoozed. Local search only.
- Hover a row (or use the keys) in any folder:

  | Key | Button | Action |
  |-----|--------|--------|
  | `S` | ✓ | **Settle**: leaves To Handle, stays in its inbox |
  | `R` | ⏰ | **Remind me**: 1 h / 3 h / tomorrow 9:00 / Monday 9:00, then it comes back marked "Back from snooze" (not unread) |
  | `W` | ⚡ | **Working on it** (toggle): orange label + bar, stays in To Handle |

  After Settle / Remind me / Working on it, the email right under it is selected **instantly**
  (the list rebuild happens afterwards). On a collapsed thread the action covers the whole
  thread; with several emails selected, all of them.
  `S`/`R`/`W` replace Thunderbird's star / mark-thread-read / watch-thread keys in the list.
- **Vim keys** in the list: `j`/`k`, `gg`/`G`, `Ctrl-d`/`Ctrl-u`, `l`/`h` expand/collapse thread.
  They move the highlight instantly, like the arrow keys; the email loads once you pause.
  `j`/`k`/`G` with nothing selected (or focus elsewhere in the window) jump into the list.
  They replace Thunderbird's `j` (junk) and `k` (kill thread) there.
- **Left bar** (under Mail/Contacts/Calendar): To Handle, Inbox (all accounts), and Folders
  (show/hide the folder column, hidden by default).
- State is stored as normal Thunderbird tags (`triage_settled`, `triage_snoozed`,
  `triage_working`, `triage_woke`), so it syncs over IMAP; snooze times are in
  `<profile>/triage-snoozes.json`.

## Problems found (and fixes)

- **Unified inbox stops redrawing** (after a delete each row shows the previous email's
  sender/subject; new mail doesn't shift rows): Thunderbird creates the unified folders with
  *Search Online* on. With several IMAP accounts one server search never finishes, the view stays
  in an update batch and ignores every change. Fix: `scripts/unified-folders-offline.py`
  (or uncheck *Search Online* in each unified folder's Properties).
- **Conversation view missing your own replies**: Conversations finds replies through the global
  search index; if an account's real Sent folder isn't subscribed in Thunderbird (iCloud:
  *Sent Messages*), they aren't indexed. Subscribe to it (account's **Subscribe…**) and point the
  identity's *Copies & Folders* at it.

## Tests

`tests/repro.py` starts a throwaway Thunderbird profile (fake emails, never your real profile)
with Marionette on port 2829; the `test_triage*.py` scripts drive it.

```bash
cd thunderbird/tests
python3 -I repro.py --theme --unified --two --triage --deletes 0 --keep && python3 -I test_triage.py
```

## Add-ons used alongside

- [Thunderbird Conversations](https://addons.thunderbird.net/thunderbird/addon/gmail-conversation-view/)
  (+ optional Gmail look: upstream theme's `conversations/parchar.py`, then `scripts/conversations-full-reply.py`)
- [Send Later](https://addons.thunderbird.net/thunderbird/addon/send-later-3/)

## Not in this repo (personal)

Accounts, identities, signatures, account colours and folder definitions live in the profile
(`prefs.js`, `folderTree.json`, `virtualFolders.dat`). They contain addresses, so they are not committed.
