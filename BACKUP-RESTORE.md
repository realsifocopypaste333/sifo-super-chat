# Backup: Karaoke TTS — Stable Two-Line Professional Layout

## Identitas backup

- Backup branch: `backup/karaoke-pro-stable-lines-2026-12-06`
- Source branch: `ui/playcanvas-web-ui`
- Source commit: `1aab8445be2248b099b197a77103e26446da8805`
- Created: 2026-12-06
- Main file containing the karaoke UI and playback controller:
  `brain_app/templates/brain_app/index.html`

This backup is a known-good source snapshot of the Karaoke TTS two-line layout, taken after the lyric-line stability correction and before adding the selectable TTS engine feature.

## What this backup contains

1. A fixed two-row karaoke viewport. It does not show a third preview row.
2. A complete lyric phrase on the active row, with the next phrase on the second row.
3. The active word is highlighted in place; words do not make the entire lyric line slide or rebuild on every word.
4. The lyric window advances when playback crosses into the next measured lyric line.
5. Smooth word-progress highlighting synchronized to the audio animation loop.
6. Pause, resume, stop, seek, volume, and playback-speed handling.
7. Reflow of lyric rows when the display is resized.
8. Unicode-aware offsets between Piper's timeline and the source text.

## Restore the karaoke template only

Run these commands from the repository directory. This restores the complete template file from this backup; it does not restore other project files.

```bash
git fetch origin
git diff HEAD -- brain_app/templates/brain_app/index.html > /tmp/sifo-karaoke-template-before-restore.patch
git restore --source=origin/backup/karaoke-pro-stable-lines-2026-12-06 --staged --worktree -- brain_app/templates/brain_app/index.html
sudo systemctl restart sifo-super-chat
```

The current template diff is saved to `/tmp/sifo-karaoke-template-before-restore.patch` before the restore. Review that patch if you need to reapply local work later.

## Inspect the backup without changing the working tree

```bash
git fetch origin
git show origin/backup/karaoke-pro-stable-lines-2026-12-06:brain_app/templates/brain_app/index.html
```

## Create a separate working branch from the complete backup

This keeps the current branch pointer unchanged. Commit or stash local changes first if Git reports that the working tree would be overwritten.

```bash
git fetch origin
git switch -c restore/karaoke-pro-stable-lines-2026-12-06 origin/backup/karaoke-pro-stable-lines-2026-12-06
sudo systemctl restart sifo-super-chat
```

## Important notes

- This is a Git source backup, not a backup of user databases, model files, voice assets, or runtime configuration.
- It does not include the later TTS engine selector/backend integration.
- Do not use `git reset --hard` or `git clean -fd` as a routine restore method; those commands can discard unrelated local work and data.
- The application service name used by this project is `sifo-super-chat.service`.
