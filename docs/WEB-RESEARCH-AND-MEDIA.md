# Web Research, Wikipedia & Media Search
## Web riset, Wikipedia & pencarian media

This guide describes the web-research and media-search behavior currently implemented in SIFO Super Chat. Search results depend on the external index, network access, provider availability, the page owner’s restrictions, and the content that is publicly reachable. A result is a lead to inspect, not an automatic guarantee that a fact is correct or that a player will be available.

Panduan ini menjelaskan perilaku riset web dan pencarian media yang saat ini diterapkan di SIFO Super Chat. Hasil pencarian bergantung pada indeks eksternal, koneksi internet, ketersediaan penyedia, pembatasan pemilik halaman, dan konten yang dapat diakses secara publik. Hasil pencarian adalah petunjuk untuk diperiksa, bukan jaminan bahwa fakta pasti benar atau pemutar pasti tersedia.

---

## 1. Web research and source pages

### What the direct research mode does

For a direct source lookup, write an explicit search/action and name a source or source type. Examples:

- `Search Ayumi Hamasaki on Wikipedia, Fandom/Wikia, Grokipedia, and official sources. Show the source pages.`
- `Research the history of [topic] on the web and compare Wikipedia with official sources.`
- `Find the latest information about [subject], check the official website and reliable references.`
- To inspect one specific page, paste its public HTTPS URL into chat.

The direct lookup recognises source terms such as Wikipedia/Wiki, Fandom/Wikia, Grokipedia, web/internet, news, references, and official websites when they appear with a search/research/check/read action or a question. A plain statement that only mentions “Wikipedia” may not be enough to request this direct retrieval path.

### Sources and retrieval flow

SIFO currently runs five complementary text searches in parallel:

1. The exact subject phrase.
2. The subject restricted to English Wikipedia (`en.wikipedia.org`).
3. Fandom/Wikia.
4. Grokipedia.
5. Official websites and official sources.

Each search asks the search backend for up to eight candidates. SIFO validates URLs, removes duplicates, scores relevance, sorts the results, and keeps up to ten relevant source pages for retrieval. The underlying DDGS search adapter tries its automatic backend and then a combined Bing/Brave/Google backend where available. Which search engine contributes a result can vary; SIFO does not promise that every engine or every named site will return a result.

SIFO then attempts to fetch the selected pages concurrently. A page may provide a readable text excerpt, a full HTML page, or an access/fetch error. The source panels are kept separate so that one website’s text is not silently blended into another website’s content. When available, the original downloaded HTML is stored in a temporary 7z research archive and shown through separate source previews.

### Wikipedia handling: original HTML versus API fallback

SIFO first attempts to retrieve the public article page normally. When an English or Indonesian Wikipedia article cannot provide usable HTML through that route, SIFO can call that wiki’s official MediaWiki Action API with `action=parse` and retain the rendered article fragment, including page structure such as headings, tables, links, and images.

This distinction matters:

- **Original-page retrieval:** the downloaded page HTML is retained for the source preview when available.
- **MediaWiki API fallback:** the page is reconstructed from the API’s parsed article HTML. It is identified as API-rendered; it is not byte-for-byte the original Wikipedia page HTML or the complete Wikipedia site chrome.
- **Other sites:** an inaccessible page may remain as a search-result excerpt with its URL and fetch status. SIFO does not bypass logins, paywalls, CAPTCHA, or a site’s access restrictions.

The direct source-retrieval path is designed to show source material. It does not itself claim that every result is authoritative and it is not the same as an AI-written synthesis. After inspecting the source panels, ask the AI to compare the sources, explain disagreements, or summarise the evidence.

### How to get more accurate research

1. **Name the subject precisely.** Include a full name, work title, spelling, edition, model number, season, or year where it matters.
2. **Name the evidence you need.** Ask for official pages, primary documents, publication dates, and independent corroboration.
3. **Check the page identity.** A search snippet can mention the right words while linking to the wrong person, product, edition, or event.
4. **Check dates separately.** Distinguish the date an event happened from the date an article was published or updated.
5. **Read the references.** Wikipedia is useful for orientation and its citations, but it is not a substitute for primary records. Fandom/Wikia pages may be community-maintained. Confirm important claims with the cited primary source and independent reliable sources.
6. **Ask for a comparison after retrieval.** For example: “Compare the claims from Wikipedia and the official source; list agreement, disagreement, and what remains unverified.”

