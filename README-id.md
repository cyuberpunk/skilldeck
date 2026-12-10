# skilldeck

Kelola skill dan server MCP untuk agent coding kamu dari satu tempat. Tanpa buka file config satu per satu.

[English version](README.md) · [Pasang](#pasang) · [Alur pemakaian](#alur-pemakaian-yang-mulus) · [Arti ikon](#arti-ikon-scope) · [Tradeoff](#tradeoff-yang-perlu-kamu-tahu)

<br/>

<img src="docs/shots/skills.png" alt="skilldeck menampilkan skill per scope" width="900"/>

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

Ini satu hal yang perlu kamu tahu dulu: agent membaca katalog skill dan daftar MCP saat sesi mulai. Perubahan dari skilldeck tidak masuk ke sesi yang sedang berjalan.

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

Yang paling penting: perubahan skill berlaku di sesi berikutnya dan gratis. Perubahan MCP butuh restart DSH dan mahal, karena prompt prefix dibangun ulang dan cache provider hilang.

Jadi pakai aturan ini:

1. Pasang dan lepas skill per tugas. Skill yang tidak di-link tidak dibayar sama sekali.
2. Pilih profile daripada menyalakan sepuluh skill satu per satu.
3. Whitelist skill yang tidak boleh mati. Isinya bertahan saat kamu ganti profile.
4. Kumpulkan perubahan MCP, lalu restart sekali.
5. Cek biaya sebelum sesi panjang. Panel 5 menunjukkan apa yang akan dikirim tiap agent.

skilldeck tidak bisa memuat ulang agent yang sedang jalan. Tidak ada agent yang menyediakan hook untuk itu, jadi ini batasan yang sama untuk semua tool sejenis.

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

Pertama, berdasarkan scope. Ini yang paling berguna saat kamu ingin tahu apa yang sedang aktif:

```
◉ both                                             2 skills (233)
  ├─ find-skills                           ━──────     81
  ╰─ impeccable                            ━──────    152
● global                                          51 skills (15.0k)
  ├─ agent-canvas                          ━──────     42
○ project                                          4 skills (0.4k)
· off                                             11 skills (0)
```

Kedua, berdasarkan collection, yaitu repo asal skill tersebut:

```
◉ addyosmani/agent-skills                         12 skills (1.9k)
  ├─ code-review-and-quality               ━──────    189
  ╰─ security-and-hardening                ━──────    244
◉ pstack (Lauren)                                 29 skills (9.1k)
```

Ketiga, flat. Semua skill dalam satu daftar, tanpa grup.

## Skill yang dimatikan dan tempatnya

Tidak ada yang dihapus. Setiap keadaan punya arti sendiri:

| Keadaan | Lokasi file | Dimuat? |
|---|---|---|
| `off` | `~/.agents/library/skills` | tidak |
| `pool` | `~/.dsh/skills-ondemand` | belum |
| `archived` | `~/.dsh/skill-archive` | tidak |
| `project` | library, di-link ke repo | hanya di repo itu |
| `global` | library, di-link ke home agent | setiap sesi |

Mematikan skill hanya mencabut symlink. File di library tetap ada, jadi kamu bisa menyalakannya lagi kapan saja tanpa kehilangan perubahan.

Kalau kamu memindahkan library, jalankan `repair` supaya link lama menunjuk ke tempat baru:

```bash
python3 ~/.agents/library/skills/skill-manager-engine/skill_manager.py repair
python3 ~/.agents/library/skills/skill-manager-engine/skill_manager.py repair --yes
```

## MCP

Tekan `3` untuk panel MCP, lalu `space` untuk menyalakan atau mematikan server. Setelah itu restart DSH supaya berlaku.

```bash
python3 ~/.agents/library/skills/skill-manager-engine/skill_manager.py mcp list
python3 ~/.agents/library/skills/skill-manager-engine/skill_manager.py mcp measure
```

Perintah `measure` membaca transkrip DSH terbaru dan menghitung jumlah tool serta biaya schema tiap server. Jalankan setelah menambah atau menghapus server.

Panel overview mode connect memperlihatkan server yang aktif dan skill yang ter-attach ke repo ini, masing-masing dengan root-nya.

## Agent yang didukung

skilldeck mengikuti tabel [Agent Skills](https://agentskills.io), ditambah DSH dan OMP. Totalnya 78 agent. Setiap agent punya root project dan root global sendiri.

Link hanya ditulis ke root agent yang memang terpasang di mesinmu. Root `.agents/skills` dipakai tiga belas agent sekaligus, jadi menulis semua root untuk setiap skill hanya akan jadi noise.

Tabel lengkap ada di [bagian supported agents di README Inggris](README.md#supported-agents). Di mesin ini terdeteksi 15 agent, antara lain Claude Code, DSH, OpenCode, Pi, Grok, Devin, Zed, dan Windsurf.

Mau menambah agent? Satu baris di `engine/agent_registry.py` cukup. Deteksi, halaman Agents, dan penulisan link membaca tabel yang sama.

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
