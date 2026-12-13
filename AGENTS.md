# AGENTS.md

Panduan untuk agent yang mengerjakan proyek skilldeck. Rencana dan status ada di `PLAN.md`.

## Ruang lingkup

- Mengatur skill global dan per project untuk DSH, Claude Code, OpenCode, OMP, Pi, dan Codex.
- Mengatur server MCP lewat storage milik plugin `@local/mcp-manager`.
- Pig (pi-in-go) tidak dikerjakan.

## Sumber kebenaran

Engine Python `~/.agents/library/skills/skill-manager-engine/skill_manager.py` adalah satu-satunya penulis state dan symlink. TUI Go hanya membaca dan memanggil engine lewat subprocess. Jangan menambah penulis kedua.

## Aturan kerja

- Baca `PLAN.md` dan `CONSTRAINTS.md` sebelum mengubah apa pun. Jangan melemahkan `CONSTRAINTS.md` untuk meloloskan perubahan.
- Jangan mengubah profil DSH, sesi, atau kredensial tanpa izin eksplisit.
- Jangan menghapus data sesi, paket, atau config. Folder asli di target skill tidak boleh ditimpa; engine harus melaporkan `skip real dir`.
- Jangan menaruh library di load path mana pun. `~/.agents/skills` adalah root global DSH dan harus tetap tipis.

## Verifikasi wajib sebelum melapor selesai

1. `python3 ~/.agents/library/skills/skill-manager-engine/test_skill_manager.py` lulus.
2. `cd ~/project/skill-manager && make test` lulus, dan `make build` menghasilkan binary.
3. Uji di home sementara (`--home`) bila menyentuh target skill.
4. Bila menyentuh UI: jalankan dengan `--print` minimal, dan lihat layarnya di terminal nyata.

Catatan toolchain: `~/go/pkg/mod` tidak bisa ditulis dari sesi agent. Makefile memakai `GOCACHE` dan `GOPATH` di dalam direktori proyek.

## Gaya kode

- Engine: Python standar, tanpa dependensi baru.
- TUI: Go dengan Bubble Tea dan Lip Gloss. Palet pastel.
- Komentar hanya untuk alasan non-obvious. Tandai jalan pintas dengan `shortcut: <batasannya>, <kapan ditingkatkan>`.