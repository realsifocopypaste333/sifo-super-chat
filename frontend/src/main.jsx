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
  { id:"terminal", label:"System Terminal", group:"WORKSPACE", icon:"⌁", desc:"Terminal administrator" },
  { id:"settings", label:"Preferences", group:"SYSTEM", icon:"⚙", desc:"Pengaturan aplikasi" }
];
const DEFAULTS = { theme:"theme-0-0", themeMode:"dark", themeBg:"#080b16", themeSurface:"rgba(12,19,35,.94)", themeSurface2:"rgba(16,27,47,.92)", themeSurface3:"#1b3150", themeText:"#eafaff", themeMuted:"#8ba5bd", themeLine:"rgba(0,229,255,.22)", accent:"#00e5ff", secondary:"#ff2bd6", glow:78, particles:70, grid:65, motion:true, scene:true, glass:82, scanlines:22, compact:false, sidebar:124, hidden:[], order:NAV.map(x=>x.id), layout:"command", uiStyle:"minimal", language:"id", font:14, ttsFont:"Arial, sans-serif", ttsFontSize:14, ttsHeight:43, ttsWeight:600, ttsColor:"#eafaff", ttsAlign:"center" };
const TTS_FONTS = TTS_FONTS_DATA;
const I18N_PAIRS=[["Chat AI","Neural Chat"],["AI Kolaborator","AI Collaborator"],["Mind Map","Knowledge Graph"],["Pusat Kendali","Command Center"],["Pusat Model","Model Matrix"],["Model AI Kustom","Custom AI Models"],["Provider API, endpoint, dan model custom","API providers, endpoints, and custom models"],["Keahlian Agen","Agent Skills"],["Studio Suara","Voice Studio"],["Gudang Data","Data Vault"],["Terminal Sistem","System Terminal"],["Pengaturan","Preferences"],["INTI","CORE"],["ALAT AI","AI TOOLS"],["RUANG KERJA","WORKSPACE"],["SISTEM","SYSTEM"],["SESI PRIVAT","PRIVATE SESSION"],["UI LANJUTAN","ADVANCED UI"],["CHAT BARU","NEW CHAT"],["MESIN LOKAL","LOCAL ENGINE"],["SIAP","READY"],["MATRIX NAVIGASI","NAVIGATION MATRIX"],["SERET UNTUK MENGURUTKAN","DRAG ITEMS TO REORDER"],["MEMULAI INTI NEURAL","BOOTING NEURAL CORE"],["MENGHUBUNGKAN KE LAYANAN AI LOKAL","CONNECTING TO LOCAL AI SERVICES"],["MESIN PERSONALISASI","PERSONALIZATION ENGINE"],["Sesuaikan tampilan Anda","Customize your universe"],["TAMPILAN GLOBAL","GLOBAL APPEARANCE"],["Tema warna","Color theme"],["Gaya antarmuka","Interface style"],["Tata letak ringkas","Compact layout"],["DNA WARNA","COLOR DNA"],["Neon utama","Primary neon"],["Neon sekunder","Secondary neon"],["Intensitas cahaya","Glow intensity"],["LINGKUNGAN 3D","3D ENVIRONMENT"],["Partikel 3D / adegan holografis","3D particles / holographic scene"],["Kepadatan partikel","Particle density"],["Grid perspektif","Perspective grid"],["ANTARMUKA & GERAKAN","INTERFACE & MOTION"],["Transparansi kaca","Glass transparency"],["Intensitas scanline","Scanline intensity"],["Animasi","Animations"],["Ruang kerja ringkas","Compact workspace"],["Lebar sidebar","Sidebar width"],["Ukuran huruf","Font size"],["TIPOGRAFI KARAOKE / TTS","KARAOKE / TTS TYPOGRAPHY"],["Jenis huruf","Font family"],["Ketebalan huruf","Font weight"],["Tinggi panel TTS","TTS panel height"],["Warna teks TTS","TTS text color"],["Perataan teks","Text alignment"],["VISIBILITAS MODUL","MODULE VISIBILITY"],["RESET DEFAULT","RESET DEFAULTS"],["TERAPKAN PERUBAHAN ✓","APPLY CHANGES ✓"],["AUTENTIKASI DIPERLUKAN","AUTHENTICATION REQUIRED"],["BUKA LOGIN AMAN","OPEN SECURE LOGIN"],["Chat AI","AI Chat"],["Debat Multi-AI","Multi-AI Debate"],["Ruang Kerja","Workspace"],["Studio & Tools","Studio & Tools"],["Knowledge & Files","Knowledge & Files"],["Pengaturan","Settings"],["SIFO Local Engine","SIFO Local Engine"],["Workspace privat di jaringan Anda","Private workspace on your network"],["Riwayat Chat","Chat History"],["Memuat riwayat…","Loading history…"],["AI Conversation","Percakapan AI"],["Ruang percakapan baru","New conversation"],["Memuat model…","Loading models…"],["Selamat datang di SIFO","Welcome to SIFO"],["Ruang kerja AI lokal untuk berpikir, berkarya, mengeksplorasi pengetahuan, dan membangun ide.","A local AI workspace to think, create, explore knowledge, and develop ideas."],["Rancang proyek baru","Plan a new project"],["Pelajari sesuatu","Learn something"],["Ringkas sebuah ide","Summarize an idea"],["Kirim ↑","Send ↑"],["Menampilkan frasa yang sedang diucapkan saja","Showing only the phrase currently being spoken"],["Gunakan tombol Putar di panel Karaoke TTS.","Use the Play button in the Karaoke TTS panel."],["Your command center","Pusat kendali Anda"],["Ringkasan aktivitas dan kesehatan ruang kerja SIFO.","Summary of SIFO workspace activity and health."],["Catatan pengetahuan","Knowledge notes"],["Relasi mind map","Mind map relations"],["Koneksi antar konsep","Connections between concepts"],["Repositori aktif","Active repositories"],["Sumber pengetahuan","Knowledge sources"],["Aktivitas Git terbaru","Recent Git activity"],["Mulai cepat","Quick start"],["Mulai percakapan","Start a conversation"],["Tanyakan apa pun kepada model AI","Ask the AI model anything"],["Kelola model lokal","Manage local models"],["Jelajahi pengetahuan","Explore knowledge"],["Collaborative intelligence","Kecerdasan kolaboratif"],["Buat sesi debat","Create debate session"],["Tema / topik utama","Theme / main topic"],["Model peserta (pilih minimal dua, maksimal lima)","Participant models (select at least two, up to five)"],["Durasi debat","Debate duration"],["1 ronde","1 round"],["2 ronde","2 rounds"],["3 ronde","3 rounds"],["Mulai debat ↗","Start debate ↗"],["■ Berhenti debat","■ Stop debate"],["Riwayat debat","Debate history"],["Hapus semua riwayat","Delete all history"],["Agent toolkit","Perangkat agen"],["Kelola kemampuan agen dan jalankan workflow yang tersedia.","Manage agent capabilities and run available workflows."],["Daftar skills","Skills list"],["Jalankan skill","Run skill"],["Knowledge library","Pustaka pengetahuan"],["Unggah dan kelola berkas yang menjadi konteks pengetahuan SIFO.","Upload and manage files used as SIFO knowledge context."],["＋ Unggah berkas","＋ Upload files"],["GNU/Linux tools","Alat GNU/Linux"],["Perintah","Command"],["Jalankan perintah","Run command"],["Output terminal…","Terminal output…"],["Speech & audio","Suara & audio"],["Kelola suara Piper, uji TTS, dan gunakan dikte Whisper dari ruang chat.","Manage Piper voices, test TTS, and use Whisper dictation from chat."],["Teks untuk dibacakan","Text to read aloud"],["Bahasa","Language"],["Bahasa Indonesia","Indonesian"],["Profil suara","Voice profile"],["Katalog suara","Voice catalog"],["Cari nama voice / bahasa","Search voice name / language"],["Semua bahasa","All languages"],["Nama tampilan","Display name"],["Simpan profil","Save profile"],["Pengaturan","Settings"],["Atur preferensi tampilan dan akses administrasi.","Configure display preferences and administration access."],["Preferensi tampilan","Display preferences"],["Buka Customizer ↗","Open Customizer ↗"],["Pilih provider / model eksternal","Select external provider / model"],["Hubungkan AI API lain","Connect another AI API"],["Nama layanan","Service name"],["Base URL API","API base URL"],["Tes koneksi","Test connection"],["Muat konfigurasi","Load configuration"],["Administrasi","Administration"],["Buka Admin ↗","Open Admin ↗"],["Kanan","Right"],["Kiri","Left"],["Mengambang","Floating"],["Mode tampilan","Display mode"],["Warna aksen","Accent color"],["Kepadatan UI","UI density"],["Nyaman","Comfortable"],["Diperluas","Expanded"],["Diciutkan","Collapsed"],["Animasi antarmuka","Interface animations"],["Ikuti sistem","Follow system"],["Kurangi animasi","Reduce motion"],["Lebar navigasi","Navigation width"],["Lebar bubble chat","Chat bubble width"],["Ukuran teks chat","Chat text size"],["Layout Studio","Studio layout"],["Drag, resize, save presets","Drag, resize, and save presets"],["Simpan preset","Save preset"],["Preset layout","Layout presets"],["Layout saat ini","Current layout"],["Terapkan","Apply"],["Hapus preset","Delete preset"],["Reset halaman","Reset page"],["Mode normal","Normal mode"],["Tampilkan semua elemen","Show all elements"],["Reset default","Reset defaults"],["Simpan preferensi","Save preferences"],["Preferensi tersimpan di browser ini dan tidak mengubah konfigurasi server atau pengguna lain.","Preferences are saved in this browser and do not change server configuration or other users."],["Belum ada berkas.","No files yet."],["Belum ada riwayat debat.","No debate history yet."],["Ringkasan","Overview"],["Ringkasan aktivitas dan kesehatan ruang kerja SIFO.","Summary of SIFO workspace activity and health."],["↻ Segarkan","↻ Refresh"],["Terindeks di knowledge base","Indexed in the knowledge base"],["Konfigurasi aktif","Active configuration"],["Memuat aktivitas…","Loading activity…"],["Unduh dan atur model Ollama","Download and manage Ollama models"],["Lihat relasi dalam mind map","View relationships in the mind map"],["Jelajahi konsep dan relasi pengetahuan yang telah tersimpan.","Explore saved concepts and knowledge relationships."],["Memuat graph…","Loading graph…"],["Uji gagasan lintas model, kembangkan subtema terkait, dan simpan hasilnya sebagai pengetahuan SIFO.","Test ideas across models, develop related subtopics, and save the results as SIFO knowledge."],["Memuat skills…","Loading skills…"],["Nama skill","Skill name"],["Output akan tampil di sini.","Output will appear here."],["Memuat berkas…","Loading files…"],["Terminal web dibatasi oleh kebijakan CLI server. Gunakan dengan hati-hati.","The web terminal is restricted by server CLI policy. Use with care."],["Memeriksa layanan Ollama…","Checking Ollama service…"],["Perbarui status","Refresh status"],["Studio Text to Speech","Text-to-Speech Studio"],["Daftar ini dapat berisi beberapa model suara yang kamu pasang sendiri.","This list can include multiple voice models you installed yourself."],["Buat & putar suara","Generate & play voice"],["Filter bahasa","Language filter"],["Cari katalog","Search catalog"],["Muat katalog","Load catalog"],["Menghubungkan ke katalog resmi Piper…","Connecting to official Piper catalog…"],["Voice terpasang","Installed voices"],["Memeriksa layanan suara…","Checking voice service…"],["Tambah / perbarui profil","Add / update profile"],["Path model relatif ke models/","Model path relative to models/"],["Simpan Custom AI Model","Save custom AI model"],["Kontrol Layanan Sistem","System service controls"],["Matikan Semua Layanan","Stop all services"],["Pengelolaan akun dan hak akses tersedia melalui Django Admin untuk administrator.","Account and access management is available through Django Admin for administrators."],["Gelap","Dark"],["Terang","Light"],["Nyaman","Comfortable"],["Ringkas","Compact"],["Layout saat ini","Current layout"],["Memuat elemen UI…","Loading UI elements…"],["Tampilkan semua elemen","Show all elements"],["Preferensi tersimpan di browser ini dan tidak mengubah konfigurasi server atau pengguna lain.","Preferences are saved in this browser and do not change server configuration or other users."],["Belum ada skill terdaftar.","No skills registered yet."],["Belum ada berkas.","No files yet."],["Menyembunyikan riwayat…","Hiding history…"],["INTI AI LOKAL","LOCAL AI CORE"],["SISTEM ONLINE","SYSTEM ONLINE"],["ANTARMUKA NEURAL 3D","NEURAL INTERFACE 3D"],["Tutup panel kiri","Close left panel"],["Buka panel kiri","Open left panel"],["Kustomisasi bebas","Customize appearance"],["Riwayat chat","Chat history"],["TAMPILAN GLOBAL","GLOBAL APPEARANCE"],["Jenis huruf","Font family"],["Ukuran huruf","Font size"],["Tinggi panel TTS","TTS panel height"],["Warna teks TTS","TTS text color"],["Perataan teks","Text alignment"],["Contoh teks Karaoke TTS","Karaoke TTS sample text"],["Atur tampilan teks yang sedang dibacakan. Pengaturan tersimpan otomatis di browser ini.","Customize the displayed text being spoken. Settings are saved automatically in this browser."]];
I18N_PAIRS.push(...[["Pusat Model","Model Matrix"],["Keahlian Agen","Agent Skills"],["Gudang Data","Data Vault"],["Terminal Sistem","System Terminal"],["NAVIGASI","NAVIGATION"],["MESIN LOKAL","LOCAL ENGINE"],["SIAP","READY"],["SERET UNTUK MENGURUTKAN","DRAG TO REORDER"],["PREFERENSI TAMPILAN","DISPLAY PREFERENCES"],["Bahasa antarmuka","Interface language"],["Pilih bahasa antarmuka","Choose interface language"],["Bahasa Indonesia","Indonesian"],["Inggris","English"],["Tampilan","Appearance"],["Pengaturan umum","General settings"],["Kustomisasi tampilan","Customize appearance"],["Warna tema","Color theme"],["Gaya antarmuka","Interface style"],["Tata letak ringkas","Compact layout"],["Warna aksen","Accent color"],["Kepadatan UI","UI density"],["Nyaman","Comfortable"],["Diperluas","Expanded"],["Diciutkan","Collapsed"],["Animasi antarmuka","Interface animations"],["Ikuti sistem","Follow system"],["Kurangi animasi","Reduce motion"],["Lebar navigasi","Navigation width"],["Lebar bubble chat","Chat bubble width"],["Ukuran teks chat","Chat text size"],["Layout Studio","Studio layout"],["Simpan preset","Save preset"],["Preset layout","Layout presets"],["Layout saat ini","Current layout"],["Terapkan","Apply"],["Hapus preset","Delete preset"],["Reset halaman","Reset page"],["Mode normal","Normal mode"],["Tampilkan semua elemen","Show all elements"],["Simpan preferensi","Save preferences"],["Preferensi tersimpan di browser ini dan tidak mengubah konfigurasi server atau pengguna lain.","Preferences are saved in this browser and do not change server configuration or other users."],["Belum ada berkas.","No files yet."],["Belum ada riwayat debat.","No debate history yet."],["Ringkasan","Overview"],["Ringkasan aktivitas dan kesehatan ruang kerja SIFO.","Summary of SIFO workspace activity and health."],["Terindeks di knowledge base","Indexed in the knowledge base"],["Konfigurasi aktif","Active configuration"],["Memuat aktivitas…","Loading activity…"],["Unduh dan atur model Ollama","Download and manage Ollama models"],["Lihat relasi dalam mind map","View relationships in the mind map"],["Jelajahi konsep dan relasi pengetahuan yang telah tersimpan.","Explore saved concepts and knowledge relationships."],["Memuat graph…","Loading graph…"],["Uji gagasan lintas model, kembangkan subtema terkait, dan simpan hasilnya sebagai pengetahuan SIFO.","Test ideas across models, develop related subtopics, and save the results as SIFO knowledge."],["Memuat skills…","Loading skills…"],["Nama skill","Skill name"],["Output akan tampil di sini.","Output will appear here."],["Memuat berkas…","Loading files…"],["Terminal web dibatasi oleh kebijakan CLI server. Gunakan dengan hati-hati.","The web terminal is restricted by server CLI policy. Use with care."],["Memeriksa layanan Ollama…","Checking Ollama service…"],["Perbarui status","Refresh status"],["Studio Text to Speech","Text-to-Speech Studio"],["Daftar ini dapat berisi beberapa model suara yang kamu pasang sendiri.","This list can include multiple voice models you installed yourself."],["Buat & putar suara","Generate & play voice"],["Filter bahasa","Language filter"],["Cari katalog","Search catalog"],["Muat katalog","Load catalog"],["Menghubungkan ke katalog resmi Piper…","Connecting to official Piper catalog…"],["Voice terpasang","Installed voices"],["Memeriksa layanan suara…","Checking voice service…"],["Tambah / perbarui profil","Add / update profile"],["Path model relatif ke models/","Model path relative to models/"],["Simpan Custom AI Model","Save custom AI model"],["Kontrol Layanan Sistem","System service controls"],["Matikan Semua Layanan","Stop all services"],["Pengelolaan akun dan hak akses tersedia melalui Django Admin untuk administrator.","Account and access management is available through Django Admin for administrators."],["Gelap","Dark"],["Terang","Light"],["Memuat elemen UI…","Loading UI elements…"],["Belum ada skill terdaftar.","No skills registered yet."],["Menyembunyikan riwayat…","Hiding history…"],["INTI AI LOKAL","LOCAL AI CORE"],["SISTEM ONLINE","SYSTEM ONLINE"],["ANTARMUKA NEURAL 3D","NEURAL INTERFACE 3D"],["Tutup panel kiri","Close left panel"],["Buka panel kiri","Open left panel"],["Kustomisasi bebas","Customize appearance"],["Riwayat chat","Chat history"],["Contoh teks Karaoke TTS","Karaoke TTS sample text"],["Atur tampilan teks yang sedang dibacakan. Pengaturan tersimpan otomatis di browser ini.","Customize the displayed text being spoken. Settings are saved automatically in this browser."],["ADVANCED UI","ADVANCED UI"],["＋ NEW CHAT","＋ NEW CHAT"],["PRIVATE SESSION","PRIVATE SESSION"],["Personalization engine","Personalization engine"],["Sesuaikan tampilan Anda","Customize your universe"],["Atur hampir seluruh tampilan workspace.","Customize nearly every part of the workspace."],["160 CYBERPUNK COLOR THEMES","160 CYBERPUNK COLOR THEMES"],["Pilih satu untuk menerapkan dua warna aksen sekaligus.","Choose one to apply two accent colors at once."],["Contoh teks Karaoke TTS","Karaoke TTS sample text"],["Tengah","Center"],["Kiri","Left"],["Normal","Normal"],["Sedang","Medium"],["Semi-bold","Semi-bold"],["Tebal","Bold"],["Sangat tebal","Extra bold"],["Pusat kendali Anda","Your command center"],["Percakapan multi-provider","Multi-provider conversation"],["Pemecahan masalah kolaboratif multi-agent","Multi-agent collaborative problem solving"],["Peta pengetahuan","Knowledge map"],["Statistik dan aktivitas","Statistics and activity"],["Model lokal dan provider","Local models and providers"],["Skill dan pipeline","Skills and pipelines"],["TTS, STT dan karaoke","TTS, STT and karaoke"],["File dan knowledge","Files and knowledge"],["Terminal administrator","Administrator terminal"],["AI Kolaborator","AI Collaborator"],["Pemecahan masalah kolaboratif multi-agent","Multi-agent collaborative problem solving"],["Tentukan masalah","Define the problem"],["Masalah / tujuan yang ingin dipecahkan","Problem / goal to solve"],["Jelaskan masalah, kondisi saat ini, batasan, hasil yang diharapkan, dan bukti yang sudah tersedia.","Describe the problem, current state, constraints, expected outcome, and available evidence."],["Semakin jelas konteks dan batasannya, semakin baik kualitas analisis. Jangan masukkan API key atau rahasia pribadi.","Clearer context and constraints improve analysis. Do not include API keys or personal secrets."],["Tim AI · pilih minimal 2, maksimal 8 model","AI team · select at least 2 and up to 8 models"],["Muat model","Refresh models"],["Memuat model lokal dan provider…","Loading local models and providers…"],["Mendukung Ollama lokal, provider online yang sudah terkonfigurasi, LiteLLM, dan seluruh profil Custom AI API yang tersimpan. Setiap model bekerja dengan kredensial profilnya sendiri.","Supports local Ollama, configured online providers, LiteLLM, and all saved Custom AI API profiles. Each model uses its own profile credentials."],["Strategi kolaborasi","Collaboration strategy"],["✧ Konsensus otomatis — sampai sepakat (maks. 8 putaran)","✧ Automatic consensus — until agreement (max 8 rounds)"],["1 putaran cepat","1 quick round"],["2 putaran","2 rounds"],["3 putaran","3 rounds"],["∞ Tanpa batas — sampai dihentikan manual","∞ Unlimited — until manually stopped"],["Mode konsensus meminta setiap agen memberi suara SETUJU / REVISI / TIDAK SETUJU. Tidak ada persetujuan palsu: jika belum bulat setelah 8 putaran, hasil diberi label rekomendasi terbaik sementara.","Consensus mode asks each agent to vote AGREE / REVISE / DISAGREE. No false agreement: if unanimity is not reached after 8 rounds, the result is labeled as the best provisional recommendation."],["✧ Mulai kolaborasi","✧ Start collaboration"],["Ⅱ Jeda","Ⅱ Pause"],["▶ Lanjutkan","▶ Resume"],["■ Stop","■ Stop"],["↺ Reset","↺ Reset"],["Siap menerima misi. Pilih beberapa AI lalu mulai kolaborasi.","Ready for a mission. Select AI models and start collaborating."],["02 · LIVE AGENT FEED","02 · LIVE AGENT FEED"],["Proses pemecahan masalah","Problem-solving process"],["0 respons","0 responses"],["03 · DECISION RECORD","03 · DECISION RECORD"],["Kesimpulan akhir","Final conclusion"],["Belum ada keputusan. Kesimpulan akan muncul setelah sesi selesai atau dihentikan.","No decision yet. The conclusion appears when the session completes or is stopped."],["Riwayat kolaborasi","Collaboration history"],["Bersihkan","Clear"],["Entri yang disembunyikan tidak menghapus transkrip SQLite atau pengetahuan yang sudah disimpan.","Hiding an entry does not delete the SQLite transcript or saved knowledge."],["Belum ada keputusan. Kesimpulan akan muncul setelah proses analisis dan voting.","No decision yet. The conclusion appears after analysis and voting."],["Konsensus otomatis","Automatic consensus"],["Tanpa batas","Unlimited"],["respons","responses"],["gugur","eliminated"],["temuan tersimpan","findings saved"],["GUGUR","ELIMINATED"],["SETUJU","AGREE"],["REVISI","REVISE"],["TIDAK SETUJU","DISAGREE"],["RESPONS","RESPONSE"],["Menyiapkan tim agen dan memulai misi…","Preparing the agent team and starting the mission…"],["Pilih minimal dua model AI.","Select at least two AI models."],["Maksimal delapan model AI per sesi.","Maximum eight AI models per session."],["Workspace direset. Riwayat sesi sebelumnya tetap tersimpan.","Workspace reset. Previous session history remains saved."],["Sesi baru siap. Pilih model dan tulis masalah berikutnya.","New session ready. Select models and describe the next problem."],["Kesimpulan sesi baru akan muncul di sini.","The new session conclusion will appear here."],["Analisis, kritik, voting, dan kesimpulan akan muncul di sini.","Analysis, critique, voting, and conclusions will appear here."],["01 · MISSION BRIEF","01 · RINGKASAN MISI"],["MULTI-AGENT","MULTI-AGEN"],["02 · LIVE AGENT FEED","02 · ALUR AGEN LANGSUNG"],["03 · DECISION RECORD","03 · CATATAN KEPUTUSAN"],["SESSION ARCHIVE","ARSIP SESI"],["Kesimpulan disusun setelah proses analisis dan voting.","A conclusion will be prepared after analysis and voting."],["Belum ada kesimpulan.","No conclusion yet."],["Menunggu respons pertama dari tim AI…","Waiting for the first response from the AI team…"],["· BERJALAN","· RUNNING"],["· DIJEDA","· PAUSED"],["· MENGHENTIKAN","· STOPPING"],["· DIHENTIKAN","· STOPPED"],["· GAGAL","· FAILED"],["· HASIL PARSIAL","· PARTIAL"],["· KONSENSUS TERCAPAI","· CONSENSUS REACHED"],["· SELESAI","· COMPLETED"],["Ⅱ Jeda","Ⅱ Pause"],["▶ Lanjutkan","▶ Resume"],["⏳ Menghentikan…","⏳ Stopping…"],["Misi kolaborasi dimulai · ","Collaboration mission started · "],["Workspace direset. Riwayat sesi sebelumnya tetap tersimpan.","Workspace reset. Previous session history remains saved."],["Lead Architect & Problem Planner","Arsitek Utama & Perencana Masalah"],["Root-Cause Analyst","Analis Akar Masalah"],["Independent Red-Team Critic","Pengkritik Independen"],["Evidence & Verification Analyst","Analis Bukti & Verifikasi"],["Implementation Engineer","Insinyur Implementasi"],["Security & Risk Auditor","Auditor Keamanan & Risiko"],["Performance & Optimization Specialist","Spesialis Kinerja & Optimasi"],["Quality Assurance Reviewer","Peninjau Jaminan Kualitas"],["Cari model / provider…","Search models / providers…"],["0/8 dipilih","0/8 selected"],["Muat 100 model berikutnya","Load next 100 models"],["Tidak ada model yang cocok dengan pencarian.","No models match this search."],["Pengaturan aplikasi","Application settings"]]);
const I18N_ID_TO_EN=new Map(I18N_PAIRS);
const I18N_EN_TO_ID=new Map(I18N_PAIRS.map(([id,en])=>[en,id]));
function translateDocument(doc,language){
 if(!doc?.documentElement)return;
 const map=language==="en"?I18N_ID_TO_EN:I18N_EN_TO_ID;
 const skip=".bubble,.chat-history-item,.karaoke-line,.karaoke-display,textarea,input,[contenteditable=true],script,style,code,pre";
 const walk=()=>{
  const walker=doc.createTreeWalker(doc.body||doc.documentElement,doc.defaultView.NodeFilter.SHOW_TEXT);const nodes=[];while(walker.nextNode())nodes.push(walker.currentNode);
  for(const node of nodes){if(node.parentElement?.closest(skip)||!node.parentElement)continue;if(node.__sifoOriginal===undefined||(node.__sifoLastTranslated!==undefined&&node.nodeValue!==node.__sifoLastTranslated)){node.__sifoOriginal=node.nodeValue;node.__sifoLastTranslated=undefined;}const original=node.__sifoOriginal;const key=original.trim();if(!key)continue;const translated=map.get(key);if(translated!==undefined){const lead=original.match(/^\s*/)?.[0]||"",tail=original.match(/\s*$/)?.[0]||"",next=lead+translated+tail;if(node.nodeValue!==next)node.nodeValue=next;node.__sifoLastTranslated=next;}else if(node.__sifoLastTranslated!==undefined){if(node.nodeValue!==original)node.nodeValue=original;node.__sifoLastTranslated=undefined;}}
  for(const el of doc.querySelectorAll("[placeholder],[title],[aria-label],[data-i18n],[value]"))for(const attr of ["placeholder","title","aria-label","data-i18n",...(el.matches("button,input[type=button],input[type=submit],input[type=reset]")?["value"]:[])]){if(!el.hasAttribute(attr))continue;const key="__sifoOriginal_"+attr;const original=el[key]??el.getAttribute(attr);if(el[key]===undefined)el[key]=original;el.setAttribute(attr,map.get(original)||original);}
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
  const [prefs,setPrefs]=useState(readPrefs),[active,setActive]=useState("chat"),[customOpen,setCustomOpen]=useState(false),[sidebar,setSidebar]=useState(true),[legacyReady,setLegacyReady]=useState(false),[dragId,setDragId]=useState(null),[login,setLogin]=useState(false);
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
  const frame=useRef(null);
  useEffect(()=>{localStorage.setItem("sifo-neural-prefs",JSON.stringify(prefs));document.documentElement.dataset.theme=prefs.themeMode||"dark";document.documentElement.dataset.uiStyle=prefs.uiStyle||"minimal";document.documentElement.lang=prefs.language==="en"?"en":"id";document.documentElement.style.setProperty("--neon",prefs.accent);document.documentElement.style.setProperty("--ui-bg",prefs.themeBg||"#080b16");document.documentElement.style.setProperty("--ui-surface",prefs.themeSurface||"#0c1323");document.documentElement.style.setProperty("--ui-surface-2",prefs.themeSurface2||"#101b2f");document.documentElement.style.setProperty("--ui-text",prefs.themeText||"#eafaff");document.documentElement.style.setProperty("--ui-muted",prefs.themeMuted||"#8ba5bd");document.documentElement.style.setProperty("--pink",prefs.secondary);document.documentElement.style.setProperty("--glow",String(prefs.glow/100));document.documentElement.style.setProperty("--sidebar-size",prefs.sidebar+"px");document.documentElement.style.setProperty("--font-size",prefs.font+"px");},[prefs]);
  const update=(key,value)=>setPrefs(p=>({...p,[key]:value}));
  const available=useMemo(()=>prefs.order.map(id=>NAV.find(n=>n.id===id)).filter(Boolean).filter(n=>!prefs.hidden.includes(n.id)),[prefs.order,prefs.hidden]);
  const grouped=useMemo(()=>["CORE","AI TOOLS","WORKSPACE","SYSTEM"].map(group=>({group,items:available.filter(n=>n.group===group)})).filter(g=>g.items.length),[available]);
  const injectLegacy=useCallback(()=>{
    const doc=frame.current?.contentDocument;if(!doc)return;
    // The React shell owns the only visible navigation and resize control.
    // Remove the legacy iframe resizer (including its already-bound handlers)
    // so the old and new sidebars can never compete for pointer events.
    doc.getElementById("sidebar-resizer")?.remove();
    translateDocument(doc,prefs.language||"id");
    const css=doc.createElement("style");css.id="sifo-neural-skin";
    css.textContent=offlineTtsFontCss+`
      :root{--bg:${prefs.themeBg||"#080b16"}!important;--surface:${prefs.themeSurface||"#0c1323"}!important;--surface-2:${prefs.themeSurface2||"#101b2f"}!important;--surface-3:${prefs.themeSurface3||"#1b3150"}!important;--text:${prefs.themeText||"#eafaff"}!important;--muted:${prefs.themeMuted||"#8ba5bd"}!important;--line:${prefs.themeLine||"#00e5ff"}!important;--accent:${prefs.accent}!important;--accent-2:${prefs.secondary}!important;--radius:16px!important;--shadow:0 15px 48px #0009,0 0 24px color-mix(in srgb,${prefs.accent} 9%,transparent)!important;color-scheme:${prefs.themeMode||"dark"}!important}
      html,body{background:transparent!important;color:${prefs.themeText||"#eafaff"}!important;font-size:${prefs.font}px!important}.bubble{font-size:${prefs.font}px!important}body{overflow:auto!important;font-family:Inter,ui-sans-serif,system-ui!important}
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
      /* Slim the actual left navigation and dock a narrow history rail beside chat. */
      @media(min-width:901px){
        /* History is an overlay, never a grid column that steals chat width. */
        .app{display:grid!important;grid-template-columns:minmax(0,1fr)!important;grid-template-rows:minmax(0,1fr)!important;height:100dvh!important;width:100%!important;min-width:0!important}
        .workspace{grid-column:1!important;grid-row:1!important;min-width:0!important;width:100%!important;height:100dvh!important}
        #chat-history.chat-history-panel{display:grid!important;position:fixed!important;top:0!important;right:0!important;bottom:0!important;left:auto!important;z-index:80!important;width:148px!important;min-width:0!important;height:100dvh!important;max-height:none!important;margin:0!important;padding:6px!important;border:0!important;border-left:1px solid var(--line)!important;border-radius:0!important;box-shadow:-18px 0 40px #0008!important;overflow:hidden!important}
        body.history-hidden .app{grid-template-columns:minmax(0,1fr)!important}
        body.history-hidden #chat-history{display:none!important}
        #chat-history .chat-history-list{min-height:0!important;max-height:none!important;overflow-y:auto!important}
        .chat-history-heading{padding-inline:3px!important;font-size:8px!important;letter-spacing:.7px!important}
        .chat-history-item{padding:6px!important}
      }
      .chat-layout{width:100%!important;max-width:none!important;padding-inline:5px!important}
      .chat-stream{padding-inline:2px!important}
      .msg-row.ai{width:100%!important;max-width:none!important}
      .msg-row.user{max-width:100%!important}
      #page-chat{height:100dvh!important;min-height:0!important;padding:0!important;overflow:hidden!important}
      #page-chat.active{display:flex!important;min-height:0!important}
      #page-chat .chat-layout{display:flex!important;flex:1 1 auto!important;height:100%!important;min-height:0!important;flex-direction:column!important;padding:0 5px!important}
      #page-chat .chat-stream{flex:1 1 0!important;min-height:0!important}
      #page-chat .composer-wrap{flex:0 0 auto!important}
            #page-chat .subtitle-head{margin:0 0 2px!important;font-size:9px!important;gap:6px!important}
      #page-chat .subtitle-live{padding:2px 6px!important;font-size:8px!important}
      #page-chat .karaoke-display{height:${prefs.ttsHeight||43}px!important;min-height:${prefs.ttsHeight||43}px!important;max-height:${prefs.ttsHeight||43}px!important;margin:0 0 3px!important;padding:4px 6px!important;border-radius:7px!important;font-size:${prefs.ttsFontSize||14}px!important;font-family:${prefs.ttsFont||"Arial, sans-serif"}!important;font-weight:${prefs.ttsWeight||600}!important;color:${prefs.ttsColor||"#eafaff"}!important;line-height:1.15!important;white-space:normal!important}\n      #page-chat .karaoke-line{display:-webkit-box!important;width:100%!important;max-width:100%!important;white-space:normal!important;overflow-wrap:anywhere!important;word-break:normal!important;-webkit-box-orient:vertical!important;-webkit-line-clamp:2!important;overflow:hidden!important;text-align:${prefs.ttsAlign||"center"}!important;line-height:1.15!important;font-size:${prefs.ttsFontSize||14}px!important;font-family:${prefs.ttsFont||"Arial, sans-serif"}!important;font-weight:${prefs.ttsWeight||600}!important;color:${prefs.ttsColor||"#eafaff"}!important}\n      #page-chat .karaoke-line mark{padding:1px 3px!important}
      #page-chat .audio-controls{gap:4px!important;margin-top:2px!important}
      #page-chat .audio-controls .btn{padding:4px 7px!important;font-size:10px!important}
      #page-chat .audio-controls label{font-size:9px!important}
      #page-chat .audio-controls .select{max-width:72px!important;padding:3px 5px!important;font-size:9px!important}
      #page-chat .audio-controls #audio-seek{width:clamp(80px,11vw,145px)!important;min-width:65px!important}
      /* Compact model picker and New Chat controls to give the conversation more room. */
      #page-chat .chat-toolbar{padding:2px 0 2px!important}
      #page-chat .chat-heading{min-height:28px!important;gap:4px!important}
      #page-chat .chat-toolbar-actions{display:flex!important;flex:0 0 auto!important;flex-wrap:nowrap!important;gap:4px!important;width:auto!important}
      #page-chat .chat-toolbar-actions #model-select{width:100px!important;min-width:0!important;max-width:100px!important;padding:5px 6px!important;font-size:10px!important}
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
      #page-chat .msg-row.user{width:auto!important;max-width:min(45%,900px)!important}
      @media(max-width:720px){#page-chat .msg-row.user{max-width:88%!important}}
      #page-chat .msg-row.ai .bubble{width:100%!important;max-width:100%!important;box-sizing:border-box!important}
      #page-chat .msg-row.user{width:100%!important;max-width:100%!important}
      #page-chat .msg-row.user .bubble{max-width:100%!important;box-sizing:border-box!important}
      .global-appearance-section .palette-section{margin:0 0 12px!important;padding:10px!important;background:rgba(5,14,28,.42)!important}
      .global-appearance-section .palette-section h3{margin-bottom:9px!important}
      @media(max-width:680px){
        #page-chat .chat-toolbar-actions{gap:3px!important}
        #page-chat .chat-toolbar-actions #model-select{width:82px!important;max-width:82px!important;font-size:9px!important}
        #page-chat .chat-toolbar-actions #new-chat-btn{width:26px!important;max-width:26px!important;min-width:26px!important;padding:4px 0!important;font-size:11px!important}
      }
      @media(max-width:900px){
        .app{display:block!important;height:100dvh!important}
        .workspace{height:100dvh!important}
        #chat-history.chat-history-panel{position:fixed!important;top:0!important;right:0!important;bottom:0!important;left:auto!important;width:min(280px,85vw)!important;height:100dvh!important;z-index:60!important;border-radius:12px 0 0 12px!important;box-shadow:-15px 0 40px #0009!important}
        body.history-hidden #chat-history{display:none!important}
        body:not(.history-hidden) #chat-history{display:grid!important}
        .chat-layout{padding-inline:5px!important}
        #page-chat{height:100dvh!important}
        #page-chat .subtitle-panel{margin-top:auto!important}
      }
      /* TTS-ONLY MODE: fresh Karaoke TTS canvas deck. */
      #page-chat{
        display:flex!important;flex-direction:column!important;width:100%!important;height:100dvh!important;
        min-height:0!important;margin:0!important;padding:0!important;overflow:hidden!important;
      }
      #page-chat.active{display:flex!important;min-height:0!important}
      #page-chat .chat-layout{
        position:relative!important;display:block!important;flex:1 1 auto!important;width:100%!important;
        height:100%!important;min-height:0!important;max-width:none!important;margin:0!important;
        padding:0!important;overflow:hidden!important;box-sizing:border-box!important;
      }
      #page-chat .chat-toolbar,#page-chat .usage-strip,#page-chat .chat-stream,#page-chat .composer-wrap{
        display:none!important;
      }
      #page-chat #subtitle-panel{
        position:fixed!important;inset:auto 0 0 0!important;z-index:9000!important;
        display:grid!important;grid-template-rows:24px auto minmax(84px,1fr) auto auto!important;
        align-content:stretch!important;gap:8px!important;
        width:100%!important;height:270px!important;min-width:0!important;min-height:220px!important;
        max-height:75vh!important;margin:0!important;padding:0 14px 12px!important;
        box-sizing:border-box!important;overflow:hidden!important;flex:none!important;
        border:1px solid color-mix(in srgb,${prefs.accent} 48%,var(--line))!important;
        border-left:0!important;border-right:0!important;border-bottom:0!important;
        border-radius:18px 18px 0 0!important;
        background:linear-gradient(165deg,color-mix(in srgb,var(--surface) 98%,${prefs.accent} 2%),#070d18 100%)!important;
        box-shadow:0 -18px 48px #0009,0 0 28px color-mix(in srgb,${prefs.accent} 12%,transparent)!important;
        isolation:isolate!important;
      }
      #page-chat .tts-karaoke-dragbar{
        position:relative!important;z-index:5!important;display:flex!important;align-items:center!important;
        justify-content:center!important;gap:9px!important;width:calc(100% + 28px)!important;
        height:24px!important;min-height:24px!important;margin:0 -14px!important;padding:0!important;
        border:0!important;border-radius:17px 17px 0 0!important;
        background:linear-gradient(180deg,color-mix(in srgb,${prefs.accent} 20%,var(--surface-2)),transparent)!important;
        cursor:ns-resize!important;touch-action:none!important;user-select:none!important;
        -webkit-user-select:none!important;pointer-events:auto!important;
      }
      #page-chat .tts-karaoke-grip{
        display:block!important;width:78px!important;height:4px!important;flex:0 0 78px!important;
        border-radius:999px!important;background:${prefs.accent}!important;
        box-shadow:0 0 13px color-mix(in srgb,${prefs.accent} 62%,transparent)!important;
        pointer-events:none!important;
      }
      #page-chat .tts-karaoke-drag-label{
        color:var(--muted)!important;font-size:8px!important;font-weight:800!important;
        letter-spacing:1.2px!important;pointer-events:none!important;
      }
      #page-chat .tts-karaoke-dragbar:hover .tts-karaoke-grip,
      #page-chat .tts-karaoke-dragbar.is-dragging .tts-karaoke-grip{
        width:118px!important;flex-basis:118px!important;box-shadow:0 0 20px ${prefs.accent}!important;
      }
      #page-chat .tts-karaoke-header{
        display:flex!important;align-items:center!important;justify-content:space-between!important;gap:12px!important;
        min-width:0!important;min-height:38px!important;padding:0!important;margin:0!important;
      }
      #page-chat .tts-karaoke-brand{display:flex!important;align-items:center!important;gap:10px!important;min-width:0!important}
      #page-chat .tts-karaoke-icon{
        display:grid!important;place-items:center!important;width:34px!important;height:34px!important;flex:0 0 34px!important;
        border:1px solid color-mix(in srgb,${prefs.accent} 48%,transparent)!important;border-radius:10px!important;
        color:${prefs.accent}!important;background:color-mix(in srgb,${prefs.accent} 12%,var(--surface-2))!important;
        font-size:20px!important;font-weight:900!important;
      }
      #page-chat .tts-karaoke-brand>div{display:grid!important;gap:2px!important;min-width:0!important}
      #page-chat .tts-karaoke-brand strong{color:var(--text)!important;font-size:12px!important;font-weight:900!important;letter-spacing:1.1px!important}
      #page-chat .tts-karaoke-brand small{color:var(--muted)!important;font-size:8px!important;font-weight:700!important;letter-spacing:.8px!important}
      #page-chat .tts-karaoke-header-tools{display:flex!important;align-items:center!important;gap:12px!important;min-width:0!important}
      #page-chat .tts-size-control{display:flex!important;align-items:center!important;gap:7px!important;color:var(--muted)!important;font-size:8px!important;font-weight:800!important;letter-spacing:.6px!important}
      #page-chat #tts-panel-height{width:clamp(70px,10vw,128px)!important;min-width:55px!important;height:16px!important;accent-color:${prefs.accent}!important;cursor:ew-resize!important}
      #page-chat .tts-karaoke-status{
        min-width:74px!important;padding:6px 9px!important;border:1px solid color-mix(in srgb,${prefs.accent} 45%,transparent)!important;
        border-radius:999px!important;color:${prefs.accent}!important;background:color-mix(in srgb,${prefs.accent} 9%,var(--surface-2))!important;
        font-size:8px!important;font-weight:900!important;letter-spacing:.8px!important;text-align:center!important;
      }
      #page-chat .tts-karaoke-stage{
        position:relative!important;display:block!important;min-width:0!important;min-height:84px!important;
        width:100%!important;height:100%!important;overflow:hidden!important;border-radius:14px!important;
        background:#071322!important;
      }
      #page-chat #tts-karaoke-canvas{display:block!important;width:100%!important;height:100%!important;min-width:0!important;min-height:0!important}
      #page-chat .tts-karaoke-source{
        position:absolute!important;left:-10000px!important;top:0!important;width:1px!important;height:1px!important;
        min-width:0!important;min-height:0!important;overflow:hidden!important;clip-path:inset(50%)!important;
        white-space:normal!important;opacity:0!important;pointer-events:none!important;
      }
      #page-chat .tts-karaoke-footer{
        display:grid!important;grid-template-columns:minmax(0,1fr) minmax(90px,220px)!important;
        align-items:center!important;gap:14px!important;min-width:0!important;
      }
      #page-chat .tts-karaoke-next{display:grid!important;gap:3px!important;min-width:0!important}
      #page-chat .tts-karaoke-next>span{color:${prefs.accent}!important;font-size:8px!important;font-weight:900!important;letter-spacing:1px!important}
      #page-chat #karaoke-next-line{
        min-width:0!important;overflow:hidden!important;color:var(--muted)!important;font-size:11px!important;
        line-height:1.25!important;text-overflow:ellipsis!important;white-space:nowrap!important;
      }
      #page-chat .tts-karaoke-progress{
        display:block!important;width:100%!important;height:5px!important;overflow:hidden!important;
        border-radius:99px!important;background:color-mix(in srgb,var(--muted) 18%,var(--surface-2))!important;
      }
      #page-chat #karaoke-progress-fill{
        display:block!important;width:100%!important;height:100%!important;transform:scaleX(0);
        transform-origin:left center!important;border-radius:inherit!important;
        background:linear-gradient(90deg,${prefs.accent},${prefs.secondary})!important;
        box-shadow:0 0 12px color-mix(in srgb,${prefs.accent} 60%,transparent)!important;
      }
      #page-chat .tts-karaoke-controls{
        display:flex!important;align-items:flex-end!important;justify-content:flex-start!important;
        flex-wrap:wrap!important;gap:9px!important;width:100%!important;min-width:0!important;
        margin:0!important;padding:0!important;overflow:visible!important;
      }
      #page-chat .tts-transport{display:flex!important;align-items:center!important;gap:5px!important}
      #page-chat .tts-transport .btn{
        min-height:30px!important;padding:6px 10px!important;border:1px solid var(--line)!important;
        border-radius:8px!important;font-size:9px!important;font-weight:900!important;letter-spacing:.4px!important;
        white-space:nowrap!important;
      }
      #page-chat .tts-transport #audio-play{border-color:${prefs.accent}!important}
      #page-chat .tts-control-range,#page-chat .tts-control-select{
        display:grid!important;gap:3px!important;min-width:0!important;color:var(--muted)!important;
        font-size:8px!important;font-weight:800!important;letter-spacing:.7px!important;
      }
      #page-chat .tts-control-range input[type=range]{width:clamp(68px,11vw,140px)!important;min-width:55px!important;accent-color:${prefs.accent}!important}
      #page-chat .tts-volume-control input[type=range]{width:clamp(55px,7vw,90px)!important}
      #page-chat .tts-control-select .select{min-width:68px!important;max-width:78px!important;padding:5px 7px!important;font-size:10px!important}
      #page-chat .tts-audio-time{
        margin:0 0 5px auto!important;color:var(--text)!important;font-size:10px!important;
        font-variant-numeric:tabular-nums!important;white-space:nowrap!important;
      }
      html.sifo-tts-resize-active,html.sifo-tts-resize-active *{cursor:ns-resize!important;user-select:none!important;-webkit-user-select:none!important}
      @media(max-width:680px){
        #page-chat #subtitle-panel{grid-template-rows:24px auto minmax(80px,1fr) auto auto!important;padding-inline:8px!important;gap:6px!important}
        #page-chat .tts-karaoke-header{gap:6px!important}
        #page-chat .tts-karaoke-brand{gap:6px!important}
        #page-chat .tts-karaoke-icon{width:28px!important;height:28px!important;flex-basis:28px!important}
        #page-chat .tts-karaoke-brand strong{font-size:10px!important}
        #page-chat .tts-karaoke-brand small{font-size:7px!important}
        #page-chat .tts-karaoke-header-tools{gap:6px!important}
        #page-chat .tts-size-control>span{display:none!important}
        #page-chat #tts-panel-height{width:58px!important;min-width:48px!important}
        #page-chat .tts-karaoke-status{min-width:54px!important;padding:5px 6px!important}
        #page-chat .tts-karaoke-footer{grid-template-columns:minmax(0,1fr) 76px!important;gap:7px!important}
        #page-chat .tts-karaoke-controls{gap:6px!important}
        #page-chat .tts-transport .btn{padding:5px 7px!important;font-size:8px!important}
        #page-chat .tts-control-range input[type=range]{width:62px!important;min-width:46px!important}
        #page-chat .tts-volume-control input[type=range]{width:48px!important}
        #page-chat .tts-audio-time{font-size:9px!important}
      }
    `;
    doc.getElementById("sifo-neural-skin")?.remove();doc.head.appendChild(css);
    // Fresh mouse/touch resize controller for the independent Karaoke TTS canvas panel.
    const ttsPanel=doc.getElementById("subtitle-panel");
    const ttsHandle=doc.getElementById("tts-karaoke-dragbar");
    const ttsSlider=doc.getElementById("tts-panel-height");
    if(ttsPanel&&ttsHandle&&ttsSlider&&ttsHandle.dataset.resizeController!=="canvas-v1"){
      ttsHandle.dataset.resizeController="canvas-v1";
      const ttsWindow=doc.defaultView;
      const ttsMinHeight=220,ttsDefaultHeight=270,ttsStorageKey="sifo-tts-canvas-panel-height-v1";
      const ttsMaxHeight=()=>Math.max(ttsMinHeight,Math.min(640,Math.floor((doc.documentElement.clientHeight||ttsWindow.innerHeight)*.75)));
      const ttsClamp=value=>Math.max(ttsMinHeight,Math.min(ttsMaxHeight(),Math.round(Number(value)||ttsDefaultHeight)));
      const ttsCurrentHeight=()=>parseFloat(ttsPanel.style.height)||ttsPanel.getBoundingClientRect().height||ttsDefaultHeight;
      const ttsSetHeight=(value,save=false)=>{
        const height=ttsClamp(value);
        ttsPanel.style.setProperty("height",height+"px","important");
        ttsPanel.style.setProperty("max-height",ttsMaxHeight()+"px","important");
        ttsSlider.max=String(ttsMaxHeight());
        ttsSlider.value=String(height);
        ttsHandle.setAttribute("aria-valuenow",String(height));
        ttsHandle.setAttribute("aria-valuemax",String(ttsMaxHeight()));
        if(save){try{ttsWindow.localStorage.setItem(ttsStorageKey,String(height));}catch(error){}}
        return height;
      };
      let ttsInitialHeight=ttsDefaultHeight;
      try{
        const saved=ttsWindow.localStorage.getItem(ttsStorageKey);
        if(saved!==null&&Number.isFinite(Number(saved)))ttsInitialHeight=Number(saved);
      }catch(error){}
      ttsSetHeight(ttsInitialHeight,false);
      let ttsDrag=null;
      const ttsBeginMouse=event=>{
        if(event.button!==0||!ttsHandle.contains(event.target)||ttsDrag)return;
        ttsDrag={kind:"mouse",y:event.clientY,height:ttsCurrentHeight()};
        ttsHandle.classList.add("is-dragging");
        doc.documentElement.classList.add("sifo-tts-resize-active");
        event.preventDefault();
      };
      const ttsMoveMouse=event=>{
        if(!ttsDrag||ttsDrag.kind!=="mouse")return;
        ttsSetHeight(ttsDrag.height+(ttsDrag.y-event.clientY),false);
        event.preventDefault();
      };
      const ttsEndMouse=()=>{
        if(!ttsDrag||ttsDrag.kind!=="mouse")return;
        ttsSetHeight(ttsCurrentHeight(),true);
        ttsDrag=null;ttsHandle.classList.remove("is-dragging");
        doc.documentElement.classList.remove("sifo-tts-resize-active");
      };
      const ttsBeginTouch=event=>{
        if(!ttsHandle.contains(event.target)||event.touches.length!==1||ttsDrag)return;
        const touch=event.touches[0];
        ttsDrag={kind:"touch",y:touch.clientY,height:ttsCurrentHeight()};
        ttsHandle.classList.add("is-dragging");
        doc.documentElement.classList.add("sifo-tts-resize-active");
        event.preventDefault();
      };
      const ttsMoveTouch=event=>{
        if(!ttsDrag||ttsDrag.kind!=="touch"||!event.touches.length)return;
        const touch=event.touches[0];
        ttsSetHeight(ttsDrag.height+(ttsDrag.y-touch.clientY),false);
        event.preventDefault();
      };
      const ttsEndTouch=()=>{
        if(!ttsDrag||ttsDrag.kind!=="touch")return;
        ttsSetHeight(ttsCurrentHeight(),true);
        ttsDrag=null;ttsHandle.classList.remove("is-dragging");
        doc.documentElement.classList.remove("sifo-tts-resize-active");
      };
      ttsHandle.addEventListener("mousedown",ttsBeginMouse);
      ttsWindow.addEventListener("mousemove",ttsMoveMouse,true);
      ttsWindow.addEventListener("mouseup",ttsEndMouse,true);
      ttsHandle.addEventListener("touchstart",ttsBeginTouch,{passive:false});
      ttsWindow.addEventListener("touchmove",ttsMoveTouch,{passive:false,capture:true});
      ttsWindow.addEventListener("touchend",ttsEndTouch,true);
      ttsWindow.addEventListener("touchcancel",ttsEndTouch,true);
      ttsWindow.addEventListener("blur",()=>{if(ttsDrag?.kind==="mouse")ttsEndMouse();else if(ttsDrag?.kind==="touch")ttsEndTouch()});
      ttsSlider.addEventListener("input",()=>ttsSetHeight(ttsSlider.value,false));
      ttsSlider.addEventListener("change",()=>ttsSetHeight(ttsSlider.value,true));
      ttsHandle.addEventListener("keydown",event=>{
        const current=ttsCurrentHeight();let next=current;
        if(event.key==="ArrowUp")next=current+12;
        else if(event.key==="ArrowDown")next=current-12;
        else if(event.key==="PageUp")next=current+40;
        else if(event.key==="PageDown")next=current-40;
        else if(event.key==="Home")next=ttsMinHeight;
        else if(event.key==="End")next=ttsMaxHeight();
        else return;
        event.preventDefault();ttsSetHeight(next,true);
      });
      ttsHandle.addEventListener("dblclick",()=>ttsSetHeight(ttsDefaultHeight,true));
      ttsWindow.addEventListener("resize",()=>ttsSetHeight(ttsCurrentHeight(),true));
    }

    const oldNav=doc.querySelectorAll("[data-page]");oldNav.forEach(el=>{if(el.dataset.page===active)el.click()});
    if(!doc.body.dataset.neuralBound){doc.body.dataset.neuralBound="1";doc.addEventListener("click",e=>{const nav=e.target.closest("[data-page]");if(nav)setActive(nav.dataset.page);});}
  },[prefs,active]);
  const onFrameLoad=()=>{setLegacyReady(true);try{const d=frame.current.contentDocument;if(d?.location.pathname.includes("/accounts/login")){setLogin(true);return}setLogin(false);injectLegacy();translateDocument(d,prefs.language||"id")}catch{setLogin(false)}};
  useEffect(()=>{if(legacyReady)injectLegacy()},[legacyReady,injectLegacy]);
  useEffect(()=>{document.documentElement.lang=prefs.language==="en"?"en":"id";translateDocument(document,prefs.language||"id");if(frame.current?.contentDocument)translateDocument(frame.current.contentDocument,prefs.language||"id")},[prefs.language,legacyReady]);
  useEffect(()=>{let cancelled=false;(async()=>{try{const r=await fetch("/api/stats/",{credentials:"same-origin"});if(r.status===401||r.redirected&&r.url.includes("/accounts/login")){if(!cancelled){setLogin(true);window.location.assign("/accounts/login/?next=/")}}}catch{}})();return()=>{cancelled=true}},[]);
  const go=id=>{setActive(id);const d=frame.current?.contentDocument;const target=d?.querySelector('[data-page="'+id+'"]');if(target)target.click();else if(id==="settings")d?.querySelector('[data-page="settings"]')?.click();};
  const reorder=(target)=>{if(!dragId||dragId===target)return;setPrefs(p=>{const a=[...p.order],from=a.indexOf(dragId),to=a.indexOf(target);if(from<0||to<0)return p;a.splice(from,1);a.splice(to,0,dragId);return {...p,order:a}});setDragId(null)};
  const reset=()=>setPrefs({...DEFAULTS,order:NAV.map(x=>x.id)});
  const applyPreset=id=>{const p=PRESETS[id];if(p)setPrefs(v=>({...v,...p,layout:id}))};
  const applyPalette=p=>setPrefs(v=>({...v,accent:p.accent,secondary:p.secondary,layout:"custom"}));
  const applyTheme=id=>{const t=THEME_BY_ID[id];if(t)setPrefs(v=>({...v,theme:t.id,themeMode:t.mode,themeBg:t.bg,themeSurface:t.surface,themeSurface2:t.surface2,themeSurface3:t.surface3,themeText:t.text,themeMuted:t.muted,themeLine:t.line,accent:t.accent,secondary:t.secondary,layout:"custom"}))};
  const toggleHidden=id=>setPrefs(p=>({...p,hidden:p.hidden.includes(id)?p.hidden.filter(x=>x!==id):[...p.hidden,id]}));
  return <div className={"app-shell tts-only-mode ui-"+(prefs.uiStyle||"minimal")+" "+(!prefs.motion?"no-motion":"")}>
    <Scene prefs={prefs}/>
    <div className="ambient ambient-a"/><div className="ambient ambient-b"/><div className="scan-overlay" style={{opacity:prefs.uiStyle==="cyberpunk"?prefs.scanlines/180:0}}/>
    <header className="topbar" style={{"--sifo-header-height":headerHeight+"px","--header-scale":Math.max(.38,Math.min(1.5,headerHeight/74))}}>
      <button className="hamburger" onClick={()=>setSidebar(v=>!v)} aria-label={sidebar?"Tutup navigasi":"Buka navigasi"} aria-expanded={sidebar} title={sidebar?"Tutup panel kiri":"Buka panel kiri"}>☰</button>
      <div className="brand" aria-label="SIFO"><div className="brand-logo">S</div><div className="brand-wordmark"><strong>SIFO</strong></div></div>
      <div className="top-center"><span className="live-dot"/> SYSTEM ONLINE <i/> NEURAL INTERFACE 3D</div>
      <div className="top-actions"><div className="language-switch" role="group" aria-label="Language / Bahasa" title="Ganti bahasa antarmuka"><button type="button" className={"language-switch-btn "+((prefs.language||"id")==="id"?"active":"")} aria-pressed={(prefs.language||"id")==="id"} onClick={()=>update("language","id")}>🇮🇩 ID</button><button type="button" className={"language-switch-btn "+(prefs.language==="en"?"active":"")} aria-pressed={prefs.language==="en"} onClick={()=>update("language","en")}>🇬🇧 EN</button></div><span className="clock-label">LOCAL AI CORE</span><button className="top-icon" onClick={()=>frame.current?.contentDocument?.getElementById("history-toggle")?.click()} title="Riwayat chat">▤</button><button className="top-icon" onClick={()=>setCustomOpen(true)} title="Kustomisasi bebas">⚙</button><form method="post" action="/accounts/logout/"><input type="hidden" name="csrfmiddlewaretoken" value={document.cookie.match(/csrftoken=([^;]+)/)?.[1]||""}/><button className="top-icon" title="Keluar">⇥</button></form></div>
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
        <div className="workspace-heading"><div><div className="overline">SIFO / {active.toUpperCase()} / SESSION</div><h1>{NAV.find(n=>n.id===active)?.label||"Neural Workspace"}</h1><p>{NAV.find(n=>n.id===active)?.desc||"Modular AI workspace"}</p></div><div className="workspace-actions"><span className="secure-pill">⌁ PRIVATE SESSION</span><button className="small-action" type="button" onClick={()=>{const d=frame.current?.contentDocument;const panel=d?.getElementById("customizer");if(panel?.classList.contains("open"))d?.getElementById("customizer-close")?.click();else d?.getElementById("customize-btn")?.click();}}>ADVANCED UI</button><button className="small-action bright" onClick={()=>{go("chat");frame.current?.contentDocument?.getElementById("new-chat-btn")?.click()}}>＋ NEW CHAT</button></div></div>
        <div className="legacy-frame-wrap"><iframe ref={frame} title="SIFO full feature workspace" src="/legacy/" onLoad={onFrameLoad} allow="microphone; clipboard-read; clipboard-write" /></div>
        {!legacyReady&&<div className="loading-cover"><div className="loader-orb"/><b>BOOTING NEURAL CORE</b><small>CONNECTING TO LOCAL AI SERVICES</small></div>}
      </main>
    </div>
    {customOpen&&<div className="custom-backdrop" onMouseDown={e=>{if(e.target===e.currentTarget)setCustomOpen(false)}}><section className="custom-panel">
      <div className="custom-head"><div><span className="overline">PERSONALIZATION ENGINE</span><h2>Customize your universe</h2><p>Atur hampir seluruh tampilan workspace.</p></div><button className="close" onClick={()=>setCustomOpen(false)}>×</button></div>
      <div className="custom-section"><h3>BAHASA ANTARMUKA / UI LANGUAGE</h3><label className="switch-row">Bahasa antarmuka<select value={prefs.language||"id"} onChange={e=>update("language",e.target.value)}><option value="id">🇮🇩 Bahasa Indonesia</option><option value="en">🇬🇧 English</option></select></label><p className="palette-caption">Pilihan ini mengubah bahasa Web UI. Bahasa suara TTS diatur terpisah.</p></div>
      <div className="preset-grid">{Object.entries(PRESETS).map(([id,p])=><button key={id} onClick={()=>applyPreset(id)} className={"preset "+(prefs.layout===id?"selected":"")}><span style={{background:p.accent,boxShadow:"0 0 15px "+p.accent}}/><b>{p.label}</b></button>)}</div>
      
      <div className="custom-section global-appearance-section"><h3>GLOBAL APPEARANCE</h3><div className="custom-section palette-section"><h3>160 CYBERPUNK COLOR THEMES</h3><p className="palette-caption">160 kombinasi neon cyberpunk unik: Tokyo night, synthwave, plasma, toxic circuit, holographic violet, dan lainnya. Pilih satu untuk menerapkan dua warna aksen sekaligus.</p><div className="color-palette-grid">{COLOR_PALETTE.map(p=><button key={p.id} type="button" className={"color-swatch "+(prefs.accent===p.accent&&prefs.secondary===p.secondary?"selected":"")} title={p.label+" · "+p.accent+" / "+p.secondary} aria-label={p.label} onClick={()=>applyPalette(p)} style={{background:"linear-gradient(135deg,"+p.accent+" 0 48%, "+p.secondary+" 52% 100%)"}}><span>{p.id}</span></button>)}</div></div><label className="switch-row">Color theme<select value={prefs.theme} onChange={e=>applyTheme(e.target.value)}>{THEME_PRESETS.map(t=><option key={t.id} value={t.id}>{t.name} · {t.mode==="dark"?"Dark":"Light"}</option>)}</select></label><label className="switch-row">Interface style<select value={prefs.uiStyle} onChange={e=>update("uiStyle",e.target.value)}>{UI_STYLE_OPTIONS.map(s=><option key={s.id} value={s.id}>{s.label}</option>)}</select></label><p className="palette-caption">15 gaya visual berbeda. Garis CRT dan scanline hanya aktif pada Cyberpunk.</p><label className="switch-row">Compact layout<input type="checkbox" checked={prefs.compact} onChange={e=>update("compact",e.target.checked)}/></label></div><div className="custom-section"><h3>COLOR DNA</h3><div className="color-row"><label>Primary neon<input type="color" value={prefs.accent} onChange={e=>update("accent",e.target.value)}/></label><label>Secondary neon<input type="color" value={prefs.secondary} onChange={e=>update("secondary",e.target.value)}/></label></div><label className="range-label">Glow intensity <b>{prefs.glow}%</b><input type="range" min="0" max="100" value={prefs.glow} onChange={e=>update("glow",+e.target.value)}/></label></div>
      <div className="custom-section"><h3>3D ENVIRONMENT</h3><label className="switch-row">3D particles / holographic scene<input type="checkbox" checked={prefs.scene} onChange={e=>update("scene",e.target.checked)}/></label><label className="range-label">Particle density <b>{prefs.particles}</b><input type="range" min="12" max="160" value={prefs.particles} onChange={e=>update("particles",+e.target.value)}/></label><label className="range-label">Perspective grid <b>{prefs.grid}%</b><input type="range" min="0" max="100" value={prefs.grid} onChange={e=>update("grid",+e.target.value)}/></label></div>
      <div className="custom-section"><h3>INTERFACE & MOTION</h3><label className="range-label">Glass transparency <b>{prefs.glass}%</b><input type="range" min="0" max="100" value={prefs.glass} onChange={e=>update("glass",+e.target.value)}/></label><label className="range-label">Scanline intensity <b>{prefs.scanlines}%</b><input type="range" min="0" max="80" value={prefs.scanlines} onChange={e=>update("scanlines",+e.target.value)}/></label><label className="switch-row">Animations<input type="checkbox" checked={prefs.motion} onChange={e=>update("motion",e.target.checked)}/></label><label className="switch-row">Compact workspace<input type="checkbox" checked={prefs.compact} onChange={e=>update("compact",e.target.checked)}/></label><label className="range-label">Sidebar width <b>{prefs.sidebar}px</b><input type="range" min="110" max="420" value={prefs.sidebar} onChange={e=>update("sidebar",+e.target.value)}/></label><label className="range-label">Font size <b>{prefs.font}px</b><input type="range" min="12" max="19" value={prefs.font} onChange={e=>update("font",+e.target.value)}/></label></div>
      <div className="custom-section"><h3>KARAOKE / TTS TYPOGRAPHY</h3><p className="palette-caption">Atur tampilan teks yang sedang dibacakan. Pengaturan tersimpan otomatis di browser ini.</p><label className="switch-row">Jenis huruf<select value={prefs.ttsFont} onChange={e=>update("ttsFont",e.target.value)}><option value="Arial, sans-serif">Arial · System</option><optgroup label="100 Google Fonts">{TTS_FONTS.map(font=><option key={font} value={`'${font}', sans-serif`}>{font}</option>)}</optgroup><option value="Verdana, sans-serif">Verdana · System</option><option value="Tahoma, sans-serif">Tahoma · System</option><option value="Georgia, serif">Georgia · System</option><option value="monospace">Monospace · System</option></select></label><label className="range-label">Ukuran huruf <b>{prefs.ttsFontSize}px</b><input type="range" min="12" max="32" step="1" value={prefs.ttsFontSize} onChange={e=>update("ttsFontSize",+e.target.value)}/></label><label className="range-label">Tinggi panel TTS <b>{prefs.ttsHeight}px</b><input type="range" min="36" max="110" step="1" value={prefs.ttsHeight} onChange={e=>update("ttsHeight",+e.target.value)}/></label><label className="switch-row">Ketebalan huruf<select value={String(prefs.ttsWeight)} onChange={e=>update("ttsWeight",+e.target.value)}><option value="400">Normal</option><option value="500">Sedang</option><option value="600">Semi-bold</option><option value="700">Bold</option><option value="800">Extra bold</option></select></label><div className="color-row"><label>Warna teks TTS<input type="color" value={prefs.ttsColor} onChange={e=>update("ttsColor",e.target.value)}/></label></div><label className="switch-row">Perataan teks<select value={prefs.ttsAlign} onChange={e=>update("ttsAlign",e.target.value)}><option value="center">Tengah</option><option value="left">Kiri</option></select></label><div style={{padding:"9px",borderRadius:"8px",background:"rgba(5,14,28,.7)",border:"1px solid var(--line)",fontFamily:prefs.ttsFont,fontSize:prefs.ttsFontSize,fontWeight:prefs.ttsWeight,color:prefs.ttsColor,textAlign:prefs.ttsAlign}}>Contoh teks Karaoke TTS</div></div>
      <div className="custom-section"><h3>MODULE VISIBILITY</h3><div className="visibility-grid">{NAV.map(n=><label key={n.id}><input type="checkbox" checked={!prefs.hidden.includes(n.id)} onChange={()=>toggleHidden(n.id)}/>{n.label}</label>)}</div></div>
      <div className="custom-footer"><button className="small-action" onClick={reset}>RESET DEFAULTS</button><button className="small-action bright" onClick={()=>setCustomOpen(false)}>APPLY CHANGES ✓</button></div>
    </section></div>}
    {login&&<div className="login-cover"><b>AUTHENTICATION REQUIRED</b><a href="/accounts/login/?next=/">OPEN SECURE LOGIN</a></div>}
    
  </div>;
}
createRoot(document.getElementById("root")).render(<App/>);
