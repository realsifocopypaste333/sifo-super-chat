import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createRoot } from "react-dom/client";

import "./style.css";
import TTS_FONTS_DATA from "./tts-fonts.json";
import offlineTtsFontCss from "./generated-tts-fonts.css?inline";

const NAV = [
  { id:"chat", label:"Neural Chat", group:"CORE", icon:"◈", desc:"Percakapan multi-provider" },
  { id:"debate", label:"AI Collaborator", group:"CORE", icon:"✧", desc:"Multi-agent collaborative problem solving" },
  { id:"mindmap", label:"Knowledge Graph", group:"CORE", icon:"⌘", desc:"Peta pengetahuan" },
  { id:"overview", label:"Command Center", group:"SYSTEM", icon:"▦", desc:"Statistik dan aktivitas" },
  { id:"models", label:"Model Matrix", group:"AI TOOLS", icon:"⬡", desc:"Model lokal dan provider" },
  { id:"custom-models", label:"Custom AI Models", group:"AI TOOLS", icon:"✧", desc:"Provider API, endpoint, dan model custom" },
  { id:"skills", label:"Agent Skills", group:"AI TOOLS", icon:"◇", desc:"Skill dan pipeline" },
  { id:"voice", label:"Voice Studio", group:"AI TOOLS", icon:"♫", desc:"TTS, STT dan karaoke" },
  { id:"files", label:"Data Vault", group:"WORKSPACE", icon:"▤", desc:"File dan knowledge" },
  { id:"code-studio", label:"Code Studio", group:"WORKSPACE", icon:"⌘", desc:"VSCodium-style collaborative coding" },
  { id:"terminal", label:"System Terminal", group:"WORKSPACE", icon:"⌁", desc:"Terminal administrator" },
  { id:"settings", label:"Preferences", group:"SYSTEM", icon:"⚙", desc:"Pengaturan aplikasi" }
];
const DEFAULTS = { theme:"theme-0-0", themeMode:"dark", themeBg:"#080b16", themeSurface:"rgba(12,19,35,.94)", themeSurface2:"rgba(16,27,47,.92)", themeSurface3:"#1b3150", themeText:"#eafaff", themeMuted:"#8ba5bd", themeLine:"rgba(0,229,255,.22)", accent:"#00e5ff", secondary:"#ff2bd6", glow:78, particles:70, grid:65, motion:true, scene:true, glass:82, scanlines:22, compact:false, sidebar:124, hidden:[], order:NAV.map(x=>x.id), layout:"command", uiStyle:"minimal", language:"id", font:14, fontFamily:"'Space Grotesk', Inter, system-ui, sans-serif", headingFont:"'Rajdhani', 'Arial Narrow', sans-serif", monoFont:"'JetBrains Mono', 'Fira Code', monospace", fontWeight:500, headingWeight:700, fontStyle:"normal", lineHeight:1.45, letterSpacing:0, paragraphSpacing:0.65, codeFontSize:13, ttsFont:"Arial, sans-serif", ttsFontSize:14, ttsHeight:43, ttsWeight:600, ttsColor:"#eafaff", ttsAlign:"center", ttsVisible:true };
const TTS_FONTS = TTS_FONTS_DATA;
const I18N_PAIRS=[["Chat AI","Neural Chat"],["AI Kolaborator","AI Collaborator"],["Mind Map","Knowledge Graph"],["Pusat Kendali","Command Center"],["Pusat Model","Model Matrix"],["Model AI Kustom","Custom AI Models"],["Provider API, endpoint, dan model custom","API providers, endpoints, and custom models"],["Keahlian Agen","Agent Skills"],["Studio Suara","Voice Studio"],["Gudang Data","Data Vault"],["Terminal Sistem","System Terminal"],["Pengaturan","Preferences"],["INTI","CORE"],["ALAT AI","AI TOOLS"],["RUANG KERJA","WORKSPACE"],["SISTEM","SYSTEM"],["SESI PRIVAT","PRIVATE SESSION"],["UI LANJUTAN","ADVANCED UI"],["CHAT BARU","NEW CHAT"],["MESIN LOKAL","LOCAL ENGINE"],["SIAP","READY"],["MATRIX NAVIGASI","NAVIGATION MATRIX"],["SERET UNTUK MENGURUTKAN","DRAG ITEMS TO REORDER"],["MEMULAI INTI NEURAL","BOOTING NEURAL CORE"],["MENGHUBUNGKAN KE LAYANAN AI LOKAL","CONNECTING TO LOCAL AI SERVICES"],["MESIN PERSONALISASI","PERSONALIZATION ENGINE"],["Sesuaikan tampilan Anda","Customize your universe"],["TAMPILAN GLOBAL","GLOBAL APPEARANCE"],["Tema warna","Color theme"],["Gaya antarmuka","Interface style"],["Tata letak ringkas","Compact layout"],["DNA WARNA","COLOR DNA"],["Neon utama","Primary neon"],["Neon sekunder","Secondary neon"],["Intensitas cahaya","Glow intensity"],["LINGKUNGAN 3D","3D ENVIRONMENT"],["Partikel 3D / adegan holografis","3D particles / holographic scene"],["Kepadatan partikel","Particle density"],["Grid perspektif","Perspective grid"],["ANTARMUKA & GERAKAN","INTERFACE & MOTION"],["Transparansi kaca","Glass transparency"],["Intensitas scanline","Scanline intensity"],["Animasi","Animations"],["Ruang kerja ringkas","Compact workspace"],["Lebar sidebar","Sidebar width"],["Ukuran huruf","Font size"],["TIPOGRAFI KARAOKE / TTS","KARAOKE / TTS TYPOGRAPHY"],["Jenis huruf","Font family"],["Ketebalan huruf","Font weight"],["Tinggi panel TTS","TTS panel height"],["Warna teks TTS","TTS text color"],["Perataan teks","Text alignment"],["VISIBILITAS MODUL","MODULE VISIBILITY"],["RESET DEFAULT","RESET DEFAULTS"],["TERAPKAN PERUBAHAN ✓","APPLY CHANGES ✓"],["AUTENTIKASI DIPERLUKAN","AUTHENTICATION REQUIRED"],["BUKA LOGIN AMAN","OPEN SECURE LOGIN"],["Chat AI","AI Chat"],["Debat Multi-AI","Multi-AI Debate"],["Ruang Kerja","Workspace"],["Studio & Tools","Studio & Tools"],["Knowledge & Files","Knowledge & Files"],["Pengaturan","Settings"],["SIFO Local Engine","SIFO Local Engine"],["Workspace privat di jaringan Anda","Private workspace on your network"],["Riwayat Chat","Chat History"],["Memuat riwayat…","Loading history…"],["AI Conversation","Percakapan AI"],["Ruang percakapan baru","New conversation"],["Memuat model…","Loading models…"],["Selamat datang di SIFO","Welcome to SIFO"],["Ruang kerja AI lokal untuk berpikir, berkarya, mengeksplorasi pengetahuan, dan membangun ide.","A local AI workspace to think, create, explore knowledge, and develop ideas."],["Rancang proyek baru","Plan a new project"],["Pelajari sesuatu","Learn something"],["Ringkas sebuah ide","Summarize an idea"],["Kirim ↑","Send ↑"],["Menampilkan frasa yang sedang diucapkan saja","Showing only the phrase currently being spoken"],["Gunakan tombol Putar di panel Karaoke TTS.","Use the Play button in the Karaoke TTS panel."],["Your command center","Pusat kendali Anda"],["Ringkasan aktivitas dan kesehatan ruang kerja SIFO.","Summary of SIFO workspace activity and health."],["Catatan pengetahuan","Knowledge notes"],["Relasi mind map","Mind map relations"],["Koneksi antar konsep","Connections between concepts"],["Repositori aktif","Active repositories"],["Sumber pengetahuan","Knowledge sources"],["Aktivitas Git terbaru","Recent Git activity"],["Mulai cepat","Quick start"],["Mulai percakapan","Start a conversation"],["Tanyakan apa pun kepada model AI","Ask the AI model anything"],["Kelola model lokal","Manage local models"],["Jelajahi pengetahuan","Explore knowledge"],["Collaborative intelligence","Kecerdasan kolaboratif"],["Buat sesi debat","Create debate session"],["Tema / topik utama","Theme / main topic"],["Model peserta (pilih minimal dua, maksimal lima)","Participant models (select at least two, up to five)"],["Durasi debat","Debate duration"],["1 ronde","1 round"],["2 ronde","2 rounds"],["3 ronde","3 rounds"],["Mulai debat ↗","Start debate ↗"],["■ Berhenti debat","■ Stop debate"],["Riwayat debat","Debate history"],["Hapus semua riwayat","Delete all history"],["Agent toolkit","Perangkat agen"],["Kelola kemampuan agen dan jalankan workflow yang tersedia.","Manage agent capabilities and run available workflows."],["Daftar skills","Skills list"],["Jalankan skill","Run skill"],["Knowledge library","Pustaka pengetahuan"],["Unggah dan kelola berkas yang menjadi konteks pengetahuan SIFO.","Upload and manage files used as SIFO knowledge context."],["＋ Unggah berkas","＋ Upload files"],["GNU/Linux tools","Alat GNU/Linux"],["Perintah","Command"],["Jalankan perintah","Run command"],["Output terminal…","Terminal output…"],["Speech & audio","Suara & audio"],["Kelola suara Piper, uji TTS, dan gunakan dikte Whisper dari ruang chat.","Manage Piper voices, test TTS, and use Whisper dictation from chat."],["Teks untuk dibacakan","Text to read aloud"],["Bahasa","Language"],["Bahasa Indonesia","Indonesian"],["Profil suara","Voice profile"],["Katalog suara","Voice catalog"],["Cari nama voice / bahasa","Search voice name / language"],["Semua bahasa","All languages"],["Nama tampilan","Display name"],["Simpan profil","Save profile"],["Pengaturan","Settings"],["Atur preferensi tampilan dan akses administrasi.","Configure display preferences and administration access."],["Preferensi tampilan","Display preferences"],["Buka Customizer ↗","Open Customizer ↗"],["Pilih provider / model eksternal","Select external provider / model"],["Hubungkan AI API lain","Connect another AI API"],["Nama layanan","Service name"],["Base URL API","API base URL"],["Tes koneksi","Test connection"],["Muat konfigurasi","Load configuration"],["Administrasi","Administration"],["Buka Admin ↗","Open Admin ↗"],["Kanan","Right"],["Kiri","Left"],["Mengambang","Floating"],["Mode tampilan","Display mode"],["Warna aksen","Accent color"],["Kepadatan UI","UI density"],["Nyaman","Comfortable"],["Diperluas","Expanded"],["Diciutkan","Collapsed"],["Animasi antarmuka","Interface animations"],["Ikuti sistem","Follow system"],["Kurangi animasi","Reduce motion"],["Lebar navigasi","Navigation width"],["Lebar bubble chat","Chat bubble width"],["Ukuran teks chat","Chat text size"],["Layout Studio","Studio layout"],["Drag, resize, save presets","Drag, resize, and save presets"],["Simpan preset","Save preset"],["Preset layout","Layout presets"],["Layout saat ini","Current layout"],["Terapkan","Apply"],["Hapus preset","Delete preset"],["Reset halaman","Reset page"],["Mode normal","Normal mode"],["Tampilkan semua elemen","Show all elements"],["Reset default","Reset defaults"],["Simpan preferensi","Save preferences"],["Preferensi tersimpan di browser ini dan tidak mengubah konfigurasi server atau pengguna lain.","Preferences are saved in this browser and do not change server configuration or other users."],["Belum ada berkas.","No files yet."],["Belum ada riwayat debat.","No debate history yet."],["Ringkasan","Overview"],["Ringkasan aktivitas dan kesehatan ruang kerja SIFO.","Summary of SIFO workspace activity and health."],["↻ Segarkan","↻ Refresh"],["Terindeks di knowledge base","Indexed in the knowledge base"],["Konfigurasi aktif","Active configuration"],["Memuat aktivitas…","Loading activity…"],["Unduh dan atur model Ollama","Download and manage Ollama models"],["Lihat relasi dalam mind map","View relationships in the mind map"],["Jelajahi konsep dan relasi pengetahuan yang telah tersimpan.","Explore saved concepts and knowledge relationships."],["Memuat graph…","Loading graph…"],["Uji gagasan lintas model, kembangkan subtema terkait, dan simpan hasilnya sebagai pengetahuan SIFO.","Test ideas across models, develop related subtopics, and save the results as SIFO knowledge."],["Memuat skills…","Loading skills…"],["Nama skill","Skill name"],["Output akan tampil di sini.","Output will appear here."],["Memuat berkas…","Loading files…"],["Terminal web dibatasi oleh kebijakan CLI server. Gunakan dengan hati-hati.","The web terminal is restricted by server CLI policy. Use with care."],["Memeriksa layanan Ollama…","Checking Ollama service…"],["Perbarui status","Refresh status"],["Studio Text to Speech","Text-to-Speech Studio"],["Daftar ini dapat berisi beberapa model suara yang kamu pasang sendiri.","This list can include multiple voice models you installed yourself."],["Buat & putar suara","Generate & play voice"],["Filter bahasa","Language filter"],["Cari katalog","Search catalog"],["Muat katalog","Load catalog"],["Menghubungkan ke katalog resmi Piper…","Connecting to official Piper catalog…"],["Voice terpasang","Installed voices"],["Memeriksa layanan suara…","Checking voice service…"],["Tambah / perbarui profil","Add / update profile"],["Path model relatif ke models/","Model path relative to models/"],["Simpan Custom AI Model","Save custom AI model"],["Kontrol Layanan Sistem","System service controls"],["Matikan Semua Layanan","Stop all services"],["Pengelolaan akun dan hak akses tersedia melalui Django Admin untuk administrator.","Account and access management is available through Django Admin for administrators."],["Gelap","Dark"],["Terang","Light"],["Nyaman","Comfortable"],["Ringkas","Compact"],["Layout saat ini","Current layout"],["Memuat elemen UI…","Loading UI elements…"],["Tampilkan semua elemen","Show all elements"],["Preferensi tersimpan di browser ini dan tidak mengubah konfigurasi server atau pengguna lain.","Preferences are saved in this browser and do not change server configuration or other users."],["Belum ada skill terdaftar.","No skills registered yet."],["Belum ada berkas.","No files yet."],["Menyembunyikan riwayat…","Hiding history…"],["INTI AI LOKAL","LOCAL AI CORE"],["SISTEM ONLINE","SYSTEM ONLINE"],["ANTARMUKA NEURAL 3D","NEURAL INTERFACE 3D"],["Tutup panel kiri","Close left panel"],["Buka panel kiri","Open left panel"],["Kustomisasi bebas","Customize appearance"],["Riwayat chat","Chat history"],["TAMPILAN GLOBAL","GLOBAL APPEARANCE"],["Jenis huruf","Font family"],["Ukuran huruf","Font size"],["Tinggi panel TTS","TTS panel height"],["Warna teks TTS","TTS text color"],["Perataan teks","Text alignment"],["Contoh teks Karaoke TTS","Karaoke TTS sample text"],["Atur tampilan teks yang sedang dibacakan. Pengaturan tersimpan otomatis di browser ini.","Customize the displayed text being spoken. Settings are saved automatically in this browser."]];
I18N_PAIRS.push(...[["Pusat Model","Model Matrix"],["Keahlian Agen","Agent Skills"],["Gudang Data","Data Vault"],["Terminal Sistem","System Terminal"],["NAVIGASI","NAVIGATION"],["MESIN LOKAL","LOCAL ENGINE"],["SIAP","READY"],["SERET UNTUK MENGURUTKAN","DRAG TO REORDER"],["PREFERENSI TAMPILAN","DISPLAY PREFERENCES"],["Bahasa antarmuka","Interface language"],["Pilih bahasa antarmuka","Choose interface language"],["Bahasa Indonesia","Indonesian"],["Inggris","English"],["Tampilan","Appearance"],["Pengaturan umum","General settings"],["Kustomisasi tampilan","Customize appearance"],["Warna tema","Color theme"],["Gaya antarmuka","Interface style"],["Tata letak ringkas","Compact layout"],["Warna aksen","Accent color"],["Kepadatan UI","UI density"],["Nyaman","Comfortable"],["Diperluas","Expanded"],["Diciutkan","Collapsed"],["Animasi antarmuka","Interface animations"],["Ikuti sistem","Follow system"],["Kurangi animasi","Reduce motion"],["Lebar navigasi","Navigation width"],["Lebar bubble chat","Chat bubble width"],["Ukuran teks chat","Chat text size"],["Layout Studio","Studio layout"],["Simpan preset","Save preset"],["Preset layout","Layout presets"],["Layout saat ini","Current layout"],["Terapkan","Apply"],["Hapus preset","Delete preset"],["Reset halaman","Reset page"],["Mode normal","Normal mode"],["Tampilkan semua elemen","Show all elements"],["Simpan preferensi","Save preferences"],["Preferensi tersimpan di browser ini dan tidak mengubah konfigurasi server atau pengguna lain.","Preferences are saved in this browser and do not change server configuration or other users."],["Belum ada berkas.","No files yet."],["Belum ada riwayat debat.","No debate history yet."],["Ringkasan","Overview"],["Ringkasan aktivitas dan kesehatan ruang kerja SIFO.","Summary of SIFO workspace activity and health."],["Terindeks di knowledge base","Indexed in the knowledge base"],["Konfigurasi aktif","Active configuration"],["Memuat aktivitas…","Loading activity…"],["Unduh dan atur model Ollama","Download and manage Ollama models"],["Lihat relasi dalam mind map","View relationships in the mind map"],["Jelajahi konsep dan relasi pengetahuan yang telah tersimpan.","Explore saved concepts and knowledge relationships."],["Memuat graph…","Loading graph…"],["Uji gagasan lintas model, kembangkan subtema terkait, dan simpan hasilnya sebagai pengetahuan SIFO.","Test ideas across models, develop related subtopics, and save the results as SIFO knowledge."],["Memuat skills…","Loading skills…"],["Nama skill","Skill name"],["Output akan tampil di sini.","Output will appear here."],["Memuat berkas…","Loading files…"],["Terminal web dibatasi oleh kebijakan CLI server. Gunakan dengan hati-hati.","The web terminal is restricted by server CLI policy. Use with care."],["Memeriksa layanan Ollama…","Checking Ollama service…"],["Perbarui status","Refresh status"],["Studio Text to Speech","Text-to-Speech Studio"],["Daftar ini dapat berisi beberapa model suara yang kamu pasang sendiri.","This list can include multiple voice models you installed yourself."],["Buat & putar suara","Generate & play voice"],["Filter bahasa","Language filter"],["Cari katalog","Search catalog"],["Muat katalog","Load catalog"],["Menghubungkan ke katalog resmi Piper…","Connecting to official Piper catalog…"],["Voice terpasang","Installed voices"],["Memeriksa layanan suara…","Checking voice service…"],["Tambah / perbarui profil","Add / update profile"],["Path model relatif ke models/","Model path relative to models/"],["Simpan Custom AI Model","Save custom AI model"],["Kontrol Layanan Sistem","System service controls"],["Matikan Semua Layanan","Stop all services"],["Pengelolaan akun dan hak akses tersedia melalui Django Admin untuk administrator.","Account and access management is available through Django Admin for administrators."],["Gelap","Dark"],["Terang","Light"],["Memuat elemen UI…","Loading UI elements…"],["Belum ada skill terdaftar.","No skills registered yet."],["Menyembunyikan riwayat…","Hiding history…"],["INTI AI LOKAL","LOCAL AI CORE"],["SISTEM ONLINE","SYSTEM ONLINE"],["ANTARMUKA NEURAL 3D","NEURAL INTERFACE 3D"],["Tutup panel kiri","Close left panel"],["Buka panel kiri","Open left panel"],["Kustomisasi bebas","Customize appearance"],["Riwayat chat","Chat history"],["Contoh teks Karaoke TTS","Karaoke TTS sample text"],["Atur tampilan teks yang sedang dibacakan. Pengaturan tersimpan otomatis di browser ini.","Customize the displayed text being spoken. Settings are saved automatically in this browser."],["ADVANCED UI","ADVANCED UI"],["＋ NEW CHAT","＋ NEW CHAT"],["PRIVATE SESSION","PRIVATE SESSION"],["Personalization engine","Personalization engine"],["Sesuaikan tampilan Anda","Customize your universe"],["Atur hampir seluruh tampilan workspace.","Customize nearly every part of the workspace."],["160 CYBERPUNK COLOR THEMES","160 CYBERPUNK COLOR THEMES"],["Pilih satu untuk menerapkan dua warna aksen sekaligus.","Choose one to apply two accent colors at once."],["Contoh teks Karaoke TTS","Karaoke TTS sample text"],["Tengah","Center"],["Kiri","Left"],["Normal","Normal"],["Sedang","Medium"],["Semi-bold","Semi-bold"],["Tebal","Bold"],["Sangat tebal","Extra bold"],["Pusat kendali Anda","Your command center"],["Percakapan multi-provider","Multi-provider conversation"],["Pemecahan masalah kolaboratif multi-agent","Multi-agent collaborative problem solving"],["Peta pengetahuan","Knowledge map"],["Statistik dan aktivitas","Statistics and activity"],["Model lokal dan provider","Local models and providers"],["Skill dan pipeline","Skills and pipelines"],["TTS, STT dan karaoke","TTS, STT and karaoke"],["File dan knowledge","Files and knowledge"],["Terminal administrator","Administrator terminal"],["AI Kolaborator","AI Collaborator"],["Pemecahan masalah kolaboratif multi-agent","Multi-agent collaborative problem solving"],["Tentukan masalah","Define the problem"],["Masalah / tujuan yang ingin dipecahkan","Problem / goal to solve"],["Jelaskan masalah, kondisi saat ini, batasan, hasil yang diharapkan, dan bukti yang sudah tersedia.","Describe the problem, current state, constraints, expected outcome, and available evidence."],["Semakin jelas konteks dan batasannya, semakin baik kualitas analisis. Jangan masukkan API key atau rahasia pribadi.","Clearer context and constraints improve analysis. Do not include API keys or personal secrets."],["Tim AI · pilih minimal 2, maksimal 8 model","AI team · select at least 2 and up to 8 models"],["Muat model","Refresh models"],["Memuat model lokal dan provider…","Loading local models and providers…"],["Mendukung Ollama lokal, provider online yang sudah terkonfigurasi, LiteLLM, dan seluruh profil Custom AI API yang tersimpan. Setiap model bekerja dengan kredensial profilnya sendiri.","Supports local Ollama, configured online providers, LiteLLM, and all saved Custom AI API profiles. Each model uses its own profile credentials."],["Strategi kolaborasi","Collaboration strategy"],["✧ Konsensus otomatis — sampai sepakat (maks. 8 putaran)","✧ Automatic consensus — until agreement (max 8 rounds)"],["1 putaran cepat","1 quick round"],["2 putaran","2 rounds"],["3 putaran","3 rounds"],["∞ Tanpa batas — sampai dihentikan manual","∞ Unlimited — until manually stopped"],["Mode konsensus meminta setiap agen memberi suara SETUJU / REVISI / TIDAK SETUJU. Tidak ada persetujuan palsu: jika belum bulat setelah 8 putaran, hasil diberi label rekomendasi terbaik sementara.","Consensus mode asks each agent to vote AGREE / REVISE / DISAGREE. No false agreement: if unanimity is not reached after 8 rounds, the result is labeled as the best provisional recommendation."],["✧ Mulai kolaborasi","✧ Start collaboration"],["Ⅱ Jeda","Ⅱ Pause"],["▶ Lanjutkan","▶ Resume"],["■ Stop","■ Stop"],["↺ Reset","↺ Reset"],["Siap menerima misi. Pilih beberapa AI lalu mulai kolaborasi.","Ready for a mission. Select AI models and start collaborating."],["02 · LIVE AGENT FEED","02 · LIVE AGENT FEED"],["Proses pemecahan masalah","Problem-solving process"],["0 respons","0 responses"],["03 · DECISION RECORD","03 · DECISION RECORD"],["Kesimpulan akhir","Final conclusion"],["Belum ada keputusan. Kesimpulan akan muncul setelah sesi selesai atau dihentikan.","No decision yet. The conclusion appears when the session completes or is stopped."],["Riwayat kolaborasi","Collaboration history"],["Bersihkan","Clear"],["Entri yang disembunyikan tidak menghapus transkrip SQLite atau pengetahuan yang sudah disimpan.","Hiding an entry does not delete the SQLite transcript or saved knowledge."],["Belum ada keputusan. Kesimpulan akan muncul setelah proses analisis dan voting.","No decision yet. The conclusion appears after analysis and voting."],["Konsensus otomatis","Automatic consensus"],["Tanpa batas","Unlimited"],["respons","responses"],["gugur","eliminated"],["temuan tersimpan","findings saved"],["GUGUR","ELIMINATED"],["SETUJU","AGREE"],["REVISI","REVISE"],["TIDAK SETUJU","DISAGREE"],["RESPONS","RESPONSE"],["Menyiapkan tim agen dan memulai misi…","Preparing the agent team and starting the mission…"],["Pilih minimal dua model AI.","Select at least two AI models."],["Maksimal delapan model AI per sesi.","Maximum eight AI models per session."],["Workspace direset. Riwayat sesi sebelumnya tetap tersimpan.","Workspace reset. Previous session history remains saved."],["Sesi baru siap. Pilih model dan tulis masalah berikutnya.","New session ready. Select models and describe the next problem."],["Kesimpulan sesi baru akan muncul di sini.","The new session conclusion will appear here."],["Analisis, kritik, voting, dan kesimpulan akan muncul di sini.","Analysis, critique, voting, and conclusions will appear here."],["01 · MISSION BRIEF","01 · RINGKASAN MISI"],["MULTI-AGENT","MULTI-AGEN"],["02 · LIVE AGENT FEED","02 · ALUR AGEN LANGSUNG"],["03 · DECISION RECORD","03 · CATATAN KEPUTUSAN"],["SESSION ARCHIVE","ARSIP SESI"],["Kesimpulan disusun setelah proses analisis dan voting.","A conclusion will be prepared after analysis and voting."],["Belum ada kesimpulan.","No conclusion yet."],["Menunggu respons pertama dari tim AI…","Waiting for the first response from the AI team…"],["· BERJALAN","· RUNNING"],["· DIJEDA","· PAUSED"],["· MENGHENTIKAN","· STOPPING"],["· DIHENTIKAN","· STOPPED"],["· GAGAL","· FAILED"],["· HASIL PARSIAL","· PARTIAL"],["· KONSENSUS TERCAPAI","· CONSENSUS REACHED"],["· SELESAI","· COMPLETED"],["Ⅱ Jeda","Ⅱ Pause"],["▶ Lanjutkan","▶ Resume"],["⏳ Menghentikan…","⏳ Stopping…"],["Misi kolaborasi dimulai · ","Collaboration mission started · "],["Workspace direset. Riwayat sesi sebelumnya tetap tersimpan.","Workspace reset. Previous session history remains saved."],["Lead Architect & Problem Planner","Arsitek Utama & Perencana Masalah"],["Root-Cause Analyst","Analis Akar Masalah"],["Independent Red-Team Critic","Pengkritik Independen"],["Evidence & Verification Analyst","Analis Bukti & Verifikasi"],["Implementation Engineer","Insinyur Implementasi"],["Security & Risk Auditor","Auditor Keamanan & Risiko"],["Performance & Optimization Specialist","Spesialis Kinerja & Optimasi"],["Quality Assurance Reviewer","Peninjau Jaminan Kualitas"],["Cari model / provider…","Search models / providers…"],["0/8 dipilih","0/8 selected"],["Muat 100 model berikutnya","Load next 100 models"],["Tidak ada model yang cocok dengan pencarian.","No models match this search."],["Pengaturan aplikasi","Application settings"]]);
I18N_PAIRS.push(...[
  ["Skill instructions are loaded on demand by regular chat and AI Collaborator.","Petunjuk skill dimuat sesuai kebutuhan oleh chat biasa dan AI Collaborator."],
  ["Discovering local skills…","Mencari skill lokal…"],
  ["Loading OpenCode Skills…","Memuat OpenCode Skills…"],
  ["No OpenCode Skills found in configured skill directories or HTTPS catalogues.","Tidak ditemukan OpenCode Skills di folder skill atau katalog HTTPS yang dikonfigurasi."],
  ["discovered","ditemukan"],
  ["Available to AI","Tersedia untuk AI"],
  ["Hidden from automatic discovery","Disembunyikan dari penemuan otomatis"],
  ["Blocked by OpenCode permissions","Diblokir oleh izin OpenCode"],
  ["Requires explicit @","Memerlukan persetujuan eksplisit @"],
  ["No description","Tanpa deskripsi"],
  ["Discovery failed","Pencarian gagal"]
]);
I18N_PAIRS.push(
  ["GLOBAL TYPOGRAPHY / TIPOGRAFI GLOBAL","GLOBAL TYPOGRAPHY"],
  ["Atur font seluruh workspace, teks chat, kontrol, judul, dan kode. Pilihan disimpan otomatis di browser ini; font katalog menggunakan aset lokal yang tersedia.","Customize fonts across the workspace, chat, controls, headings, and code. Choices are saved in this browser; catalog fonts use locally available assets."],
  ["100 katalog font lokal","100-font local catalog"],
  ["System fonts","System fonts"],
  ["Font utama workspace","Main workspace font"],
  ["Font judul / heading","Heading font"],
  ["Font kode / terminal","Code / terminal font"],
  ["Ketebalan teks utama","Main text weight"],
  ["Ketebalan judul","Heading weight"],
  ["Gaya teks","Text style"],
  ["Ukuran font workspace","Workspace font size"],
  ["Ukuran font kode","Code font size"],
  ["Tinggi baris / line height","Line height"],
  ["Jarak antar huruf","Letter spacing"],
  ["Jarak antar paragraf","Paragraph spacing"],
  ["SIFO — Preview tipografi global","SIFO — Global typography preview"],
  ["Contoh teks workspace untuk menguji keluarga huruf, ukuran, ketebalan, tinggi baris, dan jarak antar huruf. ABC 123 — العربية — 日本語.","Workspace text sample for testing font family, size, weight, line height, and letter spacing. ABC 123 — العربية — 日本語."],
  ["Jarak huruf TTS","TTS letter spacing"],
  ["Tinggi baris TTS","TTS line height"]
);
I18N_PAIRS.push(
  ["Buka navigasi","Open navigation"],["Tutup navigasi","Close navigation"],
  ["Sembunyikan panel riwayat chat","Hide chat history panel"],["Tema terang/gelap","Light/dark theme"],
  ["Buka kustomisasi","Open appearance customizer"],["Riwayat percakapan","Conversation history"],
  ["Segarkan riwayat","Refresh history"],["Tutup riwayat","Close history"],["Pilih model lokal","Select a local model"],
  ["Pilih Ollama lokal atau alias LiteLLM","Select local Ollama or a LiteLLM alias"],["Pilih Custom AI","Select Custom AI"],
  ["Pilih model Custom AI","Select a Custom AI model"],["Bahasa dikte dan suara","Dictation and voice language"],
  ["Bahasa untuk dikte dan pembacaan suara","Language for dictation and speech playback"],["Muat ulang daftar model","Reload model list"],
  ["Dikte suara","Voice dictation"],["Jelaskan masalah, kondisi saat ini, batasan, hasil yang diharapkan, dan bukti yang sudah tersedia.","Describe the problem, current state, constraints, expected outcome, and available evidence."],
  ["Cari model AI","Search AI models"],["Cari tombol, kolom, panel…","Search buttons, fields, and panels…"],
  ["Tutup panel kiri","Close left panel"],["Buka panel kiri","Open left panel"],["Ganti bahasa antarmuka","Change interface language"],
  ["Keluar","Sign out"],["Tarik batas bawah untuk mengubah tinggi header","Drag the lower edge to resize the header"],
  ["Tarik area bawah header ke atas atau ke bawah","Drag the bottom edge of the header up or down"],
  ["Ubah lebar sidebar","Resize the sidebar"],["Seret untuk mengubah lebar menu kiri","Drag to resize the left navigation"],
  ["Tampilkan panel TTS","Show the TTS panel"],["Sembunyikan panel TTS","Hide the TTS panel"],
  ["Tampilkan TTS","Show TTS"],["Sembunyikan TTS","Hide TTS"],
  ["Sembunyikan status token dan compressor","Hide token and compressor status"],
  ["Tampilkan status token dan compressor","Show token and compressor status"],["Sembunyikan status token","Hide token status"],
  ["Tampilkan status token","Show token status"],["Kustomisasi bebas","Customize appearance"],
  ["Atur hampir seluruh tampilan workspace.","Customize almost every part of the workspace."],
  ["Pilihan ini mengubah bahasa Web UI. Bahasa suara TTS diatur terpisah.","This changes the Web UI language. TTS voice language is configured separately."],
  ["160 kombinasi neon cyberpunk unik: Tokyo night, synthwave, plasma, toxic circuit, holographic violet, dan lainnya. Pilih satu untuk menerapkan dua warna aksen sekaligus.","160 distinctive cyberpunk neon combinations, including Tokyo night, synthwave, plasma, toxic circuit, and holographic violet. Choose one to apply both accent colors."],
  ["15 gaya visual berbeda. Garis CRT dan scanline hanya aktif pada Cyberpunk.","15 visual styles are available. CRT and scanline effects are enabled only for Cyberpunk."],
  ["SIFO — Preview tipografi global","SIFO — Global typography preview"],
  ["Contoh teks workspace untuk menguji keluarga huruf, ukuran, ketebalan, tinggi baris, dan jarak antar huruf. ABC 123 — العربية — 日本語.","Workspace sample for testing font family, size, weight, line height, and letter spacing. ABC 123 — العربية — 日本語."],
);

