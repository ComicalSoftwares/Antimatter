# Fixes

Checked: all src/*.py compile; git status/diff commands tried on a scratch repo.
NOT tested: the app itself was never run (PyQt6 unavailable).

## Fixed
- Editor: undo no longer wipes an opened file; Replace All handles backslashes and is one undo step; Cut label; tab Backspace; small touchpad scrolls; Ctrl+/ does nothing in Markdown.
- Files: New File and Rename no longer overwrite; line endings kept; open tabs follow rename/delete; closing order; closed tabs are deleted.
- Sidebar: empty-space actions use the project root; dismissing the menu does nothing; sidebar shows for a command-line folder.
- Run quotes paths; file dialogs show extensionless files; pywinpty is Windows-only.
- Terminal: Ctrl+W/R/N/B/F reach the shell; Select All copies history; Enter restarts an exited shell; UTF-8 split across reads.
- Discord retries after a failed connect.
- Issues: lints unsaved text; reports ruff failures.
- Frozen builds look for ruff/pylsp on PATH.
- Git: staged vs unstaged, renames, non-ASCII names, untracked diffs, current branch, clearer non-repo error.

## Still open
- Push/pull and ruff still block the UI.
- Each tab still has its own LSP thread and pylsp process (check that closed tabs end their thread).
- Missing features and untranslated strings were not touched.

## Added (not run or tested)
Edit menu, Go to Line (Ctrl+L), Quick Open (Ctrl+P), project search (Ctrl+Shift+F),
Markdown preview (Ctrl+Shift+M), auto-pairing, session restore, external-change
prompt, F5 saves and runs the current .py tab. New strings are English only.

Also: split view, auto-save (off by default), encoding and line-ending choice,
pdb debugging in the terminal, terminal restart in the project folder.

Also: light theme (some dialogs and the terminal may stay dark), F9 breakpoints for pdb.

Also: graphical pdb window (step buttons, variables), new menu labels translated
(machine-written, needs native review).

## Not done
Older strings still identical to English; dialog messages in features.py; gutter breakpoint markers.
