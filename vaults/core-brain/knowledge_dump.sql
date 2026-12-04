BEGIN TRANSACTION;
CREATE TABLE IF NOT EXISTS catatan (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    repo TEXT, judul TEXT UNIQUE, teks TEXT, hash TEXT,
    skor_akses INTEGER DEFAULT 1,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS mind_map (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    induk TEXT, hubungan TEXT, cabang TEXT, repo TEXT,
    bobot INTEGER DEFAULT 1,
    UNIQUE(induk, hubungan, cabang)
);
INSERT INTO catatan (repo, judul, teks, hash, skor_akses, updated_at) VALUES ('catatan-pribadi', 'RAG via groq', 'RAG dipelajari via groq.', NULL, 6, '2026-12-04 13:02:00');
INSERT INTO catatan (repo, judul, teks, hash, skor_akses, updated_at) VALUES ('kerja', 'proyek-alpha', '

### Proyek Alpha
Catatan #alpha [[RAG]]

### Proyek Alpha
Catatan #alpha [[RAG]]

### Proyek Alpha
Catatan #alpha [[RAG]]

### Proyek Alpha
Catatan #alpha [[RAG]]

### Proyek Alpha
Catatan #alpha [[RAG]]', 'd80138c17f5a069fd07d978fa3aea2c90f51de666462156cd404f95d4e6b4e18', 1, '2026-12-04 13:02:03');
INSERT INTO catatan (repo, judul, teks, hash, skor_akses, updated_at) VALUES ('catatan-pribadi', 'rag-via-groq', '

### RAG via groq
RAG dipelajari via groq.', 'f1bfc6c8de6e1c7c42ecb0bde465c2fb4bc5900e0e15a38f2b262441f0dc4ea0', 1, '2026-12-04 13:02:03');
INSERT INTO catatan (repo, judul, teks, hash, skor_akses, updated_at) VALUES ('catatan-pribadi', 'jahil', '

### Jahil
coba path traversal', 'e54b92539a6e1b072db172bdb114241c94ec53040cc6be9ef25a97e1406ad363', 1, '2026-12-04 13:02:03');
INSERT INTO mind_map (induk, hubungan, cabang, repo, bobot) VALUES ('proyek-alpha', 'terkait', 'RAG', 'kerja', 2);
INSERT INTO mind_map (induk, hubungan, cabang, repo, bobot) VALUES ('proyek-alpha', 'terkait', 'alpha', 'kerja', 2);
COMMIT;