I18N_PAIRS.push(
  ["Seret untuk memperlebar atau memperkecil menu kiri","Drag to widen or narrow the left navigation"],
  ["Tulis pesan untuk SIFO…","Write a message to SIFO…"],
  ["Pasang paket sistem espeak-ng untuk mengaktifkan engine ini","Install the espeak-ng system package to enable this engine"],
  ["Jelaskan masalah, kondisi saat ini, batasan, hasil yang diharapkan, dan bukti yang sudah tersedia. Contoh: Rancang arsitektur AI lokal Vulkan yang stabil untuk Debian Testing dengan beberapa GPU AMD/Intel.","Describe the problem, current conditions, constraints, expected outcome, and available evidence. Example: Design a stable Vulkan-based local AI architecture for Debian Testing with multiple AMD/Intel GPUs."],
  ["nama-skill","skill-name"],
  ["Masukkan konteks atau instruksi…","Enter context or instructions…"],
  ["contoh: uname -a","e.g. uname -a"],
  ["Contoh: qwen, llama, deepseek, gemma","Examples: qwen, llama, deepseek, gemma"],
  ["Tulis atau tempel teks yang ingin dibacakan…","Type or paste the text to be read aloud…"],
  ["Contoh: OpenRouter pribadi","e.g. Personal OpenRouter profile"],
  ["Tempel API key provider di sini","Paste the provider API key here"],
  ["Contoh: Server AI Saya","e.g. My AI Server"],
  ["Contoh: openai/gpt-4o-mini atau llama-3.3-70b","Example: openai/gpt-4o-mini or llama-3.3-70b"],
  ["Model compressor","Compressor model"],
  ["Menunggu pemicu","Waiting for the trigger"],
  ["Model chat","Chat model"],
  ["Belum dibuat","Not created"],
  ["Proteksi riwayat","History protection"],
  ["Belum diperiksa","Not checked"],
  ["GPU model chat","Chat model GPU"],
  ["Menunggu permintaan pertama","Waiting for the first request"],
  ["Konteks terbaru dan transkrip asli tidak dihapus","Recent context and the original transcript are retained"],
  ["eSpeak NG · belum terpasang","eSpeak NG · not installed"],
  ["Beberapa AI lokal dan online bekerja bergiliran untuk menganalisis masalah, menguji asumsi, mengkritik solusi, dan menyusun keputusan yang bisa diverifikasi.","Multiple local and online AI models take turns analyzing the problem, testing assumptions, challenging solutions, and producing a verifiable decision."],
  ["Masalah / tujuan yang ingin dipecahkan","Problem / objective to solve"],
  ["Tim AI · pilih minimal 2, maksimal 8 model","AI team · select at least 2 and up to 8 models"],
  ["Memuat model lokal dan provider…","Loading local models and providers…"],
  ["Mendukung Ollama lokal, provider online yang sudah terkonfigurasi, LiteLLM, dan seluruh profil Custom AI API yang tersimpan. Setiap model bekerja dengan kredensial profilnya sendiri.","Supports local Ollama, configured online providers, LiteLLM, and all saved Custom AI API profiles. Each model uses its own profile credentials."],
  ["Mode konsensus meminta setiap agen memberi suara SETUJU / REVISI / TIDAK SETUJU. Tidak ada persetujuan palsu: jika belum bulat setelah 8 putaran, hasil diberi label rekomendasi terbaik sementara.","Consensus mode asks each agent to vote AGREE / REVISE / DISAGREE. No false consensus is reported: if all agents have not agreed after 8 rounds, the result is labeled the best provisional recommendation."],
  ["Terminal web dibatasi oleh kebijakan CLI server. Gunakan dengan hati-hati.","The web terminal is restricted by the server CLI policy. Use it with care."],
  ["Cari nama voice / bahasa","Search voice name or language"],
  ["Voice terpasang","Installed voices"],
  ["Tambah / perbarui profil","Add / update profile"],
  ["Path model relatif ke models/","Model path relative to models/"],
  ["Daftar ini dapat berisi beberapa model suara yang kamu pasang sendiri.","This list may contain multiple voice models that you installed yourself."],
  ["Model terdaftar","Registered models"],
  ["Tambah kredensial provider","Add provider credentials"],
  ["Nama profil","Profile name"],
  ["Model ID utama","Primary Model ID"],
  ["🔒 API key tidak ditampilkan di daftar profil. File kredensial server memakai izin terbatas dan dikecualikan dari Git.","🔒 API keys are not displayed in the profile list. Server credential files use restricted permissions and are excluded from Git."],
  ["＋ Simpan profil API","＋ Save API profile"],
  ["Profil tersimpan","Saved profiles"],
  ["Aktifkan satu profil untuk mengganti provider yang digunakan chat","Activate one profile to change the provider used by chat"],
  ["Memuat profil API…","Loading API profiles…"],
  ["Ollama lokal dan LiteLLM tetap menjadi pilihan utama di toolbar chat. Provider eksternal atau endpoint khusus hanya diaktifkan dari menu ini.","Local Ollama and LiteLLM remain the primary choices in the chat toolbar. External providers and custom endpoints are enabled only from this menu."],
  ["Pilih provider / model eksternal","Select an external provider / model"],
  ["Memuat model custom…","Loading custom models…"],
  ["Hubungkan Custom AI otomatis","Connect Custom AI automatically"],
  ["Hubungkan cepat dengan API key provider yang dikenali. Jika memakai model atau endpoint sendiri, isi kolom Model ID dan Base URL pada bagian Masukkan model custom sendiri di bawah.","Connect quickly with a recognized provider API key. For a custom model or endpoint, fill in the Model ID and Base URL fields in the Enter a custom model manually section below."],
  ["Provider (opsional jika key dikenali otomatis)","Provider (optional when the key is detected automatically)"],
  ["Deteksi otomatis dari API key","Detect automatically from API key"],
  ["✦ Hubungkan & aktifkan otomatis","✦ Connect and activate automatically"],
  ["(opsional untuk server lokal)","(optional for local servers)"],
  ["Key disimpan di server dalam file .env dengan izin 0600 dan tidak dikirim kembali ke browser.","The key is stored server-side in the .env file with 0600 permissions and is never sent back to the browser."],
  ["↻ Deteksi daftar model","↻ Detect model list"],
  ["OpenRouter: Semua model","OpenRouter: All models"],
  ["Model hasil deteksi akan tampil di sini","Discovered models will appear here"],
  ["Untuk OpenRouter, deteksi akan mengambil katalog lengkap dan menandai model gratis berdasarkan data harga API.","For OpenRouter, discovery retrieves the full catalog and identifies free models using API pricing data."],
  ["Simpan Model Custom","Save Custom Model"],
  ["＋ Simpan sebagai profil API key","＋ Save as API key profile"],
  ["Hubungkan otomatis dengan API key, atau isi sendiri Nama layanan, Base URL, Model ID, dan API key.","Connect automatically with an API key, or enter the service name, Base URL, Model ID, and API key manually."],
  ["Model ID boleh diketik langsung; tombol Deteksi daftar model hanya opsional.","You can enter a Model ID directly; the Detect model list button is optional."],
  ["Klik Simpan Model Custom, lalu pilih model di dropdown Custom AI pada toolbar chat.","Click Save Custom Model, then select it from the Custom AI dropdown in the chat toolbar."],
  ["Gunakan tombol kustomisasi di kanan atas untuk mengatur tema, warna aksen, kepadatan, dan tata letak.","Use the customizer button in the top-right corner to configure the theme, accent colors, density, and layout."],
  ["⏻ Matikan Semua Layanan","⏻ Stop All Services"],
  ["Aktifkan mode edit untuk memindahkan panel. Tarik sudut kanan bawah panel untuk mengubah ukurannya. Susunan dan ukuran disimpan lokal.","Enable edit mode to move panels. Drag a panel's lower-right corner to resize it. Positions and sizes are saved locally."],
  ["＋ Simpan preset","＋ Save preset"],
  ["Sembunyikan atau tampilkan tombol, kolom input, panel, kartu, dan navigasi. Pengaturan berlaku di browser ini.","Show or hide buttons, input fields, panels, cards, and navigation items. These settings apply in this browser."],
  ["Tidak ada model yang cocok dengan pencarian.","No models match your search."],
  ["Kesimpulan akan disusun setelah analisis dan voting.","The conclusion will be prepared after analysis and voting."]
);

