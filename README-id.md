# skilldeck

Kelola skill dan server MCP untuk agent coding kamu dari satu tempat. Tanpa buka file config satu per satu.

[English version](README.md) · [Pasang](#pasang) · [Alur pemakaian](#alur-pemakaian-yang-mulus) · [Arti ikon](#arti-ikon-scope) · [Tradeoff](#tradeoff-yang-perlu-kamu-tahu)

<br/>

<img src="docs/shots/desktop-skills-dark.png" alt="skilldeck desktop menampilkan halaman Skills dalam mode gelap" width="900"/>

## Kenapa skilldeck ada

Setiap agent coding membaca katalog skill dan daftar server MCP saat mulai sesi. Kalau kamu punya 30 skill dan 5 server MCP, prompt sudah membengkak sebelum kamu mengetik apa pun.

Masalah kedua, library skill biasanya ditaruh di folder yang langsung dibaca agent. Jadi semua skill ikut aktif, dan perintah "matikan global" tidak mengubah apa pun.

skilldeck memisahkan dua hal itu. Library tinggal di `~/.agents/library/skills` dan tidak dibaca agent. Yang dibaca agent hanya symlink yang kamu pilih.

## Pasang

Lewat Homebrew:

```bash
brew install cyuberpunk/tap/skilldeck
```

Kalau kamu ingin build sendiri:

```bash
git clone https://github.com/cyuberpunk/skilldeck.git
cd skilldeck
make test
make install
```

Kamu butuh Go 1.24 atau lebih baru, Python 3.10, dan font terminal yang punya glyph `▤ ◉ ○ ╰`. Font Nerd Font aman.

## Alur pemakaian yang mulus

Satu hal yang perlu kamu tahu dulu: DSH membaca ulang folder skill sambil jalan, tetapi memasang server MCP sekali saat start. Agent lain membaca skill menurut waktu pindainya sendiri. Skill bisa berubah di tengah sesi, sedangkan server MCP DSH baru butuh restart.

Karena itu, skilldeck dipakai di dua batas sesi, bukan di tengah kerja:

```
┌─ sebelum ─────────────────────────────────────────────────────────┐
│ skilldeck --profile coding --repo ~/app   pilih set sekali        │
│ atau buka TUI lalu tekan a, space, dan !                          │
└───────────────────────────────────────────────────────────────────┘
                              ▼  mulai sesi agent; katalog mencerminkan pilihanmu
┌─ selama ──────────────────────────────────────────────────────────┐
│ perubahan di sini tidak memengaruhi sesi yang jalan               │
└───────────────────────────────────────────────────────────────────┘
                              ▼  selesai, review, tutup
┌─ setelah ─────────────────────────────────────────────────────────┐
│ skilldeck           tekan 4 usage, tekan 6 versi skill            │
│ lepas skill yang hanya dipakai untuk tugas tadi                   │
└───────────────────────────────────────────────────────────────────┘
```

### Kapan perubahannya berlaku

Ini hasil pengukuran di DSH 0.2.1-rc.5, bukan asumsi. Agent lain membaca skill menurut aturan masing-masing; angka di bawah khusus DSH.

| Perubahan | Berlaku | Biaya |
|---|---|---|
| Skill di-attach, di-detach, atau global on/off | step berikutnya, sesi tetap jalan | gratis |
| Profile di-apply | step berikutnya | gratis |
| Whitelist diubah | step berikutnya | gratis |
| Server MCP lewat MCP manager DSH sendiri | langsung, tool-nya ter-mount tanpa restart | prompt prefix berubah, cache provider hilang |
| Server MCP lewat skilldeck | setelah DSH restart | sama, ditambah restart |

Cara mengukurnya: satu skill percobaan ditulis ke `~/.dsh/skills`, lalu dipanggil lewat tool `skill` di sesi yang sama. Panggilan pertama gagal, step berikutnya berhasil. Setelah dihapus, skill itu hilang di step berikutnya. Jadi sesi yang sedang jalan memang menerima perubahan skill, hanya saja baru terpakai satu step setelahnya.

MCP berbeda. DSH memasang semua server saat start dan menyimpannya di memori. Menulis `mcp_manager.json` di belakangnya hanya berlaku saat DSH dibuka lagi, dan selama DSH jalan, dia bisa menulis ulang file itu dari memori, jadi toggle bisa kembali sendiri. Kalau server di-toggle dari MCP manager DSH, tool-nya langsung ter-mount tanpa restart.
Yang tidak bisa dilakukan skilldeck: menulis MCP di belakang DSH yang sedang jalan. Untuk itu pakai MCP manager DSH, atau tutup DSH lalu toggle dan buka lagi.

## Tampilan dan tombol

Jalankan `skilldeck` di folder repo yang mau kamu atur.

```bash
skilldeck                      # repo saat ini
skilldeck --repo ~/project/app # repo lain
skilldeck --profile design     # pakai profile, lalu buka TUI
```

Tombol yang sering dipakai:

| Tombol | Fungsi |
|---|---|
| `j` dan `k` | pindah baris |
| `Enter` | lipat atau buka grup |
| `t` | ganti pengelompokan: scope, collection, flat |
| `o` | ganti isi panel overview: budget atau connect |
| `f` | filter scope: semua, aktif, global, project, both, off |
| `space` | nyalakan atau matikan skill global, atau toggle server MCP |
| `a` dan `d` | attach atau detach skill di repo ini |
| `!` | pin skill atau server MCP ke always-on |
| `/` | cari skill berdasarkan nama |
| `]` dan `[` | lebarkan atau sempitkan kolom overview |
| `1` sampai `8` | pindah panel |
| `q` | keluar |

Tanpa TUI, semua panel bisa dicetak:

```bash
skilldeck --print skills
skilldeck --print skills --scope off
skilldeck --print skills --group collection
skilldeck --json --print agents
```

## Arti ikon scope

Setiap baris dimulai dengan satu ikon. Bentuk penuh berarti skill sedang aktif, bentuk kosong berarti tidak.

| Ikon | Scope | Arti |
|---|---|---|
| `◉` | both | aktif secara global dan di repo ini |
| `●` | global | ikut dimuat di setiap sesi agent |
| `○` | project | hanya dimuat di repo ini |
| `◇` | pool | disimpan di antrean, belum di-link |
| `·` | off | ada di library, tidak di-link ke mana pun, tidak pernah dimuat |
| `✕` | broken | link menunjuk folder yang sudah tidak ada |

Status yang paling sering bikin bingung adalah `off`. Itu bukan error. Skill-nya terpasang, hanya tidak dipakai.

## Berapa token yang kamu bayar

Setiap sesi membayar dua hal: baris katalog skill dan schema tool MCP. Isi penuh sebuah skill baru dibayar saat skill itu dipanggil.

Panel 5 menunjukkan angkanya untuk tiap agent:

```
agent      skills  catalog     mcp   total
dsh            13     1533   16652   18185
claude         16     1787       0    1787
opencode       40     4770       0    4770
```

Artinya, DSH mengirim sekitar 18 ribu token sebelum pesan pertama. Claude hanya 1,8 ribu. Angka ini yang perlu kamu kecilkan, bukan panjang percakapan.

Panel Skills sekarang menampilkan biaya katalog per skill. Baris grup menampilkan jumlah dan totalnya, misalnya `12 skills (1.4k)`.

## Mengelompokkan daftar skill

Tekan `t` untuk memilih cara pengelompokan.

Pertama, berdasarkan scope. Di dalam repo, skill `both` ikut masuk ke bagian project
karena dia memang ter-attach di sini:

```
   /project/franplus/agents,claude,devin,grok/skills
  ├─ find-skills                    ◉ 2 agents     81
  ├─ impeccable                     ◉ 4 agents    152
  ├─ documentation-and-adrs            4 agents    120
  ╰─ ui-taste                          1 agent      73
     global                            52 skills (15.3k)
  ├─ agent-canvas                      1 agent      42
  ╰─ async-rust                      ↪ 5 agents    104
```

Baca satu baris sebagai satu kalimat: nama, tanda, jumlah folder agent, lalu biayanya.
Hanya ada dua tanda, dan keduanya di belakang nama supaya nama tetap sejajar:

| Tanda | Arti |
|---|---|
| `◉` | skill aktif global dan juga ter-attach ke repo ini |
| `↪` | entri di foldernya berupa symlink ke library, bukan folder hasil copy |

Kolom `AGENTS` menghitung folder agent yang berbeda, bukan jumlah agent yang membaca:
`.agents/skills` tetap satu folder walau dibaca tiga belas agent. Inspector
menampilkan setiap folder dengan `↪ link` atau `▣ dir` beserta scope-nya.

Legenda di rail kiri memuat jumlah symlink. Tab strip otomatis sembunyi saat rail tampil.

### Mengelompokkan per collection

Tekan `t` dua kali untuk tampilan collection. Section scope tetap ada, lalu repo asal
skill masuk sebagai tingkat ketiga, jadi satu pohon menjawab asal skill tanpa
kehilangan jawaban apakah dia aktif di sini:

```
❯ /project/franplus/agents,claude,devin,grok/skills
  ├─ local (hand-written)
  │  ├─ documentation-and-adrs          4 agents    120
  │  ╰─ spec-driven-development         4 agents    152
  ├─ pbakaus/impeccable
  │  ╰─ impeccable                    ◉ 4 agents    152
  ╰─ vercel-labs/skills
     ╰─ find-skills                   ◉ 2 agents     81
     global                                52 skills (15.3k)
  ├─ Agents365-ai/mermaid-skill
  │  ╰─ mermaid-skill                   1 agent     127
  ╰─ Docsbook-io/docs-skills
     ├─ docs-automate                   1 agent     198
     ╰─ docs-manage                     1 agent     235
```

Tingkat satu scope, sama seperti header project. Tingkat dua collection, dengan garis
vertikal yang tetap turun kalau masih ada collection lain. Tingkat tiga skill. Header
scope tetap menjumlahkan skill dan biayanya; header collection dibiarkan kosong supaya
barisnya tidak sesak.


## Skill yang dimatikan dan tempatnya

Tidak ada yang dihapus. Setiap keadaan punya arti sendiri:

| Keadaan | Lokasi file | Dimuat? |
|---|---|---|
| `off` | `~/.agents/library/skills` | tidak |
| `pool` | `~/.dsh/skills-ondemand` | belum |
| `archived` | `~/.agents/library/archive/<name>-<stamp>` | tidak |
| `project` | library, di-link ke repo | hanya di repo itu |
| `global` | library, di-link ke home agent | setiap sesi |

Mematikan skill hanya mencabut symlink. File di library tetap ada, jadi kamu bisa menyalakannya lagi kapan saja tanpa kehilangan perubahan.

Kalau kamu memindahkan library, jalankan `repair` supaya link lama menunjuk ke tempat baru:

```bash
python3 ~/.agents/library/skills/skill-manager-engine/skill_manager.py repair
python3 ~/.agents/library/skills/skill-manager-engine/skill_manager.py repair --yes
```

## MCP

Panel MCP membaca konfigurasi user-level dari semua agent yang terpasang, lalu
mengelompokkan server berdasarkan agent dan file config asalnya. Server yang muncul
di dua agent adalah dua baris dengan status sendiri. Tekan `3` untuk membuka panel
MCP di TUI.

Hanya baris DSH yang bisa di-toggle dari skilldeck. Tekan `space`, lalu restart DSH
supaya berlaku. Baris agent lain read-only. Inspector menampilkan path config-nya,
dan kamu mengubah file itu di agent tersebut.

```bash
python3 ~/.agents/library/skills/skill-manager-engine/skill_manager.py mcp list
python3 ~/.agents/library/skills/skill-manager-engine/skill_manager.py mcp measure
```

Perintah `measure` membaca transkrip DSH terbaru dan menghitung jumlah tool serta
biaya schema tiap server DSH. Agent lain belum diukur. Daftar path config per agent
ada di [README Inggris](README.md#mcp-servers-across-agents).

Panel overview mode connect memperlihatkan server yang aktif dan skill yang ter-attach ke repo ini, masing-masing dengan root-nya.

## Profile

Profile baru di desktop mulai kosong: deskripsi kosong, tanpa skill, tanpa MCP.
Tulis deskripsi yang sesuai dengan pekerjaanmu, lalu centang hanya yang perlu.
Setelah disimpan, desktop kembali ke detail profile. Apply to project hanya mengubah
repo ini; Apply with global juga mengganti set global.

## Agent yang didukung

skilldeck mengikuti tabel [Agent Skills](https://agentskills.io), ditambah DSH dan OMP. Totalnya 78 agent. Setiap agent punya root project dan root global sendiri.

Link hanya ditulis ke root agent yang memang terpasang di mesinmu. Root `.agents/skills` dipakai tiga belas agent sekaligus, jadi menulis semua root untuk setiap skill hanya akan jadi noise.

Tabel lengkap ada di [bagian supported agents di README Inggris](README.md#supported-agents). Di mesin ini terdeteksi 15 agent, antara lain Claude Code, DSH, OpenCode, Pi, Grok, Devin, Zed, dan Windsurf.

Mau menambah agent? Satu baris di `engine/agent_registry.py` cukup. Deteksi, halaman Agents, dan penulisan link membaca tabel yang sama.

### Kenapa satu skill muncul di beberapa root

Setiap agent membaca root project-nya sendiri. Itu memang tujuannya:

- `.claude/skills` hanya dibaca Claude Code.
- `.devin/skills` hanya dibaca Devin for Terminal.
- `.grok/skills` hanya dibaca Grok Build.
- `.agents/skills` adalah root bersama yang dibaca tiga belas agent, termasuk Amp, Cline, Codex, Cursor, Gemini CLI, dan Copilot.

Jadi satu skill bisa muncul empat kali karena kamu meng-attach ke empat agent, bukan karena skilldeck menghitungnya empat kali. Panel overview menuliskan agent yang dilayani tiap root:

```
ATTACHED HERE 6 · 2 also global · 15 links
◉ .agents/skills  (5 agents)
◉ .claude/skills  (Claude)
◉ .devin/skills   (Devin)
◉ .grok/skills    (Grok)
```

`ATTACHED HERE` menghitung skill unik, `links` menghitung symlink. Installer yang Anda pakai juga memakai symlink, jadi `.devin/skills/foo` dan `.grok/skills/foo` menunjuk balik ke `.agents/skills/foo`, bukan menggandakan file.

### Apa yang dibaca satu agent

Daftar skill itu agregat dari semua root. Untuk melihat sudut pandang satu agent, pilih agent di panel Agents lalu tekan `s`, atau jalankan `skilldeck --print skills --agent claude`.

Dicek dari dokumentasi masing-masing project, bukan hanya dari tabel spec:

| Agent | Yang dibaca | Catatan |
|---|---|---|
| Claude Code | `.claude/skills`, `~/.claude/skills` | tidak membaca `.agents/skills` sendiri |
| Grok Build | `.grok/skills` dan `.agents/skills` di setiap tingkat, plus `.claude/skills` dan `.cursor/skills` untuk kompatibilitas | yang prioritas lebih tinggi menang: working directory, repo, lalu user; nama sama di-dedup |
| Devin for Terminal | `.agents/skills`, `.devin/skills`, `.windsurf/skills`, `.kiro/skills` | juga mengimpor `.claude/skills`, `.github/skills`, dan `.codex/skills` |
| Codex, Gemini CLI, Cline, Cursor, dan delapan lain | `.agents/skills` | root bersama |

Itu sebabnya `.agents/skills` jadi tempat paling portable untuk skill canonical: sebagian besar agent membacanya langsung. Claude Code pengecualiannya, jadi link ke `.claude/skills` tetap dibuat.

skilldeck memodelkan root utama tiap agent. Path kompatibilitas seperti Grok yang membaca `.claude/skills` belum dimodelkan, jadi tampilan per agent bisa kurang lengkap untuk agent itu.

### Mengadopsi skill yang sudah ada

Kalau folder agent sudah berisi skill tapi library masih kosong, jalankan import.
Perintah ini menyalin skill ke library, menyimpan aslinya sebagai backup, lalu
mengganti entri di folder agent dengan symlink ke library.

```
ENGINE=~/.agents/library/skills/skill-manager-engine/skill_manager.py
python3 "$ENGINE" add ~/Downloads/my-skills
python3 "$ENGINE" favorite ui-taste on
python3 "$ENGINE" tag add ui-taste review
python3 "$ENGINE" import --dry-run     # lihat dulu apa yang akan diadopsi
python3 "$ENGINE" import               # jalankan
python3 "$ENGINE" import --repo ~/project/my-app
```

Tidak ada file yang dihapus. Asli disimpan di `~/.dsh/import-backup/<timestamp>/`.
Kalau library sudah punya skill bernama sama dengan isi berbeda, skill itu
dilaporkan sebagai conflict dan dibiarkan, jadi tidak ada yang tertimpa. Kalau skill datang dari luar, `add` menyalinnya dari folder lokal atau URL git ke library, tanpa langsung meng-attach.

## Dipakai dari agent lewat MCP

Engine bisa bicara MCP lewat stdio, jadi agent dapat membaca dan mengubah state
skill sendiri. Tambahkan server MCP yang menjalankan `serve-mcp` lalu agent bisa
memanggil `scan_skills`, `attach_skill`, `detach_skill`, `set_favorite`, dan
`check_versions`. Semua lewat engine yang sama dengan TUI, jadi tidak ada dua
sumber kebenaran. Tidak ada tool yang menghapus skill.

## Aplikasi desktop

`apps/desktop` adalah shell Tauri 2 dengan frontend TypeScript biasa, dan engine
Python tetap satu-satunya penulis. Untuk sekarang hanya macOS dan Apple Silicon.
DMG tersedia di [rilis terbaru](https://github.com/cyuberpunk/skilldeck/releases/latest),
build ini unsigned dan belum dinotarisasi, jadi macOS menampilkan peringatan
Gatekeeper saat pertama dibuka.

App tidak membawa engine atau Python. Engine tetap milik CLI. Pasang CLI dulu:

```bash
brew install cyuberpunk/tap/skilldeck
```

App mencari engine di `~/.agents/library/skills/skill-manager-engine/skill_manager.py`
dan butuh Python 3.10 atau lebih baru. Tanpa itu, app melaporkan
`engine not found: set SKILLDECK_ENGINE`.

```bash
pnpm install --ignore-scripts
pnpm -C apps/desktop check && pnpm -C apps/desktop test
pnpm -C apps/desktop build
make desktop-app   # lalu buka .app yang dicetak
```

Buka `apps/desktop/src-tauri/target/debug/bundle/macos/skilldeck.app`, bukan
binary mentahnya: macOS mengambil ikon Dock dari bundle. Butuh Python 3.10 atau
lebih baru saat dijalankan. Syarat, layar, aset, dan batasannya ada di
[docs/desktop.md](docs/desktop.md).

## Tradeoff yang perlu kamu tahu

Setiap pilihan desain punya biaya. Ini yang akan kamu rasakan:

- Library di luar folder baca agent berarti satu langkah tambahan: skill baru tidak aktif sampai kamu mengaktifkannya.
- Aktivasi lewat symlink tidak bisa menimpa agent yang menyimpan skill di config pribadinya.
- Perubahan hanya masuk di batas sesi, jadi sesi panjang tidak melihat edit yang dibuat setelahnya.
- Toggle MCP butuh restart DSH, dan itu membuang cache provider.
- Profile mengganti seluruh set global, jadi skill yang tidak ada di profile berhenti dimuat. Whitelist adalah jalannya keluar.
- Biaya katalog diukur per file. Kalau agent memotong atau menulis ulang deskripsi, angka aslinya bisa berbeda.
- Panel usage hanya menghitung panggilan `skill` yang eksplisit. Skill yang dimuat dari katalog tapi tidak pernah dipanggil tidak meninggalkan jejak.
- Cek versi memanggil GitHub API, jadi butuh `gh` yang sudah login. Hasilnya di-cache enam jam.

Batasan lain: Windows belum diuji, panel usage hanya membaca transkrip DSH, Claude Code, dan OMP, dan dua skill dengan nama folder sama tidak bisa hidup bersama.

## Ikut mengembangkan

```bash
make test      # semua tes: engine Python, go vet, tes Go
make build     # build binary lokal
make install   # pasang ke ~/.local/bin dan folder engine
```

Sebelum kirim perubahan, baca [CONTRIBUTING.md](CONTRIBUTING.md). Branch `main` dikunci: semua perubahan lewat pull request, dan hanya owner yang bisa bypass.

## Lisensi

[MIT](LICENSE) © 2026 cyuberpunk
