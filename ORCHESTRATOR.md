# SIFO Git + SQLite Orchestrator

## Storage contract

- `vaults/<repo>/**/*.md` is the durable source for Markdown knowledge.
- `vaults/skills/*.json` is the durable source for skill definitions.
- `vaults/berkas/*` is the durable source for uploaded file bytes.
- `vaults/core-brain/brain.sqlite3.7z` is the canonical, verified SQLite online-backup snapshot committed with Git. The archive contains `brain.sqlite3`, including operational tables and the `sqlite-vec` virtual table when the installed extension supports SQLite backup. Compression uses LZMA2 level 5, a 16 MiB dictionary, one thread and non-solid mode.
- SQLite `catatan`, FTS5 and sqlite-vec are runtime indexes. Markdown identity is `(repo, relative_path)`, so duplicate names such as `README.md` in different repositories no longer collide.
- `snapshot-manifest.json` records the 7-Zip archive hash, the uncompressed SQLite hash, compression settings, snapshot time and table row counts. Restore verifies the archive and extracted database before replacing the live database.

Git remotes are deliberately not pulled or pushed automatically. A remote pull can change or delete local knowledge and can introduce conflicts; remote synchronization must be an explicit operator action.

The application source repository must not carry live SQLite databases, WAL/SHM files,
or full `brain.sqlite3.7z` recovery archives. Those are runtime/user data and belong
only in the local core-brain vault repository or a separately protected backup.
The source-tree `knowledge_dump.sql` is a legacy partial export; the restore command
does not use it as a verified full-database recovery source. A valid restore point
exists only after a complete online snapshot has been compressed, integrity-tested,
hashed, and committed together with its matching manifest in the core-brain vault.


## Commands

Run from the project directory with the virtual environment active:

```bash
python manage.py sifo_orchestrator check
python manage.py sifo_orchestrator recover
python manage.py sifo_orchestrator status
python manage.py sifo_orchestrator sync
python manage.py sifo_orchestrator snapshot
python manage.py sifo_orchestrator rebuild-index
```

Jika model embedding diganti ke model dengan dimensi berbeda, set `EMBEDDING_DIM` sesuai output model, hentikan web workers, lalu jalankan migrasi vektor khusus (semua embedding dibuat dan diverifikasi sebelum tabel lama diganti):

```bash
python manage.py sifo_orchestrator rebuild-vector-dimension
```

Restore is destructive and requires explicit confirmation. Stop the web worker first so no request writes to the database during restore. The restore command preserves the current database as `brain.db.pre-restore-*` where possible, and retains a byte-for-byte copy if the live database is already damaged:

```bash
sudo systemctl stop sifo-super-chat
python manage.py sifo_orchestrator restore --yes
sudo systemctl start sifo-super-chat
```

## Consistency and recovery

1. Markdown, skill JSON and upload bytes are committed to their own local Git repositories first.
2. SQLite indexes are updated transactionally. A failed embedding leaves the previous indexed row intact and is reported as a sync failure.
3. The final SQLite snapshot is committed to `vaults/core-brain` after sync.
4. If SQLite indexes are damaged, run `sync` to reconstruct Markdown, skills and upload metadata, then `rebuild-index` to regenerate FTS5 and vector indexes.
5. If the operational database itself must be restored, use `restore --yes` from a trusted snapshot.

## Important limitations

- The snapshot is local Git versioning, not an off-site backup. Push the vault repositories to a private remote or back up the whole `vaults/` directory separately if off-device disaster recovery is required.
- Embedding rebuild requires the configured Ollama embedding model to be available and to return exactly `EMBEDDING_DIM` values. The default is 768 for the configured `nomic-embed-text` model.
- Do not change the embedding model/dimension without planning a full vector-index rebuild.
- Python skill execution and `CLI_MODE=open` execute with the operating-system permissions of the SIFO process. They are not a security sandbox. Keep CLI disabled/restricted unless you trust all users and skill definitions.
- Git does not automatically sync to a remote. Local commits are not proof of off-device backup.