I18N_PAIRS.push(
  ["Ganti tema","Change theme"],
  ["Navigasi utama","Main navigation"],
  ["Ubah lebar menu kiri","Resize the left menu"],
  ["Gulir panel Token Compressor","Scroll the Token Compressor panel"],
  ["Gulir ke atas","Scroll up"],
  ["Gulir ke bawah","Scroll down"],
  ["Tempel API key di sini","Paste the API key here"],
  ["Tempel API key; kosongkan untuk mempertahankan key tersimpan","Paste the API key; leave blank to keep the saved key"],
  ["Sembunyikan menu kanan","Hide the right menu"],
  ["Mesin compressor","Compressor engine"],
  ["Konteks sebelum → sesudah","Context before → after"],
  ["Ringkasan tersimpan","Saved summary"],
  ["Arsip percakapan","Conversation archive"],
  ["Total sesi","Total sessions"],
  ["↻ Muat ulang","↻ Refresh"],
  ["↻ Muat model","↻ Load models"],
  ["Muat contoh","Load sample"],
  ["↻ Perbarui status","↻ Refresh status"],
  ["▶ Buat & putar suara","▶ Generate & play voice"],
  ["Cari dan unduh suara resmi Piper dari katalog multibahasa. File ONNX dan metadata JSON dipasang otomatis; kamu tidak perlu menyalin file manual.","Search and download official Piper voices from the multilingual catalog. ONNX files and JSON metadata are installed automatically; no manual file copying is required."],
  ["↻ Muat katalog","↻ Load catalog"],
  ["Muat ulang","Reload"],
  ["Total profil","Total profiles"],
  ["Profil aktif","Active profile"],
  ["Buat profil baru tanpa menimpa profil lain","Create a new profile without overwriting another profile"],
  ["Buat profil baru","Create a new profile"],
  ["Lebar","Width"],
  ["⚙ Tampilkan menu kanan","⚙ Show the right menu"]
);

I18N_PAIRS.push(
  ["Matikan layanan systemd SIFO, LiteLLM (termasuk unit ","Stop the SIFO and LiteLLM systemd services (including the "],
  [") dan Ollama. Jika LiteLLM macet, helper akan mengirim SIGKILL setelah batas tunggu. Tindakan ini akan mematikan aplikasi dan semua pengguna akan terputus.",") and Ollama. If LiteLLM is unresponsive, the helper sends SIGKILL after the timeout. This will stop the application and disconnect all users."]
);

I18N_PAIRS.push(
  ["Chat baru","New chat"],
  ["Lebarkan area chat","Expand chat area"],
  ["Lampirkan file","Attach file"],
  ["Pesan","Message"],
  ["Posisi audio","Audio position"],
  ["Metode","Method"],
  ["Ambang pemicu","Trigger threshold"],
  ["Token dihemat","Tokens saved"],
  ["0 (estimasi)","0 (estimate)"],
  ["Efisiensi kompresi","Compression efficiency"],
  ["Pesan lama dipadatkan","Older messages compacted"],
  ["3 awal · 20 terbaru","3 initial · 20 latest"],
  ["GPU compressor","Compressor GPU"],
  ["Detail diagnostik compressor","Compressor diagnostic details"],
  ["Kode diagnostik","Diagnostic code"],
  ["Perlakuan data","Data handling"],
  ["tok (estimasi)","tok (estimated)"],
  ["♫ Dengarkan","♫ Listen"],
  ["Posisi","Position"],
  ["Kecepatan","Speed"],
  ["Reset posisi","Reset position"],
  ["Font sistem","System fonts"],
  ["Tipis 300","Light 300"],
  ["Sedang 500","Medium 500"],
  ["Semi-tebal 600","Semi-bold 600"],
  ["Tebal 700","Bold 700"],
  ["Ekstra tebal 800","Extra-bold 800"],
  ["Hitam 900","Black 900"],
  ["Ollama · Vulkan saja","Ollama · Vulkan only"],
  ["Navigasi","Navigation"],
  ["Mesin","Engine"],
  ["Penyedia","Provider"]
);

const I18N_MIXED_PAIRS = [
  ["Contoh / Example: qwen3:4b","Contoh: qwen3:4b","Example: qwen3:4b"],
  ["Nama, keluarga, kegunaan / Name, family, use case","Nama, keluarga, dan kegunaan","Name, family, and use case"],
  ["Pilih model dari katalog, cari berdasarkan nama, lalu unduh langsung ke Ollama. / Browse, search, and pull models directly into Ollama.","Pilih model dari katalog, cari berdasarkan nama, lalu unduh langsung ke Ollama.","Browse, search, and pull models directly into Ollama."],
  ["↻ Segarkan / Refresh","↻ Segarkan","↻ Refresh"],["Unduh model dari Ollama / Pull from Ollama","Unduh model dari Ollama","Pull from Ollama"],
  ["Pilih model katalog di bawah atau masukkan tag apa pun dari Ollama Library. Contoh:","Pilih model dari katalog di bawah atau masukkan tag apa pun dari Ollama Library. Contoh:","Choose a catalog model below or enter any tag from the Ollama Library. For example:"],
  ["Nama / tag model / Model name or tag","Nama atau tag model","Model name or tag"],["⬇ Unduh / Pull model","⬇ Unduh model","⬇ Pull model"],
  ["Memeriksa layanan Ollama… / Checking Ollama…","Memeriksa layanan Ollama…","Checking Ollama…"],
  ["Cari katalog resmi / Search official model catalogs","Cari katalog model resmi","Search official model catalogs"],
  ["Sumber / Source","Sumber","Source"],["Nama model / Search query","Nama model atau kueri pencarian","Model name or search query"],
  ["Cari model / Search","Cari model","Search"],["Pilih sumber dan cari model. / Choose a source and search.","Pilih sumber lalu cari model.","Choose a source and search."],
  ["Katalog model populer / Popular model catalog","Katalog model populer","Popular model catalog"],["Cari model / Search models","Cari model","Search models"],
  ["Kategori / Category","Kategori","Category"],["Semua kategori / All categories","Semua kategori","All categories"],
  ["Umum / General","Umum","General"],["Penalaran / Reasoning","Penalaran","Reasoning"],["Pemrograman / Coding","Pemrograman","Coding"],
  ["Katalog rekomendasi awal, bukan daftar lengkap seluruh Ollama Library. Tag dan varian dapat berubah; gunakan kolom unduh untuk tag lain. / Curated starter catalog, not the complete Ollama Library.","Katalog rekomendasi awal, bukan daftar lengkap seluruh Ollama Library. Tag dan varian dapat berubah; gunakan kolom unduh untuk tag lain.","Curated starter catalog, not the complete Ollama Library. Tags and variants may change; use the pull field for other tags."],
  ["Model terpasang / Installed models","Model terpasang","Installed models"],
  ["Pusat kendali API key, akun provider, endpoint, dan model eksternal. / Manage API credentials, provider accounts, endpoints, and external models.","Pusat kendali API key, akun provider, endpoint, dan model eksternal.","Manage API credentials, provider accounts, endpoints, and external models."],
  ["Kelola beberapa akun provider, endpoint, model, dan API key dari satu panel. Key disimpan server-side dan tidak pernah ditampilkan kembali.","Kelola beberapa akun provider, endpoint, model, dan API key dari satu panel. Kunci disimpan di server dan tidak pernah ditampilkan kembali.","Manage multiple provider accounts, endpoints, models, and API keys from one panel. Keys are stored server-side and are never shown again."],
  ["Masukkan model custom sendiri / Manual custom model","Masukkan model kustom secara manual","Enter a custom model manually"],
  ["Isi Model ID secara langsung jika model tidak muncul pada deteksi otomatis. Bisa digunakan untuk endpoint OpenAI-compatible seperti OpenRouter, LM Studio, vLLM, llama.cpp, LocalAI, dan server API sejenis.","Isi Model ID secara langsung jika model tidak muncul pada deteksi otomatis. Dapat digunakan dengan endpoint yang kompatibel dengan OpenAI, seperti OpenRouter, LM Studio, vLLM, llama.cpp, LocalAI, dan server API sejenis.","Enter the Model ID directly if automatic discovery does not list it. This also works with OpenAI-compatible endpoints such as OpenRouter, LM Studio, vLLM, llama.cpp, LocalAI, and similar API servers."],
  ["Pilih layanan / Provider preset","Pilih preset layanan provider","Choose a provider preset"],["Pilih provider / Choose provider…","Pilih provider…","Choose a provider…"],
  ["OpenRouter · banyak model dalam satu API","OpenRouter · banyak model dalam satu API","OpenRouter · many models in one API"],
  ["LM Studio / vLLM / llama.cpp / LocalAI","LM Studio / vLLM / llama.cpp / LocalAI","LM Studio / vLLM / llama.cpp / LocalAI"],
  ["Endpoint lain / Other OpenAI-compatible endpoint","Endpoint kompatibel OpenAI lainnya","Other OpenAI-compatible endpoint"],
  ["Preset hanya mengisi alamat dan contoh. Kamu tetap bisa mengubah semua kolom secara manual.","Preset hanya mengisi alamat dan contoh. Semua kolom tetap dapat diubah secara manual.","Presets only fill in an address and example values. All fields remain editable."],
  ["Nama layanan / Display name","Nama layanan","Display name"],["Model ID / Nama model (WAJIB)","Model ID / nama model (wajib)","Model ID / model name (required)"],
  ["Ketik Model ID persis seperti yang diberikan provider. Tidak harus menunggu deteksi model.","Masukkan Model ID persis seperti yang diberikan provider. Deteksi model tidak wajib.","Enter the exact Model ID supplied by the provider. Model discovery is optional."],
  ["Base URL API / API base URL","Base URL API","API base URL"],
  ["Jangan tambahkan /chat/completions. HTTPS diwajibkan untuk endpoint publik; HTTP boleh untuk localhost atau IP private.","Jangan tambahkan /chat/completions. HTTPS wajib untuk endpoint publik; HTTP diizinkan untuk localhost atau alamat IP privat.","Do not append /chat/completions. HTTPS is required for public endpoints; HTTP is allowed for localhost or private IP addresses."],
  ["Panduan koneksi / Connection guide","Panduan koneksi","Connection guide"],
  ["Catatan: langganan ChatGPT konsumen tidak otomatis memberi akses OpenAI API. / A consumer ChatGPT subscription does not automatically include OpenAI API access.","Catatan: langganan ChatGPT konsumen tidak otomatis memberikan akses ke OpenAI API.","Note: a consumer ChatGPT subscription does not automatically include OpenAI API access."],
  ["Tidak mengunggah model melalui browser. Salin file model ke folder models/ di server terlebih dahulu. Hanya administrator yang dapat mengubah katalog.","Model tidak diunggah melalui browser. Salin berkas model ke folder models/ di server terlebih dahulu. Hanya administrator yang dapat mengubah katalog.","Models are not uploaded through the browser. Copy model files to the server's models/ folder first. Only administrators can change the catalog."],
  ["Filter katalog OpenRouter","Filter katalog OpenRouter","Filter the OpenRouter catalog"],["Pilih model hasil deteksi","Pilih model hasil deteksi","Select a discovered model"],
  ["UI Customizer","Kustomisasi UI","UI Customizer"],["Custom AI · pilih model","Custom AI · pilih model","Custom AI · select a model"],
  ["Compressor siap memantau","Kompresor siap memantau","Compressor ready to monitor"],
  ["Menunggu percakapan. Kompresi berjalan saat ambang konteks tercapai dan model lokal tersedia penuh di VRAM Vulkan.","Menunggu percakapan. Kompresi berjalan saat ambang konteks tercapai dan model lokal tersedia di VRAM Vulkan.","Waiting for a conversation. Compression starts when the context threshold is reached and the local model is fully available in Vulkan VRAM."],
  ["Riwayat asli dipertahankan","Riwayat asli tetap dipertahankan","Original history is preserved"],
  ["Semua angka penghematan dan ukuran konteks di panel ini adalah estimasi lintas-model, bukan hitungan tokenizer vendor. Kompresor tidak memakai CPU fallback.","Semua angka penghematan dan ukuran konteks pada panel ini merupakan estimasi lintas-model, bukan hitungan tokenizer vendor. Kompresor tidak menggunakan fallback CPU.","All savings and context-size figures in this panel are cross-model estimates, not vendor tokenizer counts. The compressor does not use a CPU fallback."],
  ["Contoh: Indonesian, Amy, Japanese","Contoh: Indonesian, Amy, Japanese","For example: Indonesian, Amy, Japanese"],
  ["Contoh: Indonesian Female Warm","Contoh: Indonesian Female Warm","For example: Indonesian Female Warm"],
  ["Language / Bahasa","Bahasa","Language"],
  ["BAHASA ANTARMUKA / UI LANGUAGE","BAHASA ANTARMUKA","INTERFACE LANGUAGE"],
  ["SYSTEM ONLINE","SISTEM ONLINE","SYSTEM ONLINE"],
  ["NEURAL INTERFACE 3D","ANTARMUKA NEURAL 3D","NEURAL INTERFACE 3D"],
  ["NAVIGATION MATRIX","MATRIKS NAVIGASI","NAVIGATION MATRIX"],
  ["LOCAL ENGINE","MESIN LOKAL","LOCAL ENGINE"],
  ["READY","SIAP","READY"],
  ["DRAG ITEMS TO REORDER","SERET ITEM UNTUK MENGUBAH URUTAN","DRAG ITEMS TO REORDER"],
  ["PRIVATE SESSION","SESI PRIVAT","PRIVATE SESSION"],
  ["⌁ PRIVATE SESSION","⌁ SESI PRIVAT","⌁ PRIVATE SESSION"],
  ["SESSION","SESI","SESSION"],
  ["BOOTING NEURAL CORE","MEMULAI INTI NEURAL","BOOTING NEURAL CORE"],
  ["CONNECTING TO LOCAL AI SERVICES","MENGHUBUNGKAN KE LAYANAN AI LOKAL","CONNECTING TO LOCAL AI SERVICES"],
  ["PERSONALIZATION ENGINE","MESIN PERSONALISASI","PERSONALIZATION ENGINE"],
  ["GLOBAL APPEARANCE","TAMPILAN GLOBAL","GLOBAL APPEARANCE"],
  ["COLOR DNA","DNA WARNA","COLOR DNA"],
  ["3D ENVIRONMENT","LINGKUNGAN 3D","3D ENVIRONMENT"],
  ["INTERFACE & MOTION","ANTARMUKA & GERAKAN","INTERFACE & MOTION"],
  ["KARAOKE / TTS TYPOGRAPHY","TIPOGRAFI KARAOKE / TTS","KARAOKE / TTS TYPOGRAPHY"],
  ["MODULE VISIBILITY","VISIBILITAS MODUL","MODULE VISIBILITY"],
  ["GLOBAL TYPOGRAPHY / TIPOGRAFI GLOBAL","TIPOGRAFI GLOBAL","GLOBAL TYPOGRAPHY"],
  ["Italic / Miring","Miring","Italic"],
  ["SIFO full feature workspace","Ruang kerja lengkap SIFO","SIFO full-feature workspace"]
,
  ["Alasan / status","Alasan / status","Reason / status"],
  ["Engine / mode","Mesin / mode","Engine / mode"],
  ["AI Provider","Penyedia AI","AI Provider"],
  ["LOCAL MODEL LIBRARY · OLLAMA","PUSTAKA MODEL LOKAL · OLLAMA","LOCAL MODEL LIBRARY · OLLAMA"],
  ["ONLINE AI · PROVIDER MANAGER","AI ONLINE · PENGELOLA PROVIDER","ONLINE AI · PROVIDER MANAGER"],
  ["CREDENTIAL VAULT · PROVIDER CONTROL","BRANKAS KREDENSIAL · KONTROL PROVIDER","CREDENTIAL VAULT · PROVIDER CONTROL"],
  ["Model Matrix","Matriks Model","Model Matrix"],
  ["Custom AI Model","Model Custom AI","Custom AI Model"],
  ["Vision / Multimodal","Visi / Multimodal","Vision / Multimodal"],
  ["Language / Bahasa","Bahasa","Language"],
  ["BAHASA ANTARMUKA / UI LANGUAGE","BAHASA ANTARMUKA","INTERFACE LANGUAGE"],
  ["SYSTEM ONLINE","SISTEM ONLINE","SYSTEM ONLINE"],
  ["NEURAL INTERFACE 3D","ANTARMUKA NEURAL 3D","NEURAL INTERFACE 3D"],
  ["NAVIGATION MATRIX","MATRIKS NAVIGASI","NAVIGATION MATRIX"],
  ["LOCAL ENGINE","MESIN LOKAL","LOCAL ENGINE"],
  ["READY","SIAP","READY"],
  ["DRAG ITEMS TO REORDER","SERET ITEM UNTUK MENGUBAH URUTAN","DRAG ITEMS TO REORDER"],
  ["PRIVATE SESSION","SESI PRIVAT","PRIVATE SESSION"],
  ["⌁ PRIVATE SESSION","⌁ SESI PRIVAT","⌁ PRIVATE SESSION"],
  ["SESSION","SESI","SESSION"],
  ["BOOTING NEURAL CORE","MEMULAI INTI NEURAL","BOOTING NEURAL CORE"],
  ["CONNECTING TO LOCAL AI SERVICES","MENGHUBUNGKAN KE LAYANAN AI LOKAL","CONNECTING TO LOCAL AI SERVICES"],
  ["PERSONALIZATION ENGINE","MESIN PERSONALISASI","PERSONALIZATION ENGINE"],
  ["GLOBAL APPEARANCE","TAMPILAN GLOBAL","GLOBAL APPEARANCE"],
  ["COLOR DNA","DNA WARNA","COLOR DNA"],
  ["3D ENVIRONMENT","LINGKUNGAN 3D","3D ENVIRONMENT"],
  ["INTERFACE & MOTION","ANTARMUKA & GERAKAN","INTERFACE & MOTION"],
  ["KARAOKE / TTS TYPOGRAPHY","TIPOGRAFI KARAOKE / TTS","KARAOKE / TTS TYPOGRAPHY"],
  ["MODULE VISIBILITY","VISIBILITAS MODUL","MODULE VISIBILITY"],
  ["GLOBAL TYPOGRAPHY / TIPOGRAFI GLOBAL","TIPOGRAFI GLOBAL","GLOBAL TYPOGRAPHY"],
  ["Italic / Miring","Miring","Italic"],
  ["SIFO full feature workspace","Ruang kerja lengkap SIFO","SIFO full-feature workspace"]
,
  ["Model compressor","Kompresor model","Compressor model"],
  ["Ollama Model Center","Pusat Model Ollama","Ollama Model Center"],
  ["AI Provider","Penyedia AI","AI Provider"]
,
  ["Ready","Siap","Ready"],
  ["Structured context compaction","Pemadatan konteks terstruktur","Structured context compaction"],
  ["AI CONTEXT ENGINE · HERMES","MESIN KONTEKS AI · HERMES","AI CONTEXT ENGINE · HERMES"],
  ["Knowledge graph","Graf pengetahuan","Knowledge graph"],
  ["Ollama Library","Pustaka Ollama","Ollama Library"],
  ["Custom AI Manager","Pengelola Custom AI","Custom AI Manager"],
  ["Custom AI API Key Manager","Pengelola API Key Custom AI","Custom AI API Key Manager"],
  ["OpenRouter: Gratis","OpenRouter: Gratis","OpenRouter: Free"],
  ["OpenRouter: Berbayar","OpenRouter: Berbayar","OpenRouter: Paid"],
  ["Workspace preferences","Preferensi ruang kerja","Workspace preferences"],
  ["Personalize SIFO · drag header to move","Personalisasi SIFO · seret header untuk memindahkan","Personalize SIFO · drag header to move"],
  ["UI Customizer 2.0","Kustomisasi UI 2.0","UI Customizer 2.0"],
  ["✥ Edit layout","✥ Edit tata letak","✥ Edit layout"],
  ["Advanced Layout & Visibility","Tata Letak Lanjutan & Visibilitas","Advanced Layout & Visibility"],
  ["Ultimate AI workspace","Ruang kerja AI Ultimate","Ultimate AI workspace"],
  ["Chat Workspace","Ruang kerja chat","Chat Workspace"],
  ["SIFO • FLOSS AI Workspace","SIFO • Ruang Kerja AI FLOSS","SIFO • FLOSS AI Workspace"],
  ["Violet","Ungu","Violet"],
  ["Blue","Biru","Blue"],
  ["Emerald","Zamrud","Emerald"],
  ["Rose","Mawar","Rose"],
  ["Amber","Ambar","Amber"],
  ["Language / Bahasa","Bahasa","Language"],
  ["SIFO full feature workspace","Ruang kerja SIFO dengan fitur lengkap","SIFO full-featured workspace"],
  ["🇮🇩 Bahasa Indonesia","🇮🇩 Bahasa Indonesia","🇮🇩 Indonesian"],
  ["🇬🇧 English","🇬🇧 Inggris","🇬🇧 English"],
  ["Monospace fonts","Font monospace","Monospace fonts"],
  ["System Monospace","Monospace Sistem","System Monospace"],
  ["Arial · System","Arial · Sistem","Arial · System"],
  ["Verdana · System","Verdana · Sistem","Verdana · System"],
  ["Tahoma · System","Tahoma · Sistem","Tahoma · System"],
  ["Georgia · System","Georgia · Sistem","Georgia · System"],
  ["Monospace · System","Monospace · Sistem","Monospace · System"]
];
const I18N_INDONESIAN_MARKERS = /\b(?:dan|dari|di|ke|untuk|dengan|pilih|cari|muat|semua|kategori|umum|penalaran|pemrograman|terpasang|layanan|menunggu|menghubungkan|siap|nama|simpan|suara|contoh|riwayat|kelola|tampilan|buka|tutup|unduh|terlebih|dahulu|hanya|tidak|bisa|gunakan|akan|sudah|belum|pilihan|masukkan|pengaturan|bahasa|ketebalan|jarak|huruf|tinggi|baris|ukuran|dapat|setelah|memerlukan|perlu|harap|aktifkan|termasuk|berkas|folder|kunci|disimpan|dipasang|mengubah|membuka|menutup|bukan|terpisah|jangan|wajib|diizinkan|pribadi|teks|ringkasan|arsip|percakapan|dibacakan|berjalan|menjadi|ditampilkan|berfungsi|memilih|masuk|keluar|aktif|berhasil|gagal|anda|adalah|setiap|bagi|oleh|pada|saat|tanpa|lebih|kecil|besar|berikut|terkait|sebuah|suatu|hasil|perintah|batas|waktu|mulai|hentikan|lanjutkan|jeda|atur|ganti|ubah|perbarui|hapus|lihat|baca|tulis|kustom|khusus|layar|lebar|warna|gelap|terang|nyaman|ringkas|otomatis|manual|judul|mode|gaya|tombol|panel|kolom|menu|halaman|aplikasi|ruang|kerja|mesin|inti|status|selesai|misi|peserta|bekerja|terbaik|sementara|setuju|revisi|ditolak|agar|supaya|jika|ketika|sebelum|hingga|sampai|masing|harus|boleh|mungkin|atau|yang|ini|itu|tersebut|kamu|kami|milik|paling|banyak|beberapa|disediakan|tersedia|dijalankan|dipilih|dipakai|diatur|menggunakan|berisi|dibuat|terbuka|tertutup|berbeda|berikutnya|pertama|utama|lokal|global|seluruh|tertentu|sendiri|bersama|pengguna|data|sistem|akun|profil|satu|dua|delapan|putaran|layak|masih|tetap|muncul|menampilkan|menyembunyikan|mengganti|menambahkan|menyimpan|menghapus|mengaktifkan|menonaktifkan|kecerdasan|kolaboratif|kendali|pusat|perangkat|agen|analis|akar|masalah|perencana|implementasi|insinyur|bukti|verifikasi|spesialis|kinerja|optimasi|arsitek|pengkritik|independen|peninjau|jaminan|kualitas|tersimpan|penerapan|pemasangan)\b/i;
I18N_PAIRS.push(...[
  ["Mulai coding","Start coding"],["Selesaikan & rekam","Finish & capture"],["Tidak ada sesi","NO SESSION"],
  ["Sesi aktif","SESSION ACTIVE"],["Saring berkas…","Filter files…"],["Tidak ada file terbuka","No file open"],
  ["Pilih file sumber","Select a source file"],["Simpan","Save"],["Tersimpan","Saved"],
  ["Perubahan belum disimpan","Unsaved changes"],["Masalah","PROBLEMS"],["Keluaran","OUTPUT"],
  ["Tim AI Coding","AI Coding Team"],["Model AI tersedia","AVAILABLE AI MODELS"],["Misi coding","CODING MISSION"],
  ["Jalankan tim AI","Run AI team"],["Hentikan","Stop"],["Alur agen langsung","LIVE AGENT FEED"],
  ["Catatan keputusan","DECISION RECORD"],["Simpan sebagai catatan coding","Save as coding note"],
  ["Tidak ada file yang cocok.","No matching source files."],["Tidak ada keluaran.","No output yet."],
  ["Memuat file sumber…","Loading source files…"],["Memuat model AI…","Loading AI models…"],
  ["Buka file dari Explorer untuk mulai…","Open a source file from Explorer to begin…"],
  ["Studio Kode","Code Studio"],["Buat file baru","New source file"],["Cari di file saat ini","Find in current file"],
  ["Ganti dengan","Replace with"],["Berikutnya","Next"],["Ganti","Replace"],["Semua","All"],
  ["Ke baris","Go to line"],["Bungkus baris","Wrap"],["Jalankan diagnostik LSP","Run LSP diagnostics"],
  ["Perbedaan Git","Diff"],["Jalankan tugas","Run task"],["Cari dalam source…","Search in source…"],
  ["Pola file (opsional)","File pattern (optional)"],["Cari source","Search source"],
  ["TUGAS","TASKS"],["MASALAH","PROBLEMS"],["KELUARAN","OUTPUT"],["Jeda","Pause"],["Lanjutkan","Resume"],
  ["Status bahasa","LSP status"],["Sesi coding aktif","Coding session active"],["Tidak ada file terbuka.","No files open."],
  ["Simpan semua tab sebelum menyelesaikan sesi coding.","Save all tabs before finishing the coding session."],
  ["Jalankan pemeriksaan proyek","Run project checks"],["Pencarian kode sumber","Source code search"],
  ["TINJAU PATCH · TERAPKAN DENGAN PERSETUJUAN","PATCH REVIEW · EXPLICIT APPLY"],
  ["Tempel unified diff satu file dari tim AI di sini…","Paste a single-file unified diff from the AI team here…"],
  ["Validasi patch","Validate patch"],["Terapkan patch yang ditinjau","Apply reviewed patch"],
  ["Patch AI tidak pernah diterapkan otomatis. Validasi dan setujui setiap patch.","AI proposals are never applied automatically. Validate and approve each patch."],
  ["Patch valid","Patch valid"],["Patch diterapkan","Patch applied"],["Periksa kembali patch","Validate patch again"],["Gunakan diff AI terbaru","Use latest AI diff"]
]);
function buildI18nMaps(){
 const idToEn=new Map(),enToId=new Map();
 for(const [first,second] of I18N_PAIRS){
  const firstIsId=I18N_INDONESIAN_MARKERS.test(first),secondIsId=I18N_INDONESIAN_MARKERS.test(second);
  const idValue=secondIsId&&!firstIsId?second:first;
  const enValue=secondIsId&&!firstIsId?first:second;
  idToEn.set(idValue,enValue);enToId.set(enValue,idValue);
 }
 for(const [source,idValue,enValue] of I18N_MIXED_PAIRS){idToEn.set(source,enValue);enToId.set(source,idValue);}
 return {idToEn,enToId};
}
const {idToEn:I18N_ID_TO_EN,enToId:I18N_EN_TO_ID}=buildI18nMaps();