### Suggested prompts

| Goal | Prompt |
|---|---|
| Biography | `Search [person] on Wikipedia, Fandom/Wikia, and the official website. Show each source separately.` |
| Current facts | `Find the latest [topic] information. Check publication dates and the date the event happened; prioritise official sources.` |
| Game / series information | `Research [exact title and edition] on Wikipedia, the official site, and the relevant Fandom wiki. Do not mix different editions.` |
| Compare sources | `Compare the source pages already shown. Separate confirmed facts, conflicting claims, and unknowns.` |
| Read one page | Paste the full public HTTPS URL, or write `Open https://example.com/page`. |

---

## 2. Video search — YouTube first

Use a direct media request such as:

- `Cari video Ayumi Hamasaki live 2000`
- `Search videos of [subject]`
- `Video [subject]`

SIFO’s **video** search is intentionally YouTube-first and YouTube-only for displayed video cards:

- `yt-dlp` is the primary YouTube search path and tries supported YouTube client profiles.
- If the primary result set is short or unavailable, SIFO can use the DuckDuckGo video/text index and Invidious/Piped search endpoints to discover additional **YouTube video IDs**.
- Invidious and Piped are discovery fallbacks only. They are not used as replacement video players.
- Video cards use the official YouTube embed URL. Each card also provides **Watch on YouTube / Tonton di YouTube** so the viewer can open the official watch page when embedding is blocked.

### Pages and limits

- One page contains up to **50 videos**.
- The conversation-level cap is **2,000 video cards** (up to 40 pages when every page is full).
- The result controls show the page number and **Previous 50 videos / 50 Video Sebelumnya** and **Next 50 videos / 50 Video Berikutnya** when those pages are available.
- Page 1 has no Previous button. The final/short page has no Next button.
- Selecting Previous or Next requests that page again and appends a new chat response; it does not remove earlier chat messages or replace them in place.

A page can contain fewer than 50 results, and the 2,000-card cap is a maximum rather than a promise that 2,000 matching videos exist. Search ordering and availability can change between requests.

### When a YouTube player says unavailable

1. Select **Watch on YouTube / Tonton di YouTube** below the player.
2. Check whether the video is private, removed, region-restricted, age-restricted, or has embedding disabled by its owner.
3. Try another result or a more specific query (artist + song/title + year/live/event).
4. Do not assume an embed error means the search failed: discovery and permission to embed/play are separate checks.

SIFO does not replace a blocked YouTube player with a PeerTube, Piped, or Invidious player in the video-search results. The official YouTube player can still refuse playback for reasons controlled by YouTube or the video owner.

---

## 3. Audio search — multiple platforms

Use an explicit audio/music request:

- `Cari audio Ayumi Hamasaki`
- `Cari lagu [song title]`
- `Search podcast [topic]`
- `Cari musik [artist] [album]`

Audio search is separate from the YouTube-only video-search mode. Depending on results and service availability, SIFO can discover and display playable audio/media from:

- YouTube
- Odysee
- Bilibili
- Vimeo
- Dailymotion
- PeerTube

The current chat workflow requests up to **12 audio results**. Cards are deduplicated, relevance-ranked within each source group, and ordered with YouTube first followed by the other supported platforms. A result is displayed only when its URL can be validated and mapped to a supported player. A source link is provided where the result contains a safe source URL.

Not every platform will return a match for every query. Some posts may require an account, be private, be removed, be region-restricted, or refuse embedding. A search result does not guarantee that its audio stream will remain playable.

---

## 4. Image search, local copies and 7z archive

Use a direct image request:

- `Cari gambar Ayumi Hamasaki`
- `Cari foto [person/event/place] [year]`
- `Search images of [subject]`

The current chat flow uses the web image index and expands the query into up to nine variants (the original phrase plus terms such as photos, images, gallery, pictures, portrait, event, collection, and wallpapers). It downloads candidate images to the SIFO server and validates them before showing the local copies.

### Current collection rules

