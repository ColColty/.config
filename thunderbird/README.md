# Thunderbird

Modern, minimal look for Thunderbird 161/162 on macOS: Gmail-style rounded message list,
pill search, coloured duotone icons, card-style compose window.

## Files

| File | What it is |
|------|------------|
| `chrome/userChrome.css` | [thunderbird-modern-theme](https://github.com/AndresGB1/thunderbird-modern-theme) by AndresGB1 (MIT, see `LICENSE-modern-theme`), plus local tweaks at the end (`AJUSTES LOCALES` block) |
| `chrome/userContent.css` | Same theme: message-content styles (reply quotes, etc.) |
| `user.js` | Prefs: enable custom CSS, blank start page, sender names without addresses |
| `install.sh` | Symlinks the CSS into the default profile and copies `user.js` |

### Local tweaks (end of `userChrome.css`)

- Subject no longer clipped on the left in cards view.
- Clear hierarchy: sender (semibold) > subject (regular, dimmer) > date (small, grey).
- Dark mode: read rows recede; unread rows get bold text, a blue date, a blue dot before the
  sender and an accent bar on the left edge.
- No per-account marker in the list, no Gmail "important" chevron (star only).
- Thread replies indented with a thin line instead of the dot/line drawn over the star.

## Install

```bash
./thunderbird/install.sh          # then restart Thunderbird
./thunderbird/install.sh remove   # undo
```

Then in Thunderbird:
- Message list display options → **Cards view**; **View → Layout → Vertical View**.
- Folder pane **⋯** → **Folder Modes → Unified Folders** for one inbox across accounts.
- **View → Toolbars → Status Bar** off.

## Add-ons used alongside

- [Thunderbird Conversations](https://addons.thunderbird.net/thunderbird/addon/gmail-conversation-view/)
  (Gmail-style threads; latest message expanded). Optional Gmail look: run
  `conversations/parchar.py` from the upstream theme repo with Thunderbird closed.
- [Send Later](https://addons.thunderbird.net/thunderbird/addon/send-later-3/) (scheduled sending).

## Not in this repo (personal)

Account settings, identities, signatures and account colours live in the profile's `prefs.js`
and `folderTree.json`. They contain addresses, so they are not committed.