const I18N_DYNAMIC_PREFIXES = [
  ["Riwayat gagal dimuat: ","Failed to load history: "],
  ["Gagal membuka chat: ","Failed to open chat: "],
  ["Gagal menghapus chat: ","Failed to delete chat: "],
  ["Gagal memuat daftar debat: ","Failed to load debate list: "],
  ["Gagal menyembunyikan riwayat: ","Failed to hide history: "],
  ["Gagal menghentikan sesi: ","Failed to stop session: "],
  ["Kontrol jeda gagal: ","Pause control failed: "],
  ["Gagal memuat profil: ","Failed to load profile: "],
  ["Gagal menyimpan profil: ","Failed to save profile: "],
  ["Operasi manager gagal: ","Manager operation failed: "],
  ["Pencarian gagal: ","Search failed: "],
  ["Deteksi gagal: ","Detection failed: "],
  ["Deteksi model gagal: ","Model detection failed: "],
  ["Tes gagal: ","Test failed: "],
  ["Gagal menyimpan: ","Failed to save: "],
  ["Unduhan gagal: ","Download failed: "],
  ["Katalog gagal dimuat: ","Failed to load catalog: "],
  ["Status suara gagal dimuat: ","Failed to load voice status: "],
  ["Shutdown gagal: ","Shutdown failed: "],
  ["Stop gagal: ","Stop failed: "],
  ["TTS gagal: ","TTS failed: "],
  ["Mikrofon: ","Microphone: "],
  ["Gagal: ","Error: "],
  ["Kompresi berhasil","Compression completed"],
  ["Riwayat lama sudah dipadatkan menjadi ringkasan terstruktur dan checkpoint disimpan.","Older history was compacted into a structured summary and the checkpoint was saved."],
  ["Belum perlu dikompres","No compaction needed yet"],
  ["Estimasi konteks masih di bawah ambang pemicu. Riwayat lengkap dipakai tanpa pemadatan.","Estimated context is still below the trigger threshold. Full history is used without compaction."],
  ["Riwayat belum cukup panjang","History is not long enough yet"],
  ["Jumlah pesan lama belum memenuhi syarat untuk membentuk bagian tengah yang aman diringkas.","There are not enough older messages to form a safe middle section to summarize."],
  ["Belum ada bagian tengah yang aman","No safe middle section yet"],
  ["Riwayat yang perlu dipadatkan belum terpisah dari bagian awal dan pesan terbaru yang dilindungi.","History eligible for compaction is not separated from the protected opening and latest messages."],
  ["Model compressor Vulkan belum siap","Vulkan compressor model is not ready"],
  ["Tidak ada model Ollama yang sedang aktif dan terbukti 100% berada di VRAM. Kompresi dilewati; riwayat asli tetap dipakai.","No active Ollama model has been verified as fully resident in VRAM. Compaction was skipped; the original history is used."],
  ["Kompresi gagal dengan aman","Compaction safely failed"],
  ["Model ringkasan gagal dipanggil atau tidak memenuhi syarat GPU. Riwayat percakapan asli tidak dipadatkan.","The summarization model could not be called or did not meet GPU requirements. The original conversation history was not compacted."],
  ["Ringkasan tidak lolos validasi","Summary validation failed"],
  ["Struktur ringkasan tidak lengkap. Checkpoint lama dan seluruh riwayat tetap dipertahankan.","The summary structure is incomplete. The previous checkpoint and full history are preserved."],
  ["Ringkasan tidak cukup hemat","Summary is not compact enough"],
  ["Ringkasan baru tidak lebih kecil dari bagian tengah yang akan diganti. Tidak ada riwayat yang dibuang.","The new summary is not smaller than the middle section it would replace. No history was discarded."],
  ["Tidak ada penghematan bersih","No net savings"],
  ["Ukuran konteks setelah pemadatan tidak lebih kecil. Riwayat asli tetap digunakan.","The context size after compaction is not smaller. The original history remains in use."],
  ["ID arsip tidak tersedia","Archive IDs are unavailable"],
  ["ID arsip belum tersedia","Archive IDs are not available yet"],
  ["Kompresi bertahap membutuhkan ID pesan permanen agar tidak ada bagian riwayat yang terlewat.","Incremental compaction requires persistent message IDs so no part of the history is skipped."],
  ["Riwayat tidak memiliki ID pesan permanen. Kompresi tidak dijalankan untuk mencegah kehilangan konteks.","The history has no persistent message IDs. Compaction was not run to prevent context loss."],
  ["Compressor dinonaktifkan","Compressor disabled"],
  ["SIFO_PROMPT_COMPRESSION sedang dimatikan melalui konfigurasi.","SIFO_PROMPT_COMPRESSION is disabled in configuration."],
  ["Mode Vulkan tidak aktif","Vulkan mode is not active"],
  ["Kompresi membutuhkan runtime Ollama Vulkan sesuai kebijakan GPU-only.","Compaction requires the Ollama Vulkan runtime under the GPU-only policy."],
  ["Model lokal tidak ditemukan","Local model not found"],
  ["Tidak ada model Ollama lokal yang dapat dipakai sebagai model ringkasan.","No local Ollama model is available for summarization."],
  ["Respons compressor tidak valid","Invalid compressor response"],
  ["Keluaran model tidak dapat dipakai dengan aman; riwayat asli dipertahankan.","The model output cannot be used safely; the original history is preserved."],
  ["Tidak ada konteks aman untuk dikompres","No safe context available for compaction"],
  ["Konten yang tersedia dipertahankan karena tidak memenuhi syarat kompresi aman.","Available content is preserved because it does not meet safe compaction requirements."],
  ["Kompresi tidak menghasilkan pengurangan token.","Compaction did not reduce token usage."],
  ["Ringkasan checkpoint diperbarui. Pesan asli tetap tersimpan di arsip SQLite.","The checkpoint summary was updated. Original messages remain stored in the SQLite archive."],
  ["Menunggu pemicu","Waiting for trigger"],
  ["Menunggu permintaan pertama","Waiting for the first request"],
  ["Permintaan sedang dievaluasi oleh compressor.","The request is being evaluated by the compressor."],
  ["Permintaan compressor belum selesai","Compressor request did not complete"],
  ["Menghitung estimasi konteks, batas kompresi, jendela riwayat, dan kesiapan model lokal.","Calculating context estimates, compaction limits, history window, and local model readiness."],
  ["Belum dipanggil pada permintaan ini","Not called for this request"],
  ["Belum dihitung","Not calculated"],
  ["Belum diperiksa","Not checked"],
  ["Belum dibuat","Not created"],
  ["Belum dilaporkan","Not reported"],
  ["Tidak dilaporkan","Not reported"],
  ["Tidak dipakai / belum dipastikan","Not used / not verified"],
  ["VRAM penuh","Full VRAM residency"],
  ["VRAM parsial","Partial VRAM residency"],
  ["residensi belum terverifikasi","Residency not verified"],
  ["Transkrip asli tetap di SQLite","Original transcript retained in SQLite"],
  ["Riwayat asli tidak dipotong","Original history is not truncated"],
  ["Riwayat asli dipertahankan","Original history is preserved"],
  ["Pesan awal dan terbaru dilindungi; transkrip asli SQLite tidak ditimpa; tanpa CPU fallback","Opening and latest messages are protected; the original SQLite transcript is not overwritten; no CPU fallback"],
  ["Memutar karaoke","Playing karaoke"],
  ["Pemutaran selesai","Playback finished"],
  ["Audio gagal dibaca","Audio playback failed"],
  ["Dijeda","Paused"],
  ["Merekam… tekan lagi untuk berhenti.","Recording… press again to stop."],
  ["Transkripsi selesai.","Transcription complete."],
  ["Mikrofon membutuhkan HTTPS atau localhost.","The microphone requires HTTPS or localhost."],
  ["Isi subtitle/teks terlebih dahulu.","Enter subtitle/text first."],
  ["Browser gagal membaca WAV hasil TTS. Periksa log layanan SIFO.","The browser could not read the TTS WAV file. Check the SIFO service log."],
  ["Audio berhasil dibuat dan sedang diputar.","Audio was generated and is now playing."],
  ["Audio berhasil dibuat. Tekan tombol Play pada pemutar audio.","Audio was generated. Press Play on the audio player."],
  ["Membuat audio Piper…","Generating Piper audio…"],
  ["Gagal melanjutkan audio: ","Failed to resume audio: "],
  ["Riwayat disembunyikan. Data debat dan pengetahuan tetap tersimpan.","History hidden. Debate data and knowledge remain saved."],
  ["Belum ada riwayat debat.","No debate history yet"],
  ["Sembunyikan riwayat debat ini dari daftar? Data debat dan pengetahuan di database tetap disimpan.","Hide this debate from the list? Debate data and knowledge remain stored in the database."],
  ["Data debat, transkrip SQLite, dan seluruh pengetahuan hasil pembelajaran tetap disimpan.","Debate data, SQLite transcripts, and all learned knowledge remain saved."],
  ["Data debat dan pengetahuan tetap tersimpan.","Debate data and knowledge remain saved."],
  ["Misi kolaborasi dimulai","Collaboration mission started"],
  ["Kesimpulan disusun setelah proses analisis dan voting.","A conclusion will be prepared after analysis and voting."],
  ["Belum ada kesimpulan.","No conclusion yet"],
  ["Siap diputar","Ready to play"],
  ["Menunggu jawaban AI","Waiting for AI response"],
  ["Profil suara berhasil disimpan.","Voice profile saved successfully."],
  ["Tidak ada model Piper yang siap untuk bahasa ini. Periksa katalog suara dan file model.","No Piper model is ready for this language. Check the voice catalog and model files."],
  ["Memuat katalog suara resmi Piper…","Loading the official Piper voice catalog…"],
  ["Katalog suara resmi Piper","Official Piper voice catalog"],
  ["Isi subtitle/teks terlebih dahulu.","Enter subtitle/text first."],
  ["Mikrofon membutuhkan HTTPS atau localhost.","The microphone requires HTTPS or localhost."],
  ["Merekam… tekan lagi untuk berhenti.","Recording… press again to stop."],
  ["Transkripsi selesai.","Transcription complete."],
  ["Audio berhasil dibuat dan sedang diputar.","Audio was generated and is now playing."],
  ["Audio berhasil dibuat. Tekan tombol Play pada pemutar audio.","Audio was generated. Press Play on the audio player."],
  ["Browser gagal membaca WAV hasil TTS. Periksa log layanan SIFO.","The browser could not read the TTS WAV file. Check the SIFO service log."],
  ["jalan","running"],
  ["jeda","paused"],
  ["menghentikan","stopping"],
  ["dihentikan","stopped"],
  ["gagal","failed"],
  ["parsial","partial"],
  ["konsensus","consensus"],
  ["Sesi terputus. Transkrip yang sudah tersimpan tetap dapat dibuka.","Session disconnected. The saved transcript remains available."],
  ["Menyiapkan AI Collaborator...","Preparing AI Collaborator..."],
  ["Gagal memulai worker.","Failed to start the worker."],
  ["Permintaan berhenti diterima; menunggu giliran model selesai...","Stop request received; waiting for the current model turn to finish..."],
  ["Dijeda. Giliran model berikutnya menunggu perintah lanjut.","Paused. The next model turn is waiting for the resume command."],
  ["Dilanjutkan. AI kembali bekerja...","Resumed. AI is working again..."],
  ["Tidak ada respons baru. Menyusun kesimpulan dari jawaban terakhir yang berhasil.","No new responses. Building the conclusion from the most recent successful answer."],
  ["Semua agen yang masih aktif menyatakan SETUJU. Memvalidasi kesimpulan akhir...","All remaining active agents agree. Validating the final conclusion..."],
  ["Semua agen yang tersisa gagal pada putaran ini. Kesimpulan memakai jawaban terakhir yang berhasil.","All remaining agents failed in this round. The conclusion uses the most recent successful answer."],
  ["Semua model gagal sebelum menghasilkan jawaban.","All models failed before producing an answer."],
  ["Konsensus otomatis","Automatic consensus"],
  ["Tanpa batas","Unlimited"],
  ["Moderator menyusun kesimpulan dan memeriksa bukti...","The moderator is preparing the conclusion and reviewing the evidence..."],
  ["Sesi dihentikan. Kesimpulan sementara tersimpan.","Session stopped. An interim conclusion was saved."],
  ["Kesimpulan parsial disimpan; konsensus bulat belum tercapai.","A partial conclusion was saved; unanimous consensus was not reached."],
  ["Semua model gagal dan tidak ada jawaban valid untuk disimpulkan.","All models failed, and no valid answer is available to summarize."],
  ["Tidak ada model yang berhasil memberikan jawaban. Tidak ada kesimpulan yang dibuat-buat. Periksa konfigurasi provider, koneksi, API key, dan ketersediaan model, lalu mulai sesi baru.","No model successfully provided an answer. No conclusion was fabricated. Check provider configuration, connectivity, API key, and model availability, then start a new session."],
  ["Konsensus tercapai setelah ","Consensus reached after "],
  ["Kolaborasi selesai setelah ","Collaboration completed after "],
  ["Kurang dari dua agen sehat tersisa; kesepakatan lintas-AI tidak dapat diverifikasi. Jawaban valid terakhir dipertahankan.","Fewer than two healthy agents remain; cross-AI agreement cannot be verified. The last valid answer is preserved."],
  ["Sesi terputus. Transkrip yang sudah tersimpan tetap dapat dibuka.","Session disconnected. The saved transcript remains available."],
  ["Worker debat sebelumnya berhenti atau server dimulai ulang.","The previous debate worker stopped or the server restarted."],
  ["Terjadi kesalahan orkestrasi. Hasil terakhir yang valid dipertahankan.","An orchestration error occurred. The last valid result is preserved."],
  ["Menyiapkan teks TTS…","Preparing TTS text…"],
  ["Menyiapkan audio…","Preparing audio…"],
  ["Tidak ada jawaban AI yang berhasil. Tidak dibuat kesimpulan fiktif.","No AI answer succeeded. No conclusion was fabricated."]

];
const I18N_PASSTHROUGH_PREFIXES = [
  ["KESIMPULAN SEMENTARA — sesi dihentikan oleh pengguna.\n\nBerikut jawaban terakhir yang berhasil; belum dinyatakan sebagai konsensus.\n\n","INTERIM CONCLUSION — the session was stopped by the user.\n\nThe latest successful answer follows; it has not been declared a consensus.\n\n"],
  ["MODERATOR TIDAK TERSEDIA — kesimpulan diambil dari jawaban AI terakhir yang berhasil. Ini bukan verifikasi independen.\n\n","MODERATOR UNAVAILABLE — the conclusion is based on the latest successful AI answer. This is not independent verification.\n\n"],
  ["TIDAK ADA KONSENSUS BULAT. Ini adalah solusi terbaik berdasarkan argumen yang berhasil, bukan klaim bahwa semua AI setuju.\n\n","NO UNANIMOUS CONSENSUS. This is the best solution based on the successful arguments, not a claim that all AIs agree.\n\n"],
  ["Kesimpulan pemulihan dari jawaban AI terakhir yang berhasil:\\n\\n","Recovery conclusion from the latest successful AI answer:\\n\\n"]
];
function translateDynamicText(value,language){
 for(const [idPrefix,enPrefix] of I18N_PASSTHROUGH_PREFIXES){
  const source=language==="en"?idPrefix:enPrefix;
  const target=language==="en"?enPrefix:idPrefix;
  if(value.startsWith(source))return target+value.slice(source.length);
 }
 let translated=value;
 for(const [idPrefix,enPrefix] of I18N_DYNAMIC_PREFIXES){
  const source=language==="en"?idPrefix:enPrefix;
  const target=language==="en"?enPrefix:idPrefix;
  if(value.startsWith(source)){
   translated=target+value.slice(source.length);
   break;
  }
 }
 if(language==="en"){
  if(language==="en"){
   translated=translated.replace(/(Consensus reached after \d+) putaran\./,"$1 rounds.")
    .replace(/(Collaboration completed after \d+) putaran\./,"$1 rounds.");
  }else{
   translated=translated.replace(/(Consensus reached after \d+) rounds\./,"$1 putaran.")
    .replace(/(Collaboration completed after \d+) rounds\./,"$1 putaran.");
  }
  if(value.startsWith("TTS: ")){
   translated=translated
    .replace(/(\d+\/\d+) model siap/g,"$1 models ready")
    .replace(/model belum tersedia/gi,"model unavailable")
    .replace(/model belum terpasang/gi,"model not installed")
    .replace(/Model tersedia/g,"Model available")
    .replace(/Model belum tersedia/g,"Model unavailable")
    .replace(/Bawaan/g,"Built-in")
    .replace(/\bsiap\b/gi,"ready");
  }
  if(value.startsWith("Putaran kolaborasi ")){
   translated=value.replace(/^Putaran kolaborasi (\d+)/,"Collaboration round $1").replace(" dimulai..."," started...");
  }else if(/^Putaran (\d+) · .* sedang menganalisis dan menguji solusi\.\.\.$/.test(value)){
   translated=value.replace(/^Putaran (\d+) · /,"Round $1 · ").replace(" sedang menganalisis dan menguji solusi..."," is analyzing and testing the solution...");
  }else if(/^Putaran (\d+) selesai · menyimpan temuan dan menilai konsensus\.\.\.$/.test(value)){
   translated=value.replace(/^Putaran (\d+) selesai · /,"Round $1 completed · ").replace("menyimpan temuan dan menilai konsensus...","saving findings and evaluating consensus...");
  }
  if(value.startsWith("Bahasa Indonesia"))translated=translated.replace("Bahasa Indonesia","Indonesian");
  if(value.includes(" · Model tersedia")||value.includes(" · Model belum tersedia")||value.includes(" · Bawaan")){
   translated=translated.replace("Model tersedia","Model available").replace("Model belum tersedia","Model unavailable").replace("Bawaan","Built-in");
  }
  if(/^(jalan|jeda|menghentikan|dihentikan|gagal|parsial|konsensus)(?= ·)/.test(translated)){
   const states={jalan:"Running",jeda:"Paused",menghentikan:"Stopping",dihentikan:"Stopped",gagal:"Failed",parsial:"Partial",konsensus:"Consensus"};
   const match=translated.match(/^(jalan|jeda|menghentikan|dihentikan|gagal|parsial|konsensus)(?= ·)/);
   if(match)translated=translated.replace(match[1],states[match[1]]);
  }
  if(/ · Putaran [^ ]+$/.test(translated))translated=translated.replace(" · Putaran "," · Round ");
  if(/^\d+ respons · \d+ gugur$/.test(translated)){
   translated=translated.replace(/(\d+) respons · (\d+) gugur/,"$1 responses · $2 eliminated");
  }
  if(translated.includes(" · Putaran ")&&translated.includes(" ronde · Buka")){
   translated=translated.replace(/ · Putaran (\d+) ronde · Buka$/," · Round $1 rounds · Open");
  }
  if(translated.includes(" · Putaran ")&&translated.includes(" temuan tersimpan")){
   translated=translated.replace(/ · Putaran (\d+) · /," · Round $1 · ")
    .replace(/(\d+) temuan tersimpan/,"$1 findings saved");
  }
  const suffixes=[
   [" · BERJALAN"," · RUNNING"],[" · DIJEDA"," · PAUSED"],
   [" · MENGHENTIKAN"," · STOPPING"],[" · DIHENTIKAN"," · STOPPED"],
   [" · GAGAL"," · FAILED"],[" · HASIL PARSIAL"," · PARTIAL RESULT"],
   [" · KONSENSUS TERCAPAI"," · CONSENSUS REACHED"],[" · SELESAI"," · COMPLETED"]
  ];
  for(const [id,en] of suffixes)translated=translated.replace(id,en);
 }else{
  if(value.startsWith("TTS: ")){
   translated=translated
    .replace(/(\d+\/\d+) models ready/g,"$1 model siap")
    .replace(/model unavailable/gi,"model belum tersedia")
    .replace(/model not installed/gi,"model belum terpasang")
    .replace(/Model available/g,"Model tersedia")
    .replace(/Built-in/g,"Bawaan")
    .replace(/\bready\b/gi,"siap");
  }
  if(/^\d+ responses · \d+ eliminated$/.test(translated)){
   translated=translated.replace(/(\d+) responses · (\d+) eliminated/,"$1 respons · $2 gugur");
  }
  if(translated.includes(" · Round ")&&translated.includes(" rounds · Open")){
   translated=translated.replace(/ · Round (\d+) rounds · Open$/," · Putaran $1 ronde · Buka");
  }
  if(translated.includes(" · Round ")&&translated.includes(" findings saved")){
   translated=translated.replace(/ · Round (\d+) · /," · Putaran $1 · ")
    .replace(/(\d+) findings saved/,"$1 temuan tersimpan");
  }
  const suffixes=[
   [" · RUNNING"," · BERJALAN"],[" · PAUSED"," · DIJEDA"],
   [" · STOPPING"," · MENGHENTIKAN"],[" · STOPPED"," · DIHENTIKAN"],
   [" · FAILED"," · GAGAL"],[" · PARTIAL RESULT"," · HASIL PARSIAL"],
   [" · CONSENSUS REACHED"," · KONSENSUS TERCAPAI"],[" · COMPLETED"," · SELESAI"]
  ];
  for(const [en,id] of suffixes)translated=translated.replace(en,id);
 }
 return translated===value?undefined:translated;
}
function translateDocument(doc,language){
 if(!doc?.documentElement)return;
 doc.documentElement.lang=language==="en"?"en":"id";
 const tocLabel=language==="en"?"Table of Contents":"Daftar isi";
 for(const toc of doc.querySelectorAll(".article-toc")){
  toc.setAttribute("aria-label",tocLabel);
  const heading=toc.firstElementChild;
  if(heading?.tagName==="STRONG")heading.textContent=tocLabel;
 }
 const map=language==="en"?I18N_ID_TO_EN:I18N_EN_TO_ID;
 const skip=".bubble,.chat-history-item,.collab-turn p,.karaoke-line,.karaoke-display,textarea,input,[contenteditable=true],script,style,code,pre";
 const walk=()=>{
  const walker=doc.createTreeWalker(doc.body||doc.documentElement,doc.defaultView.NodeFilter.SHOW_TEXT);const nodes=[];while(walker.nextNode())nodes.push(walker.currentNode);
  for(const node of nodes){
   if(node.parentElement?.closest(skip)||!node.parentElement)continue;
   const current=node.nodeValue;
   if(node.__sifoOriginal===undefined||(node.__sifoLastSeen!==undefined&&current!==node.__sifoLastSeen)){node.__sifoOriginal=current;node.__sifoLastTranslated=undefined;}
   const original=node.__sifoOriginal,key=original.trim();
   if(!key){node.__sifoLastSeen=current;continue;}
   let translated=map.get(key)??translateDynamicText(key,language);
   if(translated===undefined&&language==="en"){let dynamic=key.replace(/(\d+\/\d+)\s+dipilih/g,"$1 selected");dynamic=dynamic.replace(/^(\d+)\s+pesan$/i,"$1 messages");if(dynamic!==key)translated=dynamic;}
   if(translated===undefined&&language!=="en"){let dynamic=key.replace(/(\d+\/\d+)\s+selected/g,"$1 dipilih");dynamic=dynamic.replace(/^(\d+)\s+messages?$/i,"$1 pesan");if(dynamic!==key)translated=dynamic;}
   if(translated!==undefined){const lead=original.match(/^\s*/)?.[0]||"",tail=original.match(/\s*$/)?.[0]||"",next=lead+translated+tail;if(node.nodeValue!==next)node.nodeValue=next;node.__sifoLastTranslated=next;}
   else if(node.__sifoLastTranslated!==undefined){if(node.nodeValue!==original)node.nodeValue=original;node.__sifoLastTranslated=undefined;}
   node.__sifoLastSeen=node.nodeValue;
  }
  const title=doc.querySelector("title");if(title){const original=title.__sifoOriginalText??title.textContent;if(title.__sifoOriginalText===undefined)title.__sifoOriginalText=original;title.textContent=map.get(original)||original;}
  const attributes=["placeholder","title","label","aria-label","aria-description","aria-valuetext","aria-roledescription","alt","data-tooltip","data-bs-title","data-original-title","data-title","data-i18n"];
  const selector=attributes.map(attr=>"["+attr+"]").join(",");
  const translateAttribute=(el,attr)=>{
   if(!el.hasAttribute(attr))return;
   const key="__sifoOriginal_"+attr,lastKey=key+"_translated",current=el.getAttribute(attr);
   if(el[key]===undefined||(el[lastKey]!==undefined&&current!==el[lastKey])){el[key]=current;el[lastKey]=undefined;}
   const original=el[key],translated=map.get(original)??translateDynamicText(original,language);
   if(translated!==undefined){if(current!==translated)el.setAttribute(attr,translated);el[lastKey]=translated;}
   else if(el[lastKey]!==undefined){if(current!==original)el.setAttribute(attr,original);el[lastKey]=undefined;}
  };
  for(const el of doc.querySelectorAll(selector))for(const attr of attributes)translateAttribute(el,attr);
  for(const el of doc.querySelectorAll("button,input[type=button],input[type=submit],input[type=reset]"))translateAttribute(el,"value");
 };
 walk();doc.__sifoLanguageObserver?.disconnect();const Observer=doc.defaultView.MutationObserver;doc.__sifoLanguageObserver=new Observer(records=>{if(doc.__sifoTranslating)return;const relevant=records.some(record=>{const target=record.target.nodeType===1?record.target:record.target.parentElement;return !target?.closest(skip);});if(relevant){doc.__sifoTranslating=true;walk();doc.__sifoTranslating=false;}});doc.__sifoLanguageObserver.observe(doc.body||doc.documentElement,{subtree:true,childList:true,characterData:true});
}