- The normal chat request targets **201 valid, unique images**.
- The image helper supports an internal target up to **500**, but the current chat UI requests 201; there is no end-user 500-image selector in this flow.
- Duplicate image URLs and duplicate file contents (SHA-256) are discarded.
- Individual downloaded images are limited to 4 MiB; the whole collection has a 1 GiB safety ceiling.
- SIFO creates a **7z** archive and verifies its contents before publishing the collage/archive link.
- If fewer than 201 valid unique images can be collected, the current workflow fails the collection instead of publishing a misleading partial collage or an unverified archive.
- Temporary search collections are cleaned up after approximately **24 hours**. They are not permanent Knowledge & Files uploads.

Each displayed image is a local SIFO copy and can be opened/downloaded through the chat UI. The archive link downloads the collection as 7z. The temporary `sources.txt` manifest records each saved filename, label, source URL, and search variant.

### Get better image matches

Include the person/place/work name plus a year, event, album, character, uniform, venue, or other identifying detail. For example, `Cari foto Ayumi Hamasaki concert 2001` is more precise than `Cari gambar penyanyi`.

Search results do **not** establish copyright or permission to reuse an image. Check the original owner, license, attribution requirements, and intended-use restrictions before redistributing or publishing downloaded images.

---

## 5. Reliability, privacy and troubleshooting

### What can affect results

- The SIFO server needs outbound internet access for web search, page retrieval, and image downloads.
- External search indexes and public API instances can change, rate-limit requests, become unavailable, or return different results over time.
- A website can block automated requests or expose only an excerpt. SIFO does not bypass authentication, paywalls, CAPTCHA, private content, or playback restrictions.
- Search queries and requested page URLs are sent to the relevant external search service or website. Do not search for passwords, API keys, private records, or other sensitive information.
- Direct web source archives and image collections are temporary. Save any information or files you need before their cleanup window expires.
- Search results and snippets may be incomplete or outdated. Verify important facts against the linked source and its publication/update date.

### Troubleshooting

| Symptom | Checks and next steps |
|---|---|
| Direct web research does not open source panels | Include both an action (search, check, research, read, cari, cek, telusuri) and a source term (Wikipedia, web, internet, Fandom, official source, references). |
| Wikipedia appears as an excerpt, not a full page | Check the source URL. A page fetch may have failed; the MediaWiki API fallback applies to English and Indonesian Wikipedia article URLs only. |
| A source panel is unavailable | Open the source link directly. The site may block automated retrieval, require login, or be temporarily unavailable. |
| Research finds the wrong edition/person | Add the full title/name, year, edition, country, or model number. Check the result title and URL before trusting the snippet. |
| No video results | Try the exact YouTube title, artist/channel, year, or another spelling. Confirm that the server can reach the search services. |
| YouTube embed says unavailable | Use the official YouTube link under the player; the video owner or YouTube may disallow embedding or playback. |
| Previous/Next is absent | Previous is hidden on page 1; Next is hidden when fewer than 50 results remain or the conversation limit is reached. |
| Audio returns few/no results | Try a shorter query or a known title/artist. Platform indexes and embed permissions vary. |
| Image collection fails before showing a collage | The workflow requires 201 validated unique downloads and a verified 7z. Check outbound network, available disk space, the 7z utility, and whether the query is too narrow. No partial collection is published. |
| Image download/archive link has expired | Search again; temporary image collections are cleaned up after about 24 hours. |

---

## 6. Technical references

