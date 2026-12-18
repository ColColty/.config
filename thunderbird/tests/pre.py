"""Shared JS helpers for the Triage tests."""
PRE = """
const done = arguments[arguments.length - 1];
const sleep = ms => new Promise(r => setTimeout(r, ms));
const w = Services.wm.getMostRecentWindow('mail:3pane');
const a3 = w.gTabmail.currentAbout3Pane;
const root = MailServices.accounts.localFoldersServer.rootFolder;
const th = [...root.subFolders].find(f => f.name == 'To Handle');
const subj = i => a3.gDBView.getMsgHdrAt(i).mime2DecodedSubject;
const subjects = () => { const o = []; for (let i = 0; i < a3.gDBView.rowCount; i++) o.push(subj(i)); return o; };
const hdrBySubject = s => { for (const srv of MailServices.accounts.allServers) { let ib; try { ib = srv.rootFolder.getChildNamed('Inbox'); } catch (e) { continue; } if (!ib) continue; for (const h of ib.messages) if (h.mime2DecodedSubject == s) return h; } return null; };
const kw = s => hdrBySubject(s)?.getStringProperty('keywords') ?? null;
const run = f => f().then(done, e => done('ERR ' + e + ' ' + e.stack));
"""