const PRESETS = {
  command:{label:"Neural Command",accent:"#00e5ff",secondary:"#ff2bd6",glow:78,particles:70,grid:65,glass:82,scanlines:22},
  matrix:{label:"Emerald Matrix",accent:"#48ff9a",secondary:"#00c8ff",glow:64,particles:52,grid:86,glass:72,scanlines:35},
  synth:{label:"Synthwave",accent:"#ff55cf",secondary:"#8b5cff",glow:92,particles:95,grid:48,glass:90,scanlines:15},
  stealth:{label:"Stealth Ops",accent:"#a4b4c7",secondary:"#4d7b9d",glow:28,particles:18,grid:24,glass:48,scanlines:0}
};

const hslHex=(h,s,l)=>{
  s/=100;l/=100;
  const k=n=>(n+h/30)%12;
  const a=s*Math.min(l,1-l);
  const f=n=>Math.round(255*(l-a*Math.max(-1,Math.min(k(n)-3,Math.min(9-k(n),1)))));
  return "#"+[f(0),f(8),f(4)].map(v=>v.toString(16).padStart(2,"0")).join("");
};
const CYBERPUNK_NAMES=["Neon Tokyo","Night City","Chrome Pulse","Synthwave","Quantum Pink","Toxic Circuit","Laser Rain","Holo District","Plasma Drive","Digital Dawn","Arcade Afterdark","Cyber Sakura","Electric Abyss","Ghost Protocol","Violet Grid","Neon Ronin"];
const COLOR_PALETTE=Array.from({length:160},(_,i)=>{
  const family=Math.floor(i/8),variant=i%8;
  const hue=(family*18+(variant%4)*3.5)%360;
  const accent=hslHex(hue,[94,100,88,96][variant%4],[52,58,48,64][Math.floor(variant/2)]);
  const secondary=hslHex((hue+[148,172,205,132][variant%4])%360,[96,100,90,98][(variant+1)%4],[60,54,66,58][Math.floor(variant/2)]);
  return {id:i+1,label:CYBERPUNK_NAMES[family%CYBERPUNK_NAMES.length]+" "+String(i+1).padStart(3,"0"),accent,secondary};
});

const THEME_BASES=[
  {name:"Cyberpunk Neon",mode:"dark",bg:"#080b16",surface:"#0c1323",surface2:"#101b2f",surface3:"#1b3150",text:"#eafaff",muted:"#8ba5bd",line:"#00e5ff",accent:"#00e5ff",secondary:"#ff2bd6"},
  {name:"Dracula",mode:"dark",bg:"#282a36",surface:"#343746",surface2:"#3d4052",surface3:"#44475a",text:"#f8f8f2",muted:"#a6accd",line:"#6272a4",accent:"#bd93f9",secondary:"#ff79c6"},
  {name:"Nord",mode:"dark",bg:"#2e3440",surface:"#3b4252",surface2:"#434c5e",surface3:"#4c566a",text:"#eceff4",muted:"#aeb9ca",line:"#5e81ac",accent:"#88c0d0",secondary:"#81a1c1"},
  {name:"Catppuccin Mocha",mode:"dark",bg:"#1e1e2e",surface:"#242438",surface2:"#313244",surface3:"#45475a",text:"#cdd6f4",muted:"#a6adc8",line:"#585b70",accent:"#cba6f7",secondary:"#f5c2e7"},
  {name:"Catppuccin Latte",mode:"light",bg:"#eff1f5",surface:"#e6e9ef",surface2:"#dce0e8",surface3:"#ccd0da",text:"#4c4f69",muted:"#6c6f85",line:"#9ca0b0",accent:"#8839ef",secondary:"#ea76cb"},
  {name:"Gruvbox Dark",mode:"dark",bg:"#282828",surface:"#32302f",surface2:"#3c3836",surface3:"#504945",text:"#ebdbb2",muted:"#bdae93",line:"#665c54",accent:"#fabd2f",secondary:"#fe8019"},
  {name:"Gruvbox Light",mode:"light",bg:"#fbf1c7",surface:"#f2e5bc",surface2:"#ebdbb2",surface3:"#d5c4a1",text:"#3c3836",muted:"#7c6f64",line:"#bdae93",accent:"#d79921",secondary:"#af3a03"},
  {name:"Tokyo Night",mode:"dark",bg:"#1a1b26",surface:"#202231",surface2:"#24283b",surface3:"#414868",text:"#c0caf5",muted:"#9aa5ce",line:"#565f89",accent:"#7aa2f7",secondary:"#bb9af7"},
  {name:"Solarized Dark",mode:"dark",bg:"#002b36",surface:"#073642",surface2:"#0b3b46",surface3:"#164b56",text:"#fdf6e3",muted:"#93a1a1",line:"#586e75",accent:"#268bd2",secondary:"#2aa198"},
  {name:"Solarized Light",mode:"light",bg:"#fdf6e3",surface:"#eee8d5",surface2:"#e5dfcc",surface3:"#d6cfba",text:"#586e75",muted:"#839496",line:"#93a1a1",accent:"#268bd2",secondary:"#2aa198"},
  {name:"One Dark Pro",mode:"dark",bg:"#282c34",surface:"#303640",surface2:"#353b45",surface3:"#3e4451",text:"#abb2bf",muted:"#828997",line:"#5c6370",accent:"#61afef",secondary:"#c678dd"},
  {name:"Rosé Pine",mode:"dark",bg:"#191724",surface:"#1f1d2e",surface2:"#26233a",surface3:"#403d52",text:"#e0def4",muted:"#908caa",line:"#6e6a86",accent:"#c4a7e7",secondary:"#ebbcba"},
  {name:"Rosé Pine Dawn",mode:"light",bg:"#faf4ed",surface:"#fffaf3",surface2:"#f2e9e1",surface3:"#dfdad9",text:"#575279",muted:"#797593",line:"#cecacd",accent:"#907aa9",secondary:"#d7827e"},
  {name:"Everforest",mode:"dark",bg:"#2d353b",surface:"#343f44",surface2:"#3d484d",surface3:"#475258",text:"#d3c6aa",muted:"#9da9a0",line:"#7fbbb3",accent:"#a7c080",secondary:"#83c092"},
  {name:"Kanagawa",mode:"dark",bg:"#1f1f28",surface:"#2a2a37",surface2:"#363646",surface3:"#54546d",text:"#dcd7ba",muted:"#a6a69c",line:"#727169",accent:"#7e9cd8",secondary:"#957fb8"},
  {name:"Monokai Pro",mode:"dark",bg:"#2d2a2e",surface:"#37343a",surface2:"#403d43",surface3:"#57545a",text:"#fcfcfa",muted:"#a9a6a0",line:"#727072",accent:"#ffd866",secondary:"#ff6188"},
  {name:"Ayu Mirage",mode:"dark",bg:"#1f2430",surface:"#242936",surface2:"#2b3240",surface3:"#3b4252",text:"#cbccc6",muted:"#707a8c",line:"#5c6773",accent:"#ffcc66",secondary:"#d4bfff"},
  {name:"Ayu Light",mode:"light",bg:"#fafafa",surface:"#ffffff",surface2:"#f0f0f0",surface3:"#d9d9d9",text:"#5c6166",muted:"#828c99",line:"#abb0b6",accent:"#f2ae49",secondary:"#55b4d4"},
  {name:"Night Owl",mode:"dark",bg:"#011627",surface:"#082238",surface2:"#0b2942",surface3:"#1d3b53",text:"#d6deeb",muted:"#7e9bb5",line:"#5f7e97",accent:"#82aaff",secondary:"#c792ea"},
  {name:"SynthWave 84",mode:"dark",bg:"#262335",surface:"#2f2b43",surface2:"#393451",surface3:"#50466b",text:"#f8f8f2",muted:"#b6a8c9",line:"#6e5f91",accent:"#ff7edb",secondary:"#36f9f6"},
  {name:"Horizon",mode:"dark",bg:"#1c1e26",surface:"#232530",surface2:"#2b2d3a",surface3:"#414458",text:"#e7e8eb",muted:"#a0a3b1",line:"#6c6f93",accent:"#e95678",secondary:"#fab795"},
  {name:"Material Palenight",mode:"dark",bg:"#292d3e",surface:"#303448",surface2:"#343a50",surface3:"#444a6a",text:"#a6accd",muted:"#8f93b8",line:"#676e95",accent:"#c792ea",secondary:"#89ddff"},
  {name:"GitHub Dark",mode:"dark",bg:"#0d1117",surface:"#161b22",surface2:"#21262d",surface3:"#30363d",text:"#e6edf3",muted:"#8b949e",line:"#484f58",accent:"#58a6ff",secondary:"#bc8cff"},
  {name:"GitHub Light",mode:"light",bg:"#ffffff",surface:"#f6f8fa",surface2:"#eaeef2",surface3:"#d0d7de",text:"#1f2328",muted:"#656d76",line:"#afb8c1",accent:"#0969da",secondary:"#8250df"},
  {name:"Iceberg",mode:"dark",bg:"#161821",surface:"#1e2132",surface2:"#252a3a",surface3:"#3e445e",text:"#c6c8d1",muted:"#8b8e9c",line:"#59607a",accent:"#84a0c6",secondary:"#a093c7"},
  {name:"Zenburn",mode:"dark",bg:"#3f3f3f",surface:"#494949",surface2:"#4f4f4f",surface3:"#5f5f5f",text:"#dcdccc",muted:"#b8b8a8",line:"#7f9f7f",accent:"#8cd0d3",secondary:"#cc9393"}
];
const THEME_VARIANTS=["Classic","Soft","Deep","Contrast","Neon","Dim"];
const THEME_PRESETS=THEME_BASES.flatMap((base,index)=>THEME_VARIANTS.map((variant,v)=>{
  const accentHue=(index*47+v*13)%360;
  const accent=v===0?base.accent:hslHex(accentHue,[72,58,88,96,100,48][v],[58,62,48,66,60,52][v]);
  const secondary=v===0?base.secondary:hslHex((accentHue+145+v*9)%360,88,[66,72,52,70,62,48][v]);
  const mix=(hex,amount)=>{const n=parseInt(hex.slice(1),16),r=n>>16,g=n>>8&255,b=n&255;const target=base.mode==="light"?255:0;const f=x=>Math.round(x+(target-x)*amount).toString(16).padStart(2,"0");return "#"+f(r)+f(g)+f(b)};
  const bg=v===2?mix(base.bg,base.mode==="light"?.08:.12):v===5?mix(base.bg,base.mode==="light"?.025:.035):base.bg;
  return {id:"theme-"+index+"-"+v,name:base.name+" "+variant,mode:base.mode,bg,surface:base.surface,surface2:base.surface2,surface3:base.surface3,text:base.text,muted:base.muted,line:base.line,accent,secondary};
}));
const THEME_BY_ID=Object.fromEntries(THEME_PRESETS.map(t=>[t.id,t]));