- [MediaWiki Action API — overview](https://www.mediawiki.org/wiki/API:Action_API/en)
- [MediaWiki Parse API](https://www.mediawiki.org/wiki/API:Parsing_wikitext)
- [YouTube embedded players and player parameters](https://developers.google.com/youtube/player_parameters)
- [DDGS metasearch library](https://pypi.org/project/ddgs/)
- [Odysee search help](https://help.odysee.tv/category-contentdiscovery/search/)
- SIFO implementation and regression tests: [`brain_app/services.py`](../brain_app/services.py), [`brain_app/views.py`](../brain_app/views.py), and [`brain_app/test_media_search.py`](../brain_app/test_media_search.py).

---

# BAGIAN B — Bahasa Indonesia

## 1. Riset web dan halaman sumber

### Cara menggunakan riset langsung

Untuk meminta SIFO mengambil sumber secara langsung, tulis kata kerja pencarian/tindakan dan sebutkan sumber atau jenis sumbernya. Contoh:

- `Cari Ayumi Hamasaki di Wikipedia, Fandom/Wikia, Grokipedia, dan situs resmi. Tampilkan halaman sumbernya.`
- `Riset sejarah [topik] di web dan bandingkan Wikipedia dengan sumber resmi.`
- `Cari informasi terbaru tentang [subjek], periksa situs resmi dan referensi tepercaya.`
- Untuk membaca satu halaman tertentu, tempel URL HTTPS publik ke chat.

Mode ini mengenali kata sumber seperti Wikipedia/Wiki, Fandom/Wikia, Grokipedia, web/internet, berita, referensi, dan situs resmi apabila disertai kata kerja pencarian/riset/periksa/baca atau bentuk pertanyaan. Kalimat yang hanya menyebut “Wikipedia” tanpa permintaan tindakan belum tentu memicu pengambilan sumber langsung.

### Sumber dan alur pengambilan

SIFO saat ini menjalankan lima pencarian teks secara paralel:

1. Frasa subjek yang persis.
2. Subjek dengan pembatas situs Wikipedia bahasa Inggris (`en.wikipedia.org`).
3. Fandom/Wikia.
4. Grokipedia.
5. Situs dan sumber resmi.

Setiap pencarian meminta hingga delapan kandidat. SIFO memvalidasi URL, membuang duplikasi, menilai relevansi, mengurutkan hasil, lalu memilih maksimal sepuluh halaman sumber yang relevan untuk dibuka. Adapter pencarian DDGS mencoba backend otomatis, lalu backend gabungan Bing/Brave/Google apabila tersedia. Mesin yang menyumbang hasil bisa berubah; SIFO tidak menjamin semua mesin atau semua situs yang disebutkan akan selalu menghasilkan kecocokan.

SIFO kemudian mencoba mengambil halaman yang dipilih secara paralel. Halaman dapat menghasilkan cuplikan teks, HTML lengkap, atau keterangan gagal diakses/diambil. Panel setiap situs dipisahkan agar isi dari beberapa situs tidak tercampur diam-diam. Bila tersedia, HTML yang diunduh disimpan dalam arsip riset 7z sementara dan ditampilkan melalui panel sumber masing-masing.

### Penanganan Wikipedia: HTML asli dan fallback API

SIFO terlebih dahulu mencoba mengambil halaman artikel publik seperti biasa. Jika artikel Wikipedia bahasa Inggris atau Indonesia tidak menyediakan HTML yang dapat digunakan melalui jalur tersebut, SIFO dapat memanggil MediaWiki Action API resmi pada wiki terkait dengan `action=parse` dan menyimpan fragmen HTML artikel hasil render, termasuk struktur halaman seperti heading, tabel, tautan, dan gambar.

Perbedaan ini penting:

- **Pengambilan halaman asli:** HTML halaman yang diunduh dipertahankan untuk pratinjau sumber apabila tersedia.
- **Fallback MediaWiki API:** halaman dibangun dari HTML artikel hasil parse API. Hasilnya ditandai sebagai HTML hasil API; bukan byte-for-byte HTML halaman Wikipedia asli dan bukan seluruh tampilan situs Wikipedia.
- **Situs lain:** halaman yang tidak dapat diakses mungkin hanya tampil sebagai cuplikan hasil pencarian beserta URL dan status pengambilan. SIFO tidak melewati login, paywall, CAPTCHA, atau pembatasan akses situs.

Jalur pengambilan sumber langsung dibuat untuk menampilkan materi sumber. Jalur ini tidak menyatakan bahwa setiap hasil pasti otoritatif dan tidak sama dengan sintesis yang ditulis AI. Setelah memeriksa panel sumber, minta AI membandingkan sumber, menjelaskan perbedaan, atau merangkum bukti.

### Cara memperoleh riset yang lebih akurat

1. **Tulis subjek secara spesifik.** Sertakan nama lengkap, judul karya, ejaan, edisi, nomor model, musim, atau tahun jika penting.
2. **Sebutkan bukti yang dibutuhkan.** Minta halaman resmi, dokumen primer, tanggal publikasi, dan konfirmasi dari sumber independen.
3. **Periksa identitas halaman.** Cuplikan pencarian dapat memuat kata yang benar tetapi mengarah ke orang, produk, edisi, atau peristiwa yang berbeda.
4. **Periksa tanggal secara terpisah.** Bedakan tanggal kejadian berlangsung dari tanggal artikel diterbitkan atau diperbarui.
5. **Baca referensinya.** Wikipedia berguna sebagai pengantar dan untuk menemukan sitasi, tetapi bukan pengganti dokumen primer. Halaman Fandom/Wikia dapat dikelola komunitas. Konfirmasikan klaim penting dengan sumber primer yang dikutip dan sumber independen yang tepercaya.
6. **Minta perbandingan setelah mengambil sumber.** Contoh: “Bandingkan klaim Wikipedia dan sumber resmi; tulis bagian yang sama, berbeda, dan yang belum terverifikasi.”

### Contoh prompt

| Tujuan | Prompt |
|---|---|
| Biografi | `Cari [nama] di Wikipedia, Fandom/Wikia, dan situs resmi. Tampilkan tiap sumber secara terpisah.` |
| Fakta terbaru | `Cari informasi terbaru tentang [topik]. Periksa tanggal publikasi dan tanggal peristiwa; utamakan sumber resmi.` |
| Game / seri | `Riset [judul dan edisi yang tepat] di Wikipedia, situs resmi, dan Fandom wiki terkait. Jangan campur edisi yang berbeda.` |
| Bandingkan sumber | `Bandingkan halaman sumber yang sudah ditampilkan. Pisahkan fakta terkonfirmasi, klaim yang bertentangan, dan hal yang belum diketahui.` |
| Baca satu halaman | Tempel URL HTTPS publik secara utuh, atau tulis `Buka https://example.com/halaman`. |

---

## 2. Pencarian video — YouTube diutamakan

Gunakan permintaan media langsung seperti:

- `Cari video Ayumi Hamasaki live 2000`
- `Cari video [subjek]`
- `Video [subjek]`

Pencarian **video** SIFO memang mengutamakan YouTube dan hanya menampilkan kartu video YouTube:

- `yt-dlp` merupakan jalur utama pencarian YouTube dan mencoba beberapa profil klien YouTube yang didukung.
- Jika hasil utama terlalu sedikit atau tidak tersedia, SIFO dapat memakai indeks video/teks DuckDuckGo serta endpoint pencarian Invidious/Piped untuk menemukan **ID video YouTube tambahan**.
- Invidious dan Piped hanya menjadi fallback untuk menemukan video. Keduanya tidak digunakan sebagai pemutar pengganti.
- Kartu video menggunakan URL embed resmi YouTube. Setiap kartu juga menyediakan tautan **Watch on YouTube / Tonton di YouTube** agar video dapat dibuka pada halaman resmi jika embed dibatasi.

### Halaman dan batas

- Satu halaman memuat maksimal **50 video**.
- Batas dalam satu percakapan adalah **2.000 kartu video** (maksimal 40 halaman jika seluruh halaman penuh).
- Kontrol hasil menampilkan nomor halaman dan tombol **Previous 50 videos / 50 Video Sebelumnya** serta **Next 50 videos / 50 Video Berikutnya** ketika halaman tersebut tersedia.
- Halaman 1 tidak menampilkan tombol Sebelumnya. Halaman terakhir/halaman yang hasilnya kurang dari 50 tidak menampilkan Berikutnya.
- Menekan Sebelumnya atau Berikutnya akan meminta halaman tersebut kembali dan menambahkan balasan chat baru; pesan halaman sebelumnya tidak dihapus atau diganti di tempat.

Satu halaman dapat berisi kurang dari 50 hasil. Batas 2.000 adalah batas maksimum, bukan janji bahwa selalu ada 2.000 video yang cocok. Urutan dan ketersediaan pencarian dapat berubah antarpermintaan.

### Jika pemutar YouTube menyatakan video tidak tersedia

1. Tekan **Watch on YouTube / Tonton di YouTube** di bawah pemutar.
2. Periksa apakah video bersifat privat, dihapus, dibatasi wilayah, dibatasi usia, atau embed dinonaktifkan oleh pemiliknya.
3. Coba hasil lain atau kata pencarian yang lebih spesifik (artis + judul lagu/video + tahun/live/acara).
4. Jangan langsung menganggap error embed berarti pencarian gagal: penemuan hasil dan izin memutar/embed adalah dua pemeriksaan yang berbeda.

SIFO tidak mengganti pemutar YouTube yang diblokir dengan pemutar PeerTube, Piped, atau Invidious pada hasil pencarian video. Pemutar YouTube resmi tetap dapat menolak pemutaran karena aturan YouTube atau pemilik video.

---

## 3. Pencarian audio — beberapa platform

Gunakan permintaan audio/musik secara eksplisit:

- `Cari audio Ayumi Hamasaki`
- `Cari lagu [judul lagu]`
- `Cari podcast [topik]`
- `Cari musik [artis] [album]`

Pencarian audio berbeda dari mode video yang hanya menampilkan YouTube. Bergantung pada hasil dan ketersediaan layanan, SIFO dapat menemukan dan menampilkan audio/media yang dapat diputar dari:

- YouTube
- Odysee
- Bilibili
- Vimeo
- Dailymotion
- PeerTube

Alur chat saat ini meminta maksimal **12 hasil audio**. Kartu dideduplikasi, diurutkan berdasarkan relevansi di dalam kelompok sumber, lalu disusun dengan YouTube di urutan awal diikuti platform lain yang didukung. Hasil hanya ditampilkan jika URL dapat divalidasi dan dipetakan ke pemutar yang didukung. Tautan ke halaman sumber disediakan apabila hasil memiliki URL sumber yang aman.

Tidak semua platform akan memberikan hasil untuk setiap kata pencarian. Sebagian konten mungkin membutuhkan akun, bersifat privat, dihapus, dibatasi wilayah, atau menolak embed. Hasil pencarian tidak menjamin audio akan selalu tersedia untuk diputar.

---

## 4. Pencarian gambar, salinan lokal dan arsip 7z

Gunakan permintaan gambar langsung:

- `Cari gambar Ayumi Hamasaki`
- `Cari foto [orang/acara/tempat] [tahun]`
- `Cari gambar [subjek]`

Alur chat saat ini menggunakan indeks gambar web dan memperluas kata pencarian menjadi maksimal sembilan variasi (frasa asli ditambah istilah seperti photos, images, gallery, pictures, portrait, event, collection, dan wallpapers). SIFO mengunduh kandidat gambar ke server SIFO lalu memvalidasinya sebelum menampilkan salinan lokal.

### Aturan pengumpulan saat ini

- Permintaan chat normal menargetkan **201 gambar valid dan unik**.
- Helper gambar mendukung target internal hingga **500**, tetapi UI chat saat ini meminta 201; belum ada pemilih 500 gambar untuk pengguna di alur ini.
- URL gambar yang duplikat dan isi berkas duplikat (SHA-256) dibuang.
- Ukuran setiap gambar yang diunduh dibatasi 4 MiB; seluruh koleksi memiliki batas keamanan 1 GiB.
- SIFO membuat arsip **7z** dan memverifikasi isinya sebelum menerbitkan tautan collage/arsip.
- Jika jumlah gambar valid unik kurang dari 201, alur saat ini menggagalkan seluruh koleksi dan tidak menerbitkan collage parsial atau arsip yang belum terverifikasi.
- Koleksi pencarian sementara dibersihkan setelah sekitar **24 jam**. Koleksi ini bukan unggahan permanen ke Knowledge & Files.

Setiap gambar yang ditampilkan merupakan salinan lokal di SIFO dan dapat dibuka/diunduh melalui UI chat. Tautan arsip mengunduh seluruh koleksi sebagai 7z. Manifest sementara `sources.txt` mencatat nama file, label, URL sumber, dan variasi kata pencarian untuk setiap gambar.

### Cara memperoleh gambar yang lebih tepat

Sertakan nama orang/tempat/karya ditambah tahun, acara, album, karakter, seragam, lokasi, atau ciri pengenal lain. Contoh: `Cari foto Ayumi Hamasaki concert 2001` lebih tepat daripada `Cari gambar penyanyi`.

Hasil pencarian **tidak membuktikan hak cipta atau izin penggunaan ulang**. Periksa pemilik asli, lisensi, kewajiban atribusi, dan batas penggunaan sebelum menyebarkan atau menerbitkan gambar yang diunduh.

---

## 5. Keandalan, privasi dan pemecahan masalah

### Hal yang dapat memengaruhi hasil

- Server SIFO memerlukan akses internet keluar untuk pencarian web, pengambilan halaman, dan pengunduhan gambar.
- Indeks pencarian eksternal dan instance API publik dapat berubah, membatasi request, tidak tersedia, atau mengembalikan hasil berbeda dari waktu ke waktu.
- Situs dapat memblokir permintaan otomatis atau hanya memberikan cuplikan. SIFO tidak melewati autentikasi, paywall, CAPTCHA, konten privat, atau pembatasan pemutaran.
- Kata pencarian dan URL halaman yang diminta dikirim ke layanan pencarian atau situs eksternal terkait. Jangan mencari kata sandi, API key, catatan privat, atau informasi sensitif lainnya.
- Arsip sumber web dan koleksi gambar bersifat sementara. Simpan informasi atau file yang diperlukan sebelum masa pembersihannya.
- Hasil dan cuplikan pencarian mungkin tidak lengkap atau sudah kedaluwarsa. Verifikasi fakta penting melalui sumber tertaut dan tanggal publikasi/pembaruan.

### Pemecahan masalah

| Gejala | Pemeriksaan dan langkah selanjutnya |
|---|---|
| Riset web langsung tidak membuka panel sumber | Sertakan kata kerja (cari, cek, riset, baca, search, check) dan kata sumber (Wikipedia, web, internet, Fandom, sumber resmi, referensi). |
| Wikipedia hanya muncul sebagai cuplikan, bukan halaman lengkap | Periksa URL sumber. Pengambilan halaman bisa gagal; fallback MediaWiki API hanya berlaku untuk URL artikel Wikipedia bahasa Inggris dan Indonesia. |
| Panel sumber tidak tersedia | Buka tautan sumber secara langsung. Situs mungkin memblokir pengambilan otomatis, memerlukan login, atau sedang tidak tersedia. |
| Riset menemukan edisi/orang yang salah | Tambahkan judul/nama lengkap, tahun, edisi, negara, atau nomor model. Periksa judul dan URL sebelum mempercayai cuplikan. |
| Tidak ada hasil video | Coba judul YouTube persis, artis/channel, tahun, atau ejaan lain. Pastikan server dapat menjangkau layanan pencarian. |
| Embed YouTube tidak tersedia | Gunakan tautan YouTube resmi di bawah pemutar; pemilik video atau YouTube dapat melarang embed atau pemutaran. |
| Tombol Sebelumnya/Berikutnya tidak tampil | Sebelumnya memang tidak ditampilkan di halaman 1; Berikutnya tidak ditampilkan saat sisa hasil kurang dari 50 atau batas percakapan tercapai. |
| Audio menghasilkan sedikit/tidak ada hasil | Coba kata pencarian lebih pendek atau judul/artis yang dikenal. Indeks dan izin embed setiap platform berbeda. |
| Pengumpulan gambar gagal sebelum collage muncul | Alur membutuhkan 201 unduhan unik yang tervalidasi dan 7z terverifikasi. Periksa internet keluar, ruang disk, utilitas 7z, dan apakah kata pencarian terlalu sempit. Koleksi parsial tidak diterbitkan. |
| Tautan unduh gambar/arsip kedaluwarsa | Lakukan pencarian ulang; koleksi sementara dibersihkan setelah sekitar 24 jam. |

---

## 6. Referensi teknis

- [MediaWiki Action API — pengantar](https://www.mediawiki.org/wiki/API:Action_API/id)
- [MediaWiki Parse API](https://www.mediawiki.org/wiki/API:Parsing_wikitext)
- [Dokumentasi pemutar embed YouTube](https://developers.google.com/youtube/player_parameters)
- [Library metasearch DDGS](https://pypi.org/project/ddgs/)
- [Panduan pencarian Odysee](https://help.odysee.tv/category-contentdiscovery/search/)
- Implementasi dan regression test SIFO: [`brain_app/services.py`](../brain_app/services.py), [`brain_app/views.py`](../brain_app/views.py), dan [`brain_app/test_media_search.py`](../brain_app/test_media_search.py).
