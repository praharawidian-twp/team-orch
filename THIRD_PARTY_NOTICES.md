# Third-Party Notices

team-orch sendiri dirilis di bawah [MIT License](./LICENSE). Repositori ini juga membundel materi
pihak ketiga berikut. Materi tersebut tetap berada di bawah lisensi aslinya; pemberitahuan di bawah
wajib ikut disertakan pada setiap salinan atau bagian substansial dari materi tersebut.

## Everything Claude Code (ECC)

- **Sumber**: https://github.com/affaan-m/everything-claude-code
- **Lisensi**: MIT License
- **Hak cipta**: Copyright (c) 2026 Affaan Mustafa
- **Materi yang dibundel** (sebagian diadaptasi untuk team-orch/Antigravity):
  - `.agents/skills/ecc/` — termasuk `references/the-shortform-guide.md`, `references/the-longform-guide.md`,
    `references/the-security-guide.md`, dan `references/COMMANDS-QUICK-REF.md`
  - `.agents/skills/ecc-guide/` (`skills/ecc-guide` di repo asal, kontribusi komunitas)
  - `.agents/skills/ecc-recipes/` (`skills/ecc-recipes` di repo asal, kontribusi komunitas oleh KyawZinLatt)

```
MIT License

Copyright (c) 2026 Affaan Mustafa

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Perangkat yang tidak dibundel

Perangkat berikut hanya dirujuk atau dipasang terpisah atas persetujuan Pengguna; kodenya tidak
disertakan di repositori ini dan tunduk pada lisensinya masing-masing:
Herdr, Playwright/Chromium (dipasang oleh `ui-capture setup --yes`), runtime agen (Antigravity,
Claude Code, Codex, Gemini CLI, Cursor), dan server MCP yang tercantum di
`.agents/meta-studio/mcp/configs/mcp-catalog.yaml`.