const UI_STYLE_OPTIONS=[
 {id:"minimal",label:"Minimal / Clean",desc:"Bersih, tenang, tanpa garis dekoratif"},
 {id:"editorial",label:"Editorial / Magazine",desc:"Tipografi editorial dan ruang lega"},
 {id:"material",label:"Material Design",desc:"Komponen berlapis dan sudut lembut"},
 {id:"glass",label:"Glassmorphism",desc:"Panel kaca transparan"},
 {id:"soft",label:"Soft UI",desc:"Lembut, rounded, minim garis"},
 {id:"brutalist",label:"Neo Brutalist",desc:"Tegas, kontras, geometris"},
 {id:"terminal",label:"Terminal / Console",desc:"Monospace dan nuansa developer"},
 {id:"corporate",label:"Corporate / SaaS",desc:"Profesional, rapi, netral"},
 {id:"paper",label:"Paper / Notebook",desc:"Hangat seperti halaman buku"},
 {id:"neumorphic",label:"Neumorphic",desc:"Kedalaman dari bayangan lembut"},
 {id:"flat",label:"Flat Design",desc:"Warna solid tanpa efek kaca"},
 {id:"aurora",label:"Aurora Gradient",desc:"Gradasi lembut dan warna atmosfer"},
 {id:"retro",label:"Retro Pixel",desc:"Sudut kotak dan aksen arcade"},
 {id:"high-contrast",label:"High Contrast",desc:"Kontras kuat dan fokus aksesibilitas"},
 {id:"cyberpunk",label:"Cyberpunk / Scanline",desc:"Neon, glow, grid, dan garis CRT"}
];
const UI_STYLE_CSS={
 minimal:".card,.model-card,.list-item,.composer,.bubble,.usage-strip,.subtitle-panel,.server-card{border:1px solid color-mix(in srgb,var(--line) 35%,transparent)!important;box-shadow:0 2px 12px #00000012!important;backdrop-filter:none!important;border-radius:12px!important}.btn,.nav button,.field input,.field textarea,.field select{box-shadow:none!important}.nav button.active{box-shadow:inset 3px 0 var(--accent)!important}.page{scrollbar-width:thin}",
 editorial:"body{font-family:Inter,ui-sans-serif,system-ui!important}.page h1,.page h2,.page h3,.chat-heading h2{font-family:Georgia,'Times New Roman',serif!important;letter-spacing:-.025em!important}.card,.model-card,.list-item,.composer,.bubble,.usage-strip,.subtitle-panel,.server-card{border:0!important;border-bottom:1px solid color-mix(in srgb,var(--line) 22%,transparent)!important;border-radius:5px!important;box-shadow:none!important;backdrop-filter:none!important}.page{padding:clamp(20px,3vw,38px)!important}.btn.primary,.send{border-radius:5px!important;box-shadow:none!important}",
 material:".card,.model-card,.list-item,.composer,.bubble,.usage-strip,.subtitle-panel,.server-card{border:0!important;border-radius:18px!important;box-shadow:0 5px 18px #00000022,0 1px 3px #00000018!important;backdrop-filter:none!important}.btn,.nav button,.field input,.field textarea,.field select{border-radius:12px!important}.nav button.active{box-shadow:none!important;background:color-mix(in srgb,var(--accent) 14%,var(--surface-2))!important}",
 glass:".card,.model-card,.list-item,.composer,.bubble,.usage-strip,.subtitle-panel,.server-card{background:color-mix(in srgb,var(--surface) 72%,transparent)!important;border:1px solid color-mix(in srgb,var(--text) 14%,transparent)!important;backdrop-filter:blur(22px) saturate(145%)!important;box-shadow:0 12px 36px #00000020!important;border-radius:18px!important}.page{background:transparent!important}",
 soft:".card,.model-card,.list-item,.composer,.bubble,.usage-strip,.subtitle-panel,.server-card{border:0!important;border-radius:22px!important;box-shadow:6px 7px 18px #00000018,-5px -5px 14px #ffffff08!important;backdrop-filter:none!important}.btn,.nav button,.field input,.field textarea,.field select{border:0!important;border-radius:16px!important}.nav button.active{box-shadow:none!important}",
 brutalist:".card,.model-card,.list-item,.composer,.bubble,.usage-strip,.subtitle-panel,.server-card{border:2px solid var(--text)!important;border-radius:0!important;box-shadow:5px 5px 0 color-mix(in srgb,var(--accent) 65%,transparent)!important;backdrop-filter:none!important}.btn,.nav button,.field input,.field textarea,.field select{border:2px solid var(--text)!important;border-radius:0!important;box-shadow:3px 3px 0 var(--accent)!important}.page h1,.page h2,.page h3{font-weight:900!important;letter-spacing:-.04em!important}",
 terminal:"body,button,input,textarea,select{font-family:'IBM Plex Mono',ui-monospace,monospace!important}.card,.model-card,.list-item,.composer,.bubble,.usage-strip,.subtitle-panel,.server-card{border:1px solid color-mix(in srgb,var(--accent) 30%,transparent)!important;border-radius:3px!important;box-shadow:none!important;backdrop-filter:none!important}.btn,.nav button{border-radius:3px!important;box-shadow:none!important}.page h1,.page h2,.page h3{letter-spacing:.02em!important;text-transform:uppercase!important}",
 corporate:".card,.model-card,.list-item,.composer,.bubble,.usage-strip,.subtitle-panel,.server-card{border:1px solid color-mix(in srgb,var(--line) 42%,transparent)!important;border-radius:10px!important;box-shadow:0 2px 7px #0000000d!important;backdrop-filter:none!important}.btn,.nav button,.field input,.field textarea,.field select{border-radius:8px!important;box-shadow:none!important}.page{padding:clamp(16px,2.2vw,30px)!important}",
 paper:"body{font-family:Georgia,'Times New Roman',serif!important}.card,.model-card,.list-item,.composer,.bubble,.usage-strip,.subtitle-panel,.server-card{background:color-mix(in srgb,var(--surface) 92%,#d9c8a4)!important;border:0!important;border-radius:3px!important;box-shadow:0 2px 8px #00000012!important;backdrop-filter:none!important}.page h1,.page h2,.page h3{font-family:Georgia,serif!important}.btn{border-radius:3px!important;box-shadow:none!important}",
 neumorphic:".card,.model-card,.list-item,.composer,.bubble,.usage-strip,.subtitle-panel,.server-card{border:0!important;border-radius:18px!important;box-shadow:7px 7px 18px #00000030,-6px -6px 16px #ffffff0a!important;backdrop-filter:none!important}.btn,.nav button,.field input,.field textarea,.field select{border:0!important;border-radius:12px!important;box-shadow:inset 1px 1px 2px #ffffff0a,3px 3px 8px #00000024!important}",
 flat:".card,.model-card,.list-item,.composer,.bubble,.usage-strip,.subtitle-panel,.server-card{border:0!important;border-radius:8px!important;box-shadow:none!important;backdrop-filter:none!important}.btn,.nav button,.field input,.field textarea,.field select{border-radius:6px!important;box-shadow:none!important}.btn.primary,.send{box-shadow:none!important}",
 aurora:".card,.model-card,.list-item,.composer,.bubble,.usage-strip,.subtitle-panel,.server-card{border:1px solid color-mix(in srgb,var(--line) 25%,transparent)!important;border-radius:18px!important;background:linear-gradient(145deg,color-mix(in srgb,var(--surface) 94%,var(--accent) 6%),var(--surface))!important;box-shadow:0 8px 30px color-mix(in srgb,var(--accent) 8%,transparent)!important;backdrop-filter:blur(10px)!important}.page{background:transparent!important}",
 retro:".card,.model-card,.list-item,.composer,.bubble,.usage-strip,.subtitle-panel,.server-card{border:2px solid var(--line)!important;border-radius:2px!important;box-shadow:4px 4px 0 color-mix(in srgb,var(--accent) 50%,transparent)!important;backdrop-filter:none!important}.btn,.nav button,.field input,.field textarea,.field select{border-radius:2px!important;box-shadow:2px 2px 0 var(--accent)!important}.page h1,.page h2,.page h3{font-family:ui-monospace,monospace!important;text-transform:uppercase!important}",
 "high-contrast":".card,.model-card,.list-item,.composer,.bubble,.usage-strip,.subtitle-panel,.server-card{border:2px solid var(--text)!important;border-radius:8px!important;box-shadow:none!important;backdrop-filter:none!important}.btn,.nav button,.field input,.field textarea,.field select{border:2px solid var(--text)!important;box-shadow:none!important}.page{font-size:1.04em!important}.muted,.hint,.description{opacity:1!important}",
 cyberpunk:".card,.model-card,.list-item,.composer,.bubble,.usage-strip,.subtitle-panel,.server-card{border:1px solid var(--line)!important;box-shadow:0 0 24px color-mix(in srgb,var(--accent) 10%,transparent)!important;backdrop-filter:blur(12px)!important}.btn.primary,.send{box-shadow:0 0 22px color-mix(in srgb,var(--accent) 28%,transparent)!important}"
};

