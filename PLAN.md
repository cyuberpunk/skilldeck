# skilldeck

Satu binary Go untuk mengatur profil skill dan server MCP, dipanggil dari path mana pun.

Status: fitur inti selesai dan teruji. Lihat "Status" di bawah.

## Masalah yang diselesaikan

`~/.agents/skills` adalah root global DSH (rank 500 `user-agents`), sehingga seluruh isinya selalu masuk katalog prompt setiap sesi. Mengubah `agentsHome` di `cordis.patch.yml` tidak berpengaruh. Akibatnya "global off" tidak pernah benar-benar mematikan skill.

Perbaikan: library dipindah ke `~/.agents/library/skills`, yang bukan load path. Semua target global dan project kini berisi symlink yang dikelola engine.

## Arsitektur

```
~/.agents/library/skills/<name>        library, tidak dimuat DSH
~/.agents/skill-profiles/<name>.json   definisi profil
~/.agents/skill-state.json             profil aktif, per repo, cache usage dan MCP
~/project/skill-manager/cmd/skilldeck  TUI Go (bubbletea + lipgloss)
~/.agents/library/skills/skill-manager-engine/skill_manager.py   engine, satu-satunya penulis
```

TUI tidak menyimpan state. Semua mutasi lewat engine Python via subprocess.

## Perintah

```sh
skilldeck                                   # TUI untuk repo saat ini
skilldeck --profile coding --repo /path     # terapkan profil, lalu buka TUI
skilldeck --print skills|profiles|mcp|usage # teks, tanpa TTY
skilldeck --json --print skills             # untuk agent dan skrip
```

Engine: `scan [--managed]`, `global`, `attach`, `detach`, `profiles`, `profile`, `state`, `mcp list|on|off|measure`, `usage`, `archive`, `restore`, `audit`.

## Profil

`{"name","description","global":[],"project":[],"mcp":[]}`. Menerapkan profil **mengganti** himpunan global: skill yang tidak terdaftar berhenti dimuat.

Profil bawaan: `coding`, `design`, `writing`, `ops`, `full`.

## Whitelist

Skill dan MCP di whitelist selalu aktif di semua profil, dan menolak dimatikan sampai entrinya dihapus. Disimpan di `~/.agents/skill-state.json` pada kunci `whitelist`.

```sh
python3 $E whitelist list
python3 $E whitelist add skill|mcp <name>
python3 $E whitelist remove skill|mcp <name>
```

Di TUI, `!` pada baris skill atau MCP menambah atau menghapus. Baris bertanda `always` ada di whitelist.

## Keputusan

- Binary baru `skilldeck`; `skillmgr` lama (untuk OMP) tidak ditimpa.
- Skill dari katalog agen lain disalin ke library, bukan di-symlink, supaya menghapus katalog asal tidak memutus library.
- Toggle MCP menulis `~/.dsh/storages/mcp_manager.json`; berlaku setelah restart DSH. Route HTTP `/api/mcp-manager` menolak tanpa auth, jadi tidak dipakai.
- Biaya token MCP diukur dari system message di seluruh riwayat transkrip (`mcp measure`), bukan ditebak. Server yang sudah dimatikan tetap menyimpan biayanya.
- Usage hanya menghitung skill yang dipanggil lewat tool `skill`; skill yang dimuat otomatis dari katalog tidak meninggalkan jejak.

## Status

1. Engine dengan library baru, profil, state, MCP, usage: selesai. `python3 test_skill_manager.py` lulus.
2. TUI Go dengan panel skills, profiles, mcp, usage, help: selesai. `go test ./cmd/skilldeck/` 9 tes lulus.
3. Build dan install ke `~/.local/bin/skilldeck`: selesai.
4. Verifikasi TUI di terminal nyata: dirender lewat pty, tombol `p` dan `m` terbukti mengganti panel. Belum dicoba tangan untuk navigasi penuh dan tema terang.
5. Migrasi library dan pemangkasan katalog: selesai, katalog DSH turun dari 40 ke 16 skill.
6. Non-interaktif: `--profile` tanpa TTY keluar bersih dengan kode 0 setelah menerapkan profil.

## Yang belum diverifikasi

- TUI di terminal interaktif sungguhan untuk navigasi penuh, konfirmasi, dan tema terang.
- Perilaku OMP dan OpenCode setelah target global mereka berisi symlink library.
- 68 symlink dangling di `~/.claude/skills` (menunjuk ke paket tersio lama) sudah ada sebelum pekerjaan ini; `audit` melaporkannya tetapi belum dibersihkan.

## Batasan yang diketahui

- `usage` membaca transkrip dengan `zstd`; bila biner itu hilang, perintah gagal dengan pesan jelas.
- Scan memuat semua target global, termasuk skill yang tidak dikelola library; TUI menyaringnya lewat `--managed`.
- Folder nyata di target tidak pernah ditimpa: engine melaporkan `skip real dir`.
