## Khusus Antigravity (agy)
- Subagent bawaan Antigravity dipakai untuk pemanggilan role ad-hoc (§8).
- Worker pane default diluncurkan via `agy-auto` (`agy --dangerously-skip-permissions`). Jika binary `agy-auto` belum ada di PATH, minta persetujuan Pengguna sebelum memasang wrapper tersebut.
- Pergantian model di worker menggunakan `/model <model>` sesuai tier di `models.yaml`. `/new` dipakai untuk clean-room reset antar-role, dan `/compact` untuk kompaksi konteks.
- Shortcut: `/diff` (review + komentar inline dengan tombol `c`), `/btw <tanya>` (pertanyaan samping), `/learn` (menyimpan koreksi permanen).