const readPrefs=()=>{try{
 const stored=JSON.parse(localStorage.getItem("sifo-neural-prefs")||"{}");
 const merged={...DEFAULTS,...stored};
 // Migrate old saved navigation layouts so newly added modules are never omitted.
 const savedOrder=Array.isArray(stored.order)?stored.order.filter(id=>NAV.some(item=>item.id===id)):[...DEFAULTS.order];
 merged.order=[...savedOrder,...NAV.map(item=>item.id).filter(id=>!savedOrder.includes(id))];
 if(!Array.isArray(merged.hidden))merged.hidden=[];
 // Custom AI is a permanent companion tab directly below Model Matrix.
 merged.hidden=merged.hidden.filter(id=>id!=="custom-models");
 const customIndex=merged.order.indexOf("custom-models");
 if(customIndex>=0)merged.order.splice(customIndex,1);
 const modelIndex=merged.order.indexOf("models");
 merged.order.splice(modelIndex>=0?modelIndex+1:merged.order.length,0,"custom-models");
 if(!stored.uiStyle)merged.uiStyle="minimal";
 if(merged.theme==="dark"||merged.theme==="light")merged.theme=merged.theme==="light"?"theme-4-0":"theme-0-0";
 if(merged.theme==="cyberpunk-neon")merged.theme="theme-0-0";
 const selected=THEME_BY_ID[merged.theme]||THEME_BY_ID["theme-0-0"];
 const saved=(key,fallback)=>Object.prototype.hasOwnProperty.call(stored,key)?stored[key]:fallback;
 Object.assign(merged,{
  theme:selected.id,
  themeMode:saved("themeMode",selected.mode),
  themeBg:saved("themeBg",selected.bg),
  themeSurface:saved("themeSurface",selected.surface),
  themeSurface2:saved("themeSurface2",selected.surface2),
  themeSurface3:saved("themeSurface3",selected.surface3),
  themeText:saved("themeText",selected.text),
  themeMuted:saved("themeMuted",selected.muted),
  themeLine:saved("themeLine",selected.line),
  accent:saved("accent",selected.accent),
  secondary:saved("secondary",selected.secondary)
 });
 if(!stored.sidebarSlimV2){merged.sidebar=124;merged.sidebarSlimV2=true;}
 return merged;
}catch{return {...DEFAULTS,order:[...NAV.map(x=>x.id)],hidden:[]}}};
function Scene({prefs}) {
  const canvas = useRef(null);
  useEffect(() => {
    if (!prefs.scene || !["cyberpunk", "glass", "aurora"].includes(prefs.uiStyle) || !canvas.current) return;
    let cancelled = false;
    let dispose = null;
    import("./scene3d.js").then(({ initScene }) => {
      if (cancelled) return;
      initScene(canvas.current, prefs).then(cleanup => {
        if (cancelled) cleanup?.();
        else dispose = cleanup;
      }).catch(error => console.warn("[SIFO PlayCanvas] Scene unavailable:", error));
    }).catch(error => console.warn("[SIFO PlayCanvas] Scene module unavailable:", error));
    return () => { cancelled = true; dispose?.(); };
  }, [prefs.scene, prefs.uiStyle, prefs.particles, prefs.accent, prefs.secondary, prefs.grid, prefs.motion]);
  return <canvas id="sifo-playcanvas-bg" ref={canvas} aria-hidden="true" />;
}
function App(){
  const [prefs,setPrefs]=useState(readPrefs),[active,setActive]=useState("chat"),[customOpen,setCustomOpen]=useState(false),[sidebar,setSidebar]=useState(true),[legacyReady,setLegacyReady]=useState(false),[dragId,setDragId]=useState(null),[login,setLogin]=useState(false),[historyHidden,setHistoryHidden]=useState(false);
  const [compressionVisible,setCompressionVisible]=useState(()=>{try{return localStorage.getItem("sifo-show-compression-monitor")==="1"}catch{return false}});
  const [headerHeight,setHeaderHeight]=useState(()=>{try{const n=Number(localStorage.getItem("sifo-header-height-v3"));return Number.isFinite(n)&&n>=28?Math.min(240,n):72}catch{return 72}});
  const headerDrag=useRef(null);
  const startHeaderResize=(event)=>{
    if(event.button!==0&&event.pointerType==="mouse")return;
    event.preventDefault();
    event.stopPropagation();
    const handle=event.currentTarget;
    const header=document.querySelector(".topbar");
    if(!header||headerDrag.current)return;
    try{handle.setPointerCapture(event.pointerId)}catch{}
    headerDrag.current={pointerId:event.pointerId,startY:event.clientY,startHeight:header.getBoundingClientRect().height};
  };
  const moveHeaderResize=(event)=>{
    const drag=headerDrag.current;
    if(!drag||drag.pointerId!==event.pointerId)return;
    event.preventDefault();
    const next=Math.max(28,Math.min(240,Math.round(drag.startHeight+event.clientY-drag.startY)));
    setHeaderHeight(next);
  };
  const finishHeaderResize=(event)=>{
    const drag=headerDrag.current;
    if(!drag||drag.pointerId!==event.pointerId)return;
    const next=Math.max(28,Math.min(240,Math.round(document.querySelector(".topbar")?.getBoundingClientRect().height||headerHeight)));
    headerDrag.current=null;
    setHeaderHeight(next);
    try{localStorage.setItem("sifo-header-height-v3",String(next))}catch{}
    try{if(event.currentTarget.hasPointerCapture(event.pointerId))event.currentTarget.releasePointerCapture(event.pointerId)}catch{}
  };
  const cancelHeaderResize=(event)=>{
    if(headerDrag.current?.pointerId!==event.pointerId)return;
    headerDrag.current=null;
  };
  const resizeHeaderKeyboard=event=>{
    if(event.key!=="ArrowUp"&&event.key!=="ArrowDown")return;
    event.preventDefault();
    const next=Math.max(28,Math.min(240,headerHeight+(event.key==="ArrowDown"?8:-8)));
    setHeaderHeight(next);
    try{localStorage.setItem("sifo-header-height-v3",String(next))}catch{}
  };
  const frame=useRef(null),codeFrame=useRef(null);
  useEffect(()=>{
    const onLegacyMessage=event=>{
      if(event.origin!==window.location.origin||event.source!==frame.current?.contentWindow)return;
      const data=event.data;
      if(data?.source==="sifo-legacy"&&data?.type==="chat-history-visibility"&&typeof data.hidden==="boolean"){
        setHistoryHidden(data.hidden);
      }
    };
    window.addEventListener("message",onLegacyMessage);
    return ()=>window.removeEventListener("message",onLegacyMessage);
  },[]);
  const toggleLegacyHistory=()=>{
    const doc=frame.current?.contentDocument;
    if(!doc?.body)return;
    const panel=doc.getElementById("chat-history");
    const currentHidden=()=>Boolean(doc.body.classList.contains("history-hidden")||panel?.hidden);
    const before=currentHidden();
    const innerToggle=doc.getElementById("history-toggle");
    innerToggle?.click();
    const after=currentHidden();
    if(after!==before){setHistoryHidden(after);return;}
    // Fallback keeps the shell control functional if the legacy click handler
    // is not ready yet or was interrupted during initialization.
    const nextHidden=!before;
    doc.body.classList.toggle("history-hidden",nextHidden);
    if(panel){panel.hidden=nextHidden;panel.setAttribute("aria-hidden",String(nextHidden));}
    if(innerToggle){
      innerToggle.setAttribute("aria-expanded",String(!nextHidden));
      innerToggle.setAttribute("aria-label",nextHidden?"Tampilkan panel riwayat chat":"Sembunyikan panel riwayat chat");
    }
    try{
      const saved=JSON.parse(doc.defaultView.localStorage.getItem("sifo-ui-preferences")||"{}");
      saved.chatHistoryHidden=nextHidden;
      doc.defaultView.localStorage.setItem("sifo-ui-preferences",JSON.stringify(saved));
    }catch{}
    setHistoryHidden(nextHidden);
  };
  useEffect(()=>{
    const panel=frame.current?.contentDocument?.getElementById("compression-monitor");
    if(panel)panel.hidden=!compressionVisible;
  },[compressionVisible,legacyReady]);
  useEffect(()=>{localStorage.setItem("sifo-neural-prefs",JSON.stringify(prefs));document.documentElement.dataset.theme=prefs.themeMode||"dark";document.documentElement.dataset.uiStyle=prefs.uiStyle||"minimal";document.documentElement.lang=prefs.language==="en"?"en":"id";document.documentElement.style.setProperty("--neon",prefs.accent);document.documentElement.style.setProperty("--ui-bg",prefs.themeBg||"#080b16");document.documentElement.style.setProperty("--ui-surface",prefs.themeSurface||"#0c1323");document.documentElement.style.setProperty("--ui-surface-2",prefs.themeSurface2||"#101b2f");document.documentElement.style.setProperty("--ui-text",prefs.themeText||"#eafaff");document.documentElement.style.setProperty("--ui-muted",prefs.themeMuted||"#8ba5bd");document.documentElement.style.setProperty("--pink",prefs.secondary);document.documentElement.style.setProperty("--glow",String(prefs.glow/100));document.documentElement.style.setProperty("--sidebar-size",prefs.sidebar+"px");document.documentElement.style.setProperty("--font-size",prefs.font+"px");document.documentElement.style.setProperty("--sifo-font-family",prefs.fontFamily||"'Space Grotesk', Inter, system-ui, sans-serif");document.documentElement.style.setProperty("--sifo-heading-font",prefs.headingFont||"'Rajdhani', 'Arial Narrow', sans-serif");document.documentElement.style.setProperty("--sifo-mono-font",prefs.monoFont||"'JetBrains Mono', 'Fira Code', monospace");document.documentElement.style.setProperty("--sifo-font-weight",String(prefs.fontWeight||500));document.documentElement.style.setProperty("--sifo-heading-weight",String(prefs.headingWeight||700));document.documentElement.style.setProperty("--sifo-font-style",prefs.fontStyle||"normal");document.documentElement.style.setProperty("--sifo-line-height",String(prefs.lineHeight||1.45));document.documentElement.style.setProperty("--sifo-letter-spacing",String(prefs.letterSpacing||0)+"em");document.documentElement.style.setProperty("--sifo-paragraph-spacing",String(prefs.paragraphSpacing??0.65));document.documentElement.style.setProperty("--sifo-code-font-size",String(prefs.codeFontSize||13));},[prefs]);
  useEffect(()=>{if(!document.getElementById("sifo-offline-font-faces")){const style=document.createElement("style");style.id="sifo-offline-font-faces";style.textContent=offlineTtsFontCss;document.head.appendChild(style)}},[]);
  const update=(key,value)=>setPrefs(p=>({...p,[key]:value}));
  const available=useMemo(()=>[...prefs.order.map(id=>NAV.find(n=>n.id===id)).filter(Boolean),...NAV.filter(n=>!prefs.order.includes(n.id))].filter(n=>!prefs.hidden.includes(n.id)),[prefs.order,prefs.hidden]);
  const grouped=useMemo(()=>["CORE","AI TOOLS","WORKSPACE","SYSTEM"].map(group=>({group,items:available.filter(n=>n.group===group)})).filter(g=>g.items.length),[available]);
  const injectLegacy=useCallback(()=>{
    const doc=frame.current?.contentDocument;if(!doc)return;
    // The React shell owns the only visible navigation and resize control.
    // Remove the legacy iframe resizer (including its already-bound handlers)
    // so the old and new sidebars can never compete for pointer events.
    doc.getElementById("sidebar-resizer")?.remove();
    translateDocument(doc,prefs.language||"id");
    doc.getElementById("sifo-neural-skin")?.remove();
    const css=doc.createElement("style");css.id="sifo-neural-skin";
    css.textContent=offlineTtsFontCss+`
      :root{--bg:${prefs.themeBg||"#080b16"}!important;--surface:${prefs.themeSurface||"#0c1323"}!important;--surface-2:${prefs.themeSurface2||"#101b2f"}!important;--surface-3:${prefs.themeSurface3||"#1b3150"}!important;--text:${prefs.themeText||"#eafaff"}!important;--muted:${prefs.themeMuted||"#8ba5bd"}!important;--line:${prefs.themeLine||"#00e5ff"}!important;--accent:${prefs.accent}!important;--accent-2:${prefs.secondary}!important;--radius:16px!important;--shadow:0 15px 48px #0009,0 0 24px color-mix(in srgb,${prefs.accent} 9%,transparent)!important;color-scheme:${prefs.themeMode||"dark"}!important}
      html,body{background:transparent!important;color:${prefs.themeText||"#eafaff"}!important;font-size:${prefs.font}px!important;font-weight:${prefs.fontWeight||500}!important;font-style:${prefs.fontStyle||"normal"}!important;line-height:${prefs.lineHeight||1.45}!important;letter-spacing:${prefs.letterSpacing||0}em!important}body{overflow:auto!important;font-family:${prefs.fontFamily||"'Space Grotesk', Inter, system-ui, sans-serif"}!important}body *{font-family:${prefs.fontFamily||"'Space Grotesk', Inter, system-ui, sans-serif"}!important}body :is(p,li,td,th,.bubble,.article-body,.chat-stream,.message,.field,.hint,.description,.muted){font-size:${prefs.font}px!important;font-weight:${prefs.fontWeight||500}!important;font-style:${prefs.fontStyle||"normal"}!important;line-height:${prefs.lineHeight||1.45}!important;letter-spacing:${prefs.letterSpacing||0}em!important}body :is(button,input,textarea,select,label,small){font-weight:${prefs.fontWeight||500}!important;font-style:${prefs.fontStyle||"normal"}!important;line-height:${prefs.lineHeight||1.45}!important;letter-spacing:${prefs.letterSpacing||0}em!important}body :is(h1,h2,h3,h4,h5,h6,.page-title){font-family:${prefs.headingFont||"'Rajdhani', 'Arial Narrow', sans-serif"}!important;font-weight:${prefs.headingWeight||700}!important}body :is(code,pre,kbd,samp,.mono){font-family:${prefs.monoFont||"'JetBrains Mono', 'Fira Code', monospace"}!important;font-size:${prefs.codeFontSize||13}px!important}body .page :is(p,li,td,th,.bubble,.article-body){font-size:${prefs.font}px!important;font-weight:${prefs.fontWeight||500}!important;font-style:${prefs.fontStyle||"normal"}!important;line-height:${prefs.lineHeight||1.45}!important;letter-spacing:${prefs.letterSpacing||0}em!important}body .page p{margin-bottom:${prefs.paragraphSpacing??0.65}em!important}
      .topbar,.sidebar,#sidebar-resizer{display:none!important;pointer-events:none!important}.app{display:block!important;height:100dvh!important;min-height:0!important;background:transparent!important}
      .workspace{display:block!important;width:100%!important;height:100dvh!important;overflow:auto!important;background:transparent!important}
      .page{padding:clamp(12px,2vw,26px)!important;scrollbar-color:${prefs.accent} #0a1425!important}
      .card,.model-card,.list-item,.composer,.bubble,.usage-strip,.subtitle-panel,.server-card{backdrop-filter:blur(${prefs.glass/10}px)!important;background:${prefs.themeSurface}!important;color:${prefs.themeText}!important;border-color:${prefs.themeLine}!important;box-shadow:0 0 24px color-mix(in srgb,${prefs.accent} 7%,transparent)!important}
      .btn.primary,.send,.welcome-mark{background:linear-gradient(125deg,${prefs.accent},${prefs.secondary})!important;color:#04101c!important;box-shadow:0 0 22px color-mix(in srgb,${prefs.accent} 28%,transparent)!important}
      .nav button.active,.user .bubble{border-color:${prefs.accent}!important}.eyebrow,.nav button.active{color:${prefs.accent}!important}
      input,textarea,select,.field input,.field textarea,.field select{background:${prefs.themeSurface2}!important;color:${prefs.themeText}!important;border-color:${prefs.themeLine}!important}
      #customizer{background:${prefs.themeSurface||"#0c1323"}!important;color:${prefs.themeText||"#eafaff"}!important}
      
      ${prefs.compact?".page{padding:10px!important}.card{--pad:12px!important}.grid{--gap:10px!important}":""}
      ${prefs.motion?"": "*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}"}
      ${prefs.uiStyle==="cyberpunk"&&prefs.scanlines>0?"body:after{content:'';pointer-events:none;position:fixed;inset:0;z-index:9999;opacity:"+prefs.scanlines/500+";background:repeating-linear-gradient(0deg,transparent 0 2px,#7cecff 3px,transparent 4px)}":""}
      ${UI_STYLE_CSS[prefs.uiStyle]||UI_STYLE_CSS.minimal}
      /* User typography choices override theme-specific display fonts. */
      body,body :is(button,input,textarea,select,label,p,li,td,th,.bubble,.article-body,.chat-stream,.message,.field,.hint,.description,.muted){font-family:${prefs.fontFamily||"'Space Grotesk', Inter, system-ui, sans-serif"}!important}
      body :is(h1,h2,h3,h4,h5,h6,.page-title){font-family:${prefs.headingFont||"'Rajdhani', 'Arial Narrow', sans-serif"}!important;font-weight:${prefs.headingWeight||700}!important}
      body :is(code,pre,kbd,samp,.mono){font-family:${prefs.monoFont||"'JetBrains Mono', 'Fira Code', monospace"}!important;font-size:${prefs.codeFontSize||13}px!important}
      /* One dismissible history drawer shared by the React shell and legacy workspace. */
      @media(min-width:901px){
        .app{display:grid!important;grid-template-columns:minmax(0,1fr)!important;grid-template-rows:minmax(0,1fr)!important;height:100dvh!important;width:100%!important;min-width:0!important}
        .workspace{grid-column:1!important;grid-row:1!important;min-width:0!important;width:100%!important;height:100dvh!important}
      }
      #chat-history.chat-history-panel{display:grid!important;position:fixed!important;top:0!important;right:0!important;bottom:0!important;left:auto!important;z-index:80!important;width:min(320px,88vw)!important;min-width:0!important;height:100dvh!important;max-height:none!important;margin:0!important;padding:12px!important;border:0!important;border-left:1px solid var(--line)!important;border-radius:0!important;box-shadow:-18px 0 40px #0008!important;overflow:hidden!important}
      #chat-history[hidden],body.history-hidden #chat-history{display:none!important}
      #chat-history .chat-history-list{min-height:0!important;max-height:none!important;overflow-y:auto!important}
      .chat-history-heading{padding-inline:8px!important;font-size:10px!important;letter-spacing:1px!important}
      .chat-history-item{padding:5px!important}
      .chat-layout{width:100%!important;max-width:none!important;padding-inline:5px!important}
      .chat-stream{padding-inline:2px!important}
      .msg-row.ai{width:100%!important;max-width:none!important}
      .msg-row.user{max-width:100%!important}
      #page-chat{height:100dvh!important;min-height:0!important;padding:0!important;overflow:hidden!important}
      .workspace:has(> #page-chat.active){overflow:visible!important}
      #page-chat.active{display:flex!important;min-height:0!important;overflow:visible!important}
      #page-chat .chat-layout{display:flex!important;flex:1 1 auto!important;height:100%!important;min-height:0!important;flex-direction:column!important;padding:0 5px!important}
      #page-chat .chat-stream{flex:1 1 0!important;min-height:0!important}
      #page-chat .composer-wrap{flex:0 0 auto!important}
      ${prefs.ttsVisible===false?"#page-chat .subtitle-panel{display:none!important;}":""}
      #page-chat .subtitle-panel{flex:0 0 auto!important;align-self:stretch!important;width:min(200%,calc(100vw - 24px))!important;max-width:calc(100vw - 24px)!important;position:relative!important;left:50%!important;transform:translateX(-50%)!important;margin:auto 0 0!important;padding:6px 10px!important;border-radius:10px 10px 0 0!important;box-shadow:none!important}
      #page-chat .subtitle-head{margin:0 0 2px!important;font-size:9px!important;gap:6px!important}
      #page-chat .subtitle-live{padding:2px 6px!important;font-size:8px!important}
      #page-chat .karaoke-display{display:flex!important;align-items:center!important;height:${Math.max(58,Number(prefs.ttsHeight)||43)}px!important;min-height:${Math.max(58,Number(prefs.ttsHeight)||43)}px!important;max-height:${Math.max(58,Number(prefs.ttsHeight)||43)}px!important;margin:0 0 3px!important;padding:7px 14px!important;border-radius:9px!important;font-size:clamp(${Math.max(18,Number(prefs.ttsFontSize)||14)}px,2.4vw,34px)!important;font-family:${prefs.ttsFont||"Arial, sans-serif"}!important;font-weight:${prefs.ttsWeight||600}!important;color:${prefs.ttsColor||"#eafaff"}!important;line-height:${prefs.ttsLineHeight||1.15}!important;letter-spacing:${prefs.ttsLetterSpacing||0}em!important;white-space:nowrap!important}\n      #page-chat .karaoke-line{display:block!important;flex:1 1 auto!important;width:100%!important;max-width:100%!important;min-width:0!important;height:auto!important;max-height:2.3em!important;white-space:normal!important;overflow-x:hidden!important;overflow-y:auto!important;scrollbar-width:thin!important;overscroll-behavior:contain!important;text-overflow:clip!important;overflow-wrap:break-word!important;word-break:normal!important;-webkit-box-orient:initial!important;-webkit-line-clamp:unset!important;text-align:${prefs.ttsAlign||"center"}!important;line-height:${prefs.ttsLineHeight||1.15}!important;letter-spacing:${prefs.ttsLetterSpacing||0}em!important;font-size:inherit!important;font-family:${prefs.ttsFont||"Arial, sans-serif"}!important;font-weight:${prefs.ttsWeight||600}!important;color:${prefs.ttsColor||"#eafaff"}!important}\n      #page-chat .karaoke-two-lines{display:flex!important;flex-direction:column!important;align-items:stretch!important;justify-content:center!important;gap:0!important;width:100%!important;height:100%!important;min-width:0!important;overflow:hidden!important}\n      #page-chat .karaoke-context-line,#page-chat .karaoke-upcoming-line{display:none!important}\n      #page-chat .karaoke-line mark{padding:1px 3px!important}\n      @media(max-width:680px){#page-chat .karaoke-display{font-size:clamp(17px,3.8vw,27px)!important;padding:6px 9px!important}}
      #page-chat .audio-controls{gap:4px!important;margin-top:2px!important}
      #page-chat .audio-controls .btn{padding:4px 7px!important;font-size:10px!important}
      #page-chat .audio-controls label{font-size:9px!important}
      #page-chat .audio-controls .select{max-width:72px!important;padding:3px 5px!important;font-size:9px!important}
      #page-chat .audio-controls #audio-seek{width:clamp(80px,11vw,145px)!important;min-width:65px!important}
      /* Compact model picker and New Chat controls to give the conversation more room. */
      #page-chat .chat-toolbar{padding:2px 0 2px!important}
      #page-chat .chat-heading{min-height:28px!important;gap:4px!important}
      #page-chat .chat-toolbar-actions{display:flex!important;flex:0 0 auto!important;flex-wrap:nowrap!important;gap:4px!important;width:auto!important}
      #page-chat .chat-toolbar-actions #model-select{width:190px!important;min-width:0!important;max-width:190px!important;padding:6px 7.2px!important;font-size:12px!important}
      #page-chat .chat-toolbar-actions #model-refresh{width:26px!important;height:26px!important;flex:0 0 26px!important;font-size:12px!important}
      #page-chat .chat-toolbar-actions #new-chat-btn{width:28px!important;min-width:28px!important;max-width:28px!important;padding:5px 0!important;font-size:12px!important;line-height:1!important;white-space:nowrap!important}
      #page-chat .chat-toolbar-actions #chat-fullscreen{width:26px!important;height:26px!important;flex:0 0 26px!important}
      /* Compact message composer: half-height feel, docked immediately above karaoke/TTS. */
      #page-chat .composer-wrap{padding:2px 0 0!important;margin:0!important;gap:0!important}
      #page-chat .composer{min-height:0!important;gap:5px!important;padding:4px 7px!important;border-radius:12px!important}
      #page-chat .composer textarea{min-height:22px!important;max-height:72px!important;padding:4px 5px!important;line-height:1.35!important;font-size:12px!important}
      #page-chat .composer .icon-btn{width:26px!important;height:26px!important;min-width:26px!important;padding:3px!important;font-size:12px!important}
      #page-chat .composer .send{padding:6px 10px!important;border-radius:9px!important;font-size:10px!important;line-height:1.2!important}
      #page-chat .composer #stop-btn{padding:5px 7px!important;font-size:10px!important}
      #page-chat .composer-wrap .status{min-height:9px!important;padding:1px 4px!important;font-size:9px!important}
      #page-chat .subtitle-panel{margin-top:2px!important}
      #page-chat .chat-stream{padding-top:3px!important;padding-inline:1px!important}
      #page-chat .msg-row.ai{width:100%!important;max-width:100%!important;align-self:stretch!important}
      #page-chat .msg-row.ai .bubble{width:100%!important;max-width:none!important;min-width:0!important;box-sizing:border-box!important}
      #page-chat .msg-row.ai .article-body{width:100%!important;max-width:none!important}
      #page-chat .msg-row.ai .article-body p{width:100%!important;max-width:none!important}
      #page-chat .msg-row.ai .article-body table{width:100%!important;max-width:100%!important}
      /* Keep both speaker bubbles full-width in the live React workspace. */
      #page-chat .msg-row.ai,
      #page-chat .msg-row.user{display:flex!important;width:100%!important;max-width:100%!important;min-width:0!important;align-self:stretch!important;align-items:stretch!important}
      #page-chat .msg-row.ai .bubble,
      #page-chat .msg-row.user .bubble{display:block!important;width:100%!important;max-width:100%!important;min-width:0!important;box-sizing:border-box!important}
      #page-chat .msg-row.user .meta{align-self:flex-end!important;text-align:right!important}
      /* Shrink the TTS and Copy/Retry rails uniformly for AI and user messages. */
      #page-chat .msg-row .bubble-actions{display:flex!important;align-items:center!important;justify-content:flex-start!important;flex-wrap:nowrap!important;width:fit-content!important;max-width:70%!important;min-height:0!important;gap:4px!important;margin:7px 0 0!important;padding:4px 6px!important;border-radius:8px!important;box-sizing:border-box!important}
      #page-chat .msg-row .bubble-action-group{display:flex!important;align-items:center!important;gap:4px!important;min-width:0!important}
      #page-chat .msg-row .bubble-tts-actions{flex:0 0 auto!important;margin:0!important}
      #page-chat .msg-row .bubble-tts-actions::before{content:"TTS";display:inline-flex;align-items:center;margin-right:2px;color:var(--muted);font-size:8px;font-weight:800;letter-spacing:.07em}
      #page-chat .msg-row .bubble-utility-actions{flex:0 0 auto!important;justify-content:flex-start!important;margin:0!important;padding-left:5px!important;border-left:1px solid var(--line)}
      #page-chat .msg-row .bubble-actions button{display:grid!important;place-items:center!important;min-width:22px!important;width:auto!important;height:20px!important;padding:0 6px!important;border-radius:6px!important;font-size:8px!important;line-height:1!important}
      #page-chat .msg-row .bubble-tts-actions button{min-width:21px!important;width:21px!important;height:20px!important;padding:0!important}
      #page-chat .msg-row .bubble-utility-actions button{min-width:25px!important;height:20px!important;padding:0 6px!important}
      @media(max-width:720px){
        #page-chat .msg-row .bubble-actions{max-width:85%!important;gap:3px!important;padding:4px 5px!important}
        #page-chat .msg-row .bubble-action-group{gap:3px!important}
        #page-chat .msg-row .bubble-tts-actions::before{font-size:7px;margin-right:1px}
        #page-chat .msg-row .bubble-utility-actions{padding-left:4px!important}
        #page-chat .msg-row .bubble-actions button{min-width:21px!important;height:19px!important;padding:0 5px!important;font-size:8px!important}
        #page-chat .msg-row .bubble-tts-actions button{min-width:20px!important;width:20px!important;height:19px!important;padding:0!important}
        #page-chat .msg-row .bubble-utility-actions button{min-width:24px!important;height:19px!important;padding:0 5px!important}
      }
      @media(max-width:380px){
        #page-chat .msg-row .bubble-actions{max-width:100%!important}
        #page-chat .msg-row .bubble-tts-actions::before{content:"♫"}
      }
      .global-appearance-section .palette-section{margin:0 0 12px!important;padding:10px!important;background:rgba(5,14,28,.42)!important}
      .global-appearance-section .palette-section h3{margin-bottom:9px!important}
      @media(max-width:680px){
        #page-chat .chat-toolbar-actions{gap:3px!important}
        #page-chat .chat-toolbar-actions #model-select{width:min(145px,38vw)!important;max-width:min(145px,38vw)!important;min-width:0!important;padding:6px 6.4px!important;font-size:10.8px!important}
        #page-chat .chat-toolbar-actions #new-chat-btn{width:26px!important;max-width:26px!important;min-width:26px!important;padding:4px 0!important;font-size:11px!important}
      }
      @media(max-width:900px){
        .app{display:block!important;height:100dvh!important}
        .workspace{height:100dvh!important}
        #chat-history.chat-history-panel{position:fixed!important;top:0!important;right:0!important;bottom:0!important;left:auto!important;width:min(280px,85vw)!important;height:100dvh!important;z-index:80!important;border-radius:12px 0 0 12px!important;box-shadow:-15px 0 40px #0009!important}
        #chat-history[hidden],body.history-hidden #chat-history{display:none!important}
        .chat-layout{padding-inline:5px!important}
        #page-chat{height:100dvh!important}
        #page-chat .subtitle-panel{margin-top:auto!important}
      }

    `;
    doc.getElementById("sifo-neural-skin")?.remove();doc.head.appendChild(css);
    const oldNav=doc.querySelectorAll("[data-page]");oldNav.forEach(el=>{if(el.dataset.page===active)el.click()});
    if(!doc.body.dataset.neuralBound){doc.body.dataset.neuralBound="1";doc.addEventListener("click",e=>{const nav=e.target.closest("[data-page]");if(nav)setActive(nav.dataset.page);});}
  },[prefs,active]);
  const onFrameLoad=()=>{setLegacyReady(true);try{const d=frame.current.contentDocument;if(d?.location.pathname.includes("/accounts/login")){setLogin(true);return}setLogin(false);injectLegacy();translateDocument(d,prefs.language||"id");const panel=d.getElementById("chat-history");setHistoryHidden(Boolean(d.body.classList.contains("history-hidden")||panel?.hidden))}catch{setLogin(false)}};
  useEffect(()=>{if(legacyReady)injectLegacy()},[legacyReady,injectLegacy]);
  useEffect(()=>{document.documentElement.lang=prefs.language==="en"?"en":"id";translateDocument(document,prefs.language||"id");if(frame.current?.contentDocument)translateDocument(frame.current.contentDocument,prefs.language||"id");if(codeFrame.current?.contentDocument)translateDocument(codeFrame.current.contentDocument,prefs.language||"id")},[prefs.language,legacyReady,active]);
  useEffect(()=>{let cancelled=false;(async()=>{try{const r=await fetch("/api/stats/",{credentials:"same-origin"});if(r.status===401||r.redirected&&r.url.includes("/accounts/login")){if(!cancelled){setLogin(true);window.location.assign("/accounts/login/?next=/")}}}catch{}})();return()=>{cancelled=true}},[]);
  const go=id=>{setActive(id);if(id==="code-studio")return;const d=frame.current?.contentDocument;const target=d?.querySelector('[data-page="'+id+'"]');if(target)target.click();else if(id==="settings")d?.querySelector('[data-page="settings"]')?.click();};
  const reorder=(target)=>{if(!dragId||dragId===target)return;setPrefs(p=>{const a=[...p.order],from=a.indexOf(dragId),to=a.indexOf(target);if(from<0||to<0)return p;a.splice(from,1);a.splice(to,0,dragId);return {...p,order:a}});setDragId(null)};
  const reset=()=>setPrefs({...DEFAULTS,order:NAV.map(x=>x.id)});
  const applyPreset=id=>{const p=PRESETS[id];if(p)setPrefs(v=>({...v,...p,layout:id}))};
  const applyPalette=p=>setPrefs(v=>({...v,accent:p.accent,secondary:p.secondary,layout:"custom"}));
  const applyTheme=id=>{const t=THEME_BY_ID[id];if(t)setPrefs(v=>({...v,theme:t.id,themeMode:t.mode,themeBg:t.bg,themeSurface:t.surface,themeSurface2:t.surface2,themeSurface3:t.surface3,themeText:t.text,themeMuted:t.muted,themeLine:t.line,accent:t.accent,secondary:t.secondary,layout:"custom"}))};
  const toggleHidden=id=>setPrefs(p=>({...p,hidden:p.hidden.includes(id)?p.hidden.filter(x=>x!==id):[...p.hidden,id]}));
  return <div className={"app-shell ui-"+(prefs.uiStyle||"minimal")+" "+(!prefs.motion?"no-motion":"")}>
    <Scene prefs={prefs}/>
    <div className="ambient ambient-a"/><div className="ambient ambient-b"/><div className="scan-overlay" style={{opacity:prefs.uiStyle==="cyberpunk"?prefs.scanlines/180:0}}/>
    <header className="topbar" style={{"--sifo-header-height":headerHeight+"px","--header-scale":Math.max(.38,Math.min(1.5,headerHeight/74))}}>
      <button className="hamburger" onClick={()=>setSidebar(v=>!v)} aria-label={sidebar?"Tutup navigasi":"Buka navigasi"} aria-expanded={sidebar} title={sidebar?"Tutup panel kiri":"Buka panel kiri"}>☰</button>
      <div className="brand" aria-label="SIFO"><div className="brand-logo">S</div><div className="brand-wordmark"><strong>SIFO</strong></div></div>
      <div className="top-center"><span className="live-dot"/> SYSTEM ONLINE <i/> NEURAL INTERFACE 3D</div>
      <div className="top-actions"><button type="button" className="top-icon tts-visibility-toggle" aria-label={prefs.ttsVisible===false?"Tampilkan panel TTS":"Sembunyikan panel TTS"} aria-pressed={prefs.ttsVisible!==false} title={prefs.ttsVisible===false?"Tampilkan TTS":"Sembunyikan TTS"} onClick={()=>update("ttsVisible",prefs.ttsVisible===false)}><span aria-hidden="true">♫</span><span className="tts-toggle-label">TTS</span></button><button type="button" className="top-icon token-status-toggle" aria-label={compressionVisible?"Sembunyikan status token dan compressor":"Tampilkan status token dan compressor"} aria-pressed={compressionVisible} title={compressionVisible?"Sembunyikan status token":"Tampilkan status token"} onClick={()=>{if(active!=="chat")go("chat");const next=!compressionVisible;try{localStorage.setItem("sifo-show-compression-monitor",next?"1":"0")}catch{}setCompressionVisible(next)}}><span aria-hidden="true">#</span></button><button type="button" className="top-icon" aria-label={historyHidden?"Tampilkan riwayat chat":"Sembunyikan riwayat chat"} aria-pressed={!historyHidden} title={historyHidden?"Tampilkan riwayat chat":"Sembunyikan riwayat chat"} onClick={toggleLegacyHistory}>▤</button><button className="top-icon" onClick={()=>setCustomOpen(true)} title="Kustomisasi bebas">⚙</button><form method="post" action="/accounts/logout/"><input type="hidden" name="csrfmiddlewaretoken" value={document.cookie.match(/csrftoken=([^;]+)/)?.[1]||""}/><button className="top-icon" title="Keluar">⇥</button></form></div>
      <div className="topbar-resizer" role="separator" tabIndex={0} aria-orientation="horizontal" aria-label="Tarik batas bawah untuk mengubah tinggi header" aria-valuemin={28} aria-valuemax={240} aria-valuenow={headerHeight} title="Tarik area bawah header ke atas atau ke bawah" onPointerDown={startHeaderResize} onPointerMove={moveHeaderResize} onPointerUp={finishHeaderResize} onPointerCancel={cancelHeaderResize} onLostPointerCapture={cancelHeaderResize} onKeyDown={resizeHeaderKeyboard}><span className="resize-grip"/></div>
    </header>
    <div className={"body-grid "+(!sidebar?"sidebar-collapsed":"")}>
      <aside className={"sidebar "+(sidebar?"":"collapsed")}>
        <div className="side-caption">NAVIGATION MATRIX <span>01</span></div>
        {grouped.map(g=><section className="nav-group" key={g.group}><div className="group-label">{g.group}</div>{g.items.map(n=><button key={n.id} draggable onDragStart={()=>setDragId(n.id)} onDragOver={e=>e.preventDefault()} onDrop={()=>reorder(n.id)} onClick={()=>go(n.id)} className={"nav-item "+(active===n.id?"active":"")} title={n.desc}><span className="nav-icon">{n.icon}</span><span className="nav-copy"><b>{n.label}</b><small>{n.desc}</small></span><span className="nav-arrow">›</span></button>)}</section>)}
        <div className="sidebar-bottom"><div className="core-status"><span className="live-dot"/> <span>LOCAL ENGINE</span><b>READY</b></div><small>DRAG ITEMS TO REORDER</small></div>
      </aside>
      <div
        className={"outer-sidebar-resizer "+(!sidebar?"is-disabled":"")}
        role="separator"
        aria-orientation="vertical"
        aria-label="Ubah lebar sidebar"
        aria-valuemin={110}
        aria-valuemax={420}
        aria-valuenow={prefs.sidebar}
        title="Seret untuk mengubah lebar menu kiri"
        onPointerDown={e=>{if(!sidebar)return;e.preventDefault();e.currentTarget.setPointerCapture(e.pointerId);e.currentTarget.dataset.resizing="true";}}
        onPointerMove={e=>{if(e.currentTarget.dataset.resizing!=="true"||!e.buttons)return;const bounds=e.currentTarget.parentElement.getBoundingClientRect();update("sidebar",Math.max(110,Math.min(420,Math.round(e.clientX-bounds.left))));}}
        onPointerUp={e=>{e.currentTarget.dataset.resizing="false";if(e.currentTarget.hasPointerCapture(e.pointerId))e.currentTarget.releasePointerCapture(e.pointerId);}}
        onPointerCancel={e=>{e.currentTarget.dataset.resizing="false";}}
        onLostPointerCapture={e=>{e.currentTarget.dataset.resizing="false";}}
      />
      <main className={"main-area "+(active==="chat"?"chat-focused":"")}>
        {active!=="code-studio"&&<div className="workspace-heading"><div><div className="overline">SIFO / {active.toUpperCase()} / <span>SESSION</span></div><h1>{NAV.find(n=>n.id===active)?.label||"Neural Workspace"}</h1><p>{NAV.find(n=>n.id===active)?.desc||"Modular AI workspace"}</p></div><div className="workspace-actions"><span className="secure-pill">⌁ PRIVATE SESSION</span><button className="small-action" type="button" onClick={()=>{const d=frame.current?.contentDocument;const panel=d?.getElementById("customizer");if(panel?.classList.contains("open"))d?.getElementById("customizer-close")?.click();else d?.getElementById("customize-btn")?.click();}}>ADVANCED UI</button><button className="small-action bright" onClick={()=>{go("chat");frame.current?.contentDocument?.getElementById("new-chat-btn")?.click()}}>＋ NEW CHAT</button></div></div>}
        <div className="legacy-frame-wrap" style={{display:active==="code-studio"?"none":"block"}}><iframe ref={frame} title="SIFO full feature workspace" src="/legacy/" onLoad={onFrameLoad} allow="microphone; clipboard-read; clipboard-write" /></div>
        <div className="legacy-frame-wrap code-frame-wrap" style={{display:active==="code-studio"?"block":"none"}}><iframe ref={codeFrame} title="SIFO Code Studio" src="/coding-studio/" loading="lazy" onLoad={()=>{const d=codeFrame.current?.contentDocument;if(d)translateDocument(d,prefs.language||"id")}} allow="clipboard-read; clipboard-write" /></div>
        {!legacyReady&&active!=="code-studio"&&<div className="loading-cover"><div className="loader-orb"/><b>BOOTING NEURAL CORE</b><small>CONNECTING TO LOCAL AI SERVICES</small></div>}
      </main>
    </div>
    {customOpen&&<div className="custom-backdrop" onMouseDown={e=>{if(e.target===e.currentTarget)setCustomOpen(false)}}><section className="custom-panel">
      <div className="custom-head"><div><span className="overline">PERSONALIZATION ENGINE</span><h2>Customize your universe</h2><p>Atur hampir seluruh tampilan workspace.</p></div><button className="close" onClick={()=>setCustomOpen(false)}>×</button></div>
      <div className="custom-section"><h3>BAHASA ANTARMUKA / UI LANGUAGE</h3><label className="switch-row">Bahasa antarmuka<select value={prefs.language||"id"} onChange={e=>update("language",e.target.value)}><option value="id">🇮🇩 Bahasa Indonesia</option><option value="en">🇬🇧 English</option></select></label><p className="palette-caption">Pilihan ini mengubah bahasa Web UI. Bahasa suara TTS diatur terpisah.</p></div>
      <div className="preset-grid">{Object.entries(PRESETS).map(([id,p])=><button key={id} onClick={()=>applyPreset(id)} className={"preset "+(prefs.layout===id?"selected":"")}><span style={{background:p.accent,boxShadow:"0 0 15px "+p.accent}}/><b>{p.label}</b></button>)}</div>
      
      <div className="custom-section global-appearance-section"><h3>GLOBAL APPEARANCE</h3><div className="custom-section palette-section"><h3>160 CYBERPUNK COLOR THEMES</h3><p className="palette-caption">160 kombinasi neon cyberpunk unik: Tokyo night, synthwave, plasma, toxic circuit, holographic violet, dan lainnya. Pilih satu untuk menerapkan dua warna aksen sekaligus.</p><div className="color-palette-grid">{COLOR_PALETTE.map(p=><button key={p.id} type="button" className={"color-swatch "+(prefs.accent===p.accent&&prefs.secondary===p.secondary?"selected":"")} title={p.label+" · "+p.accent+" / "+p.secondary} aria-label={p.label} onClick={()=>applyPalette(p)} style={{background:"linear-gradient(135deg,"+p.accent+" 0 48%, "+p.secondary+" 52% 100%)"}}><span>{p.id}</span></button>)}</div></div><label className="switch-row">Color theme<select value={prefs.theme} onChange={e=>applyTheme(e.target.value)}>{THEME_PRESETS.map(t=><option key={t.id} value={t.id}>{t.name} · {t.mode==="dark"?"Dark":"Light"}</option>)}</select></label><label className="switch-row">Interface style<select value={prefs.uiStyle} onChange={e=>update("uiStyle",e.target.value)}>{UI_STYLE_OPTIONS.map(s=><option key={s.id} value={s.id}>{s.label}</option>)}</select></label><p className="palette-caption">15 gaya visual berbeda. Garis CRT dan scanline hanya aktif pada Cyberpunk.</p><label className="switch-row">Compact layout<input type="checkbox" checked={prefs.compact} onChange={e=>update("compact",e.target.checked)}/></label></div><div className="custom-section"><h3>COLOR DNA</h3><div className="color-row"><label>Primary neon<input type="color" value={prefs.accent} onChange={e=>update("accent",e.target.value)}/></label><label>Secondary neon<input type="color" value={prefs.secondary} onChange={e=>update("secondary",e.target.value)}/></label></div><label className="range-label">Glow intensity <b>{prefs.glow}%</b><input type="range" min="0" max="100" value={prefs.glow} onChange={e=>update("glow",+e.target.value)}/></label></div>
      <div className="custom-section"><h3>3D ENVIRONMENT</h3><label className="switch-row">3D particles / holographic scene<input type="checkbox" checked={prefs.scene} onChange={e=>update("scene",e.target.checked)}/></label><label className="range-label">Particle density <b>{prefs.particles}</b><input type="range" min="12" max="160" value={prefs.particles} onChange={e=>update("particles",+e.target.value)}/></label><label className="range-label">Perspective grid <b>{prefs.grid}%</b><input type="range" min="0" max="100" value={prefs.grid} onChange={e=>update("grid",+e.target.value)}/></label></div>
      <div className="custom-section"><h3>INTERFACE & MOTION</h3><label className="range-label">Glass transparency <b>{prefs.glass}%</b><input type="range" min="0" max="100" value={prefs.glass} onChange={e=>update("glass",+e.target.value)}/></label><label className="range-label">Scanline intensity <b>{prefs.scanlines}%</b><input type="range" min="0" max="80" value={prefs.scanlines} onChange={e=>update("scanlines",+e.target.value)}/></label><label className="switch-row">Animations<input type="checkbox" checked={prefs.motion} onChange={e=>update("motion",e.target.checked)}/></label><label className="switch-row">Compact workspace<input type="checkbox" checked={prefs.compact} onChange={e=>update("compact",e.target.checked)}/></label><label className="range-label">Sidebar width <b>{prefs.sidebar}px</b><input type="range" min="110" max="420" value={prefs.sidebar} onChange={e=>update("sidebar",+e.target.value)}/></label><label className="range-label">Font size <b>{prefs.font}px</b><input type="range" min="10" max="24" value={prefs.font} onChange={e=>update("font",+e.target.value)}/></label></div>
      <div className="custom-section"><h3>GLOBAL TYPOGRAPHY / TIPOGRAFI GLOBAL</h3><p className="palette-caption">Atur font seluruh workspace, teks chat, kontrol, judul, dan kode. Pilihan disimpan otomatis di browser ini; font katalog menggunakan aset lokal yang tersedia.</p>
        <label className="switch-row">Font utama workspace<select value={prefs.fontFamily} onChange={e=>update("fontFamily",e.target.value)}><optgroup label="100 katalog font lokal">{TTS_FONTS.map(font=><option key={"ui-"+font} value={`'${font}', sans-serif`}>{font}</option>)}</optgroup><optgroup label="System fonts"><option value="Arial, sans-serif">Arial</option><option value="Verdana, sans-serif">Verdana</option><option value="Tahoma, sans-serif">Tahoma</option><option value="Georgia, serif">Georgia</option><option value="'Times New Roman', serif">Times New Roman</option><option value="system-ui, sans-serif">System UI</option></optgroup></select></label>
        <label className="switch-row">Font judul / heading<select value={prefs.headingFont} onChange={e=>update("headingFont",e.target.value)}><optgroup label="100 katalog font lokal">{TTS_FONTS.map(font=><option key={"heading-"+font} value={`'${font}', sans-serif`}>{font}</option>)}</optgroup><optgroup label="System fonts"><option value="'Rajdhani', 'Arial Narrow', sans-serif">Rajdhani</option><option value="Arial, sans-serif">Arial</option><option value="Georgia, serif">Georgia</option><option value="system-ui, sans-serif">System UI</option></optgroup></select></label>
        <label className="switch-row">Font kode / terminal<select value={prefs.monoFont} onChange={e=>update("monoFont",e.target.value)}><optgroup label="Monospace fonts"><option value="'JetBrains Mono', 'Fira Code', monospace">JetBrains Mono</option><option value="'Fira Code', monospace">Fira Code</option><option value="'IBM Plex Mono', monospace">IBM Plex Mono</option><option value="'Source Code Pro', monospace">Source Code Pro</option><option value="'Roboto Mono', monospace">Roboto Mono</option><option value="'Ubuntu Mono', monospace">Ubuntu Mono</option><option value="monospace">System Monospace</option></optgroup></select></label>
        <label className="switch-row">Ketebalan teks utama<select value={String(prefs.fontWeight)} onChange={e=>update("fontWeight",+e.target.value)}><option value="300">Light 300</option><option value="400">Normal 400</option><option value="500">Medium 500</option><option value="600">Semi-bold 600</option><option value="700">Bold 700</option><option value="800">Extra-bold 800</option><option value="900">Black 900</option></select></label>
        <label className="switch-row">Ketebalan judul<select value={String(prefs.headingWeight)} onChange={e=>update("headingWeight",+e.target.value)}><option value="400">Normal 400</option><option value="500">Medium 500</option><option value="600">Semi-bold 600</option><option value="700">Bold 700</option><option value="800">Extra-bold 800</option><option value="900">Black 900</option></select></label>
        <label className="switch-row">Gaya teks<select value={prefs.fontStyle} onChange={e=>update("fontStyle",e.target.value)}><option value="normal">Normal</option><option value="italic">Italic / Miring</option></select></label>
        <label className="range-label">Ukuran font workspace <b>{prefs.font}px</b><input type="range" min="10" max="24" step="1" value={prefs.font} onChange={e=>update("font",+e.target.value)}/></label>
        <label className="range-label">Ukuran font kode <b>{prefs.codeFontSize}px</b><input type="range" min="10" max="20" step="1" value={prefs.codeFontSize} onChange={e=>update("codeFontSize",+e.target.value)}/></label>
        <label className="range-label">Tinggi baris / line height <b>{Number(prefs.lineHeight).toFixed(2)}</b><input type="range" min="1.1" max="2" step="0.05" value={prefs.lineHeight} onChange={e=>update("lineHeight",+e.target.value)}/></label>
        <label className="range-label">Jarak antar huruf <b>{Number(prefs.letterSpacing).toFixed(2)}em</b><input type="range" min="-0.05" max="0.15" step="0.01" value={prefs.letterSpacing} onChange={e=>update("letterSpacing",+e.target.value)}/></label>
        <label className="range-label">Jarak antar paragraf <b>{Number(prefs.paragraphSpacing).toFixed(2)}em</b><input type="range" min="0" max="2" step="0.05" value={prefs.paragraphSpacing} onChange={e=>update("paragraphSpacing",+e.target.value)}/></label>
        <div className="font-preview" style={{fontFamily:prefs.fontFamily,fontSize:prefs.font,fontWeight:prefs.fontWeight,fontStyle:prefs.fontStyle,lineHeight:prefs.lineHeight,letterSpacing:prefs.letterSpacing+"em"}}><b style={{fontFamily:prefs.headingFont,fontWeight:prefs.headingWeight}}>SIFO — Preview tipografi global</b><p>Contoh teks workspace untuk menguji keluarga huruf, ukuran, ketebalan, tinggi baris, dan jarak antar huruf. ABC 123 — العربية — 日本語.</p><code style={{fontFamily:prefs.monoFont,fontSize:prefs.codeFontSize}}>sudo systemctl status sifo-super-chat</code></div>
      </div>
      <div className="custom-section"><h3>KARAOKE / TTS TYPOGRAPHY</h3><p className="palette-caption">Atur tampilan teks yang sedang dibacakan. Pengaturan tersimpan otomatis di browser ini.</p><label className="switch-row">Jenis huruf<select value={prefs.ttsFont} onChange={e=>update("ttsFont",e.target.value)}><option value="Arial, sans-serif">Arial · System</option><optgroup label="100 Google Fonts">{TTS_FONTS.map(font=><option key={font} value={`'${font}', sans-serif`}>{font}</option>)}</optgroup><option value="Verdana, sans-serif">Verdana · System</option><option value="Tahoma, sans-serif">Tahoma · System</option><option value="Georgia, serif">Georgia · System</option><option value="monospace">Monospace · System</option></select></label><label className="range-label">Ukuran huruf <b>{prefs.ttsFontSize}px</b><input type="range" min="12" max="32" step="1" value={prefs.ttsFontSize} onChange={e=>update("ttsFontSize",+e.target.value)}/></label><label className="range-label">Tinggi panel TTS <b>{prefs.ttsHeight}px</b><input type="range" min="36" max="110" step="1" value={prefs.ttsHeight} onChange={e=>update("ttsHeight",+e.target.value)}/></label><label className="switch-row">Ketebalan huruf<select value={String(prefs.ttsWeight)} onChange={e=>update("ttsWeight",+e.target.value)}><option value="400">Normal</option><option value="500">Sedang</option><option value="600">Semi-bold</option><option value="700">Bold</option><option value="800">Extra bold</option></select></label><div className="color-row"><label>Warna teks TTS<input type="color" value={prefs.ttsColor} onChange={e=>update("ttsColor",e.target.value)}/></label></div><label className="switch-row">Perataan teks<select value={prefs.ttsAlign} onChange={e=>update("ttsAlign",e.target.value)}><option value="center">Tengah</option><option value="left">Kiri</option></select></label><label className="range-label">Jarak huruf TTS <b>{Number(prefs.ttsLetterSpacing||0).toFixed(2)}em</b><input type="range" min="-0.05" max="0.15" step="0.01" value={prefs.ttsLetterSpacing||0} onChange={e=>update("ttsLetterSpacing",+e.target.value)}/></label><label className="range-label">Tinggi baris TTS <b>{Number(prefs.ttsLineHeight||1.15).toFixed(2)}</b><input type="range" min="1" max="1.8" step="0.05" value={prefs.ttsLineHeight||1.15} onChange={e=>update("ttsLineHeight",+e.target.value)}/></label><div className="tts-font-preview" style={{"--sifo-preview-tts-font":prefs.ttsFont,"--sifo-preview-tts-size":prefs.ttsFontSize+"px","--sifo-preview-tts-weight":prefs.ttsWeight,"--sifo-preview-tts-color":prefs.ttsColor,"--sifo-preview-tts-align":prefs.ttsAlign,"--sifo-preview-tts-line-height":prefs.ttsLineHeight||1.15,"--sifo-preview-tts-letter-spacing":(prefs.ttsLetterSpacing||0)+"em",padding:"9px",borderRadius:"8px",background:"rgba(5,14,28,.7)",border:"1px solid var(--line)"}}>Contoh teks Karaoke TTS</div></div>
      <div className="custom-section"><h3>MODULE VISIBILITY</h3><div className="visibility-grid">{NAV.map(n=><label key={n.id}><input type="checkbox" checked={!prefs.hidden.includes(n.id)} onChange={()=>toggleHidden(n.id)}/>{n.label}</label>)}</div></div>
      <div className="custom-footer"><button className="small-action" onClick={reset}>RESET DEFAULTS</button><button className="small-action bright" onClick={()=>setCustomOpen(false)}>APPLY CHANGES ✓</button></div>
    </section></div>}
    {login&&<div className="login-cover"><b>AUTHENTICATION REQUIRED</b><a href="/accounts/login/?next=/">OPEN SECURE LOGIN</a></div>}
    
  </div>;
}
createRoot(document.getElementById("root")).render(<App/>);
