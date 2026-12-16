---
name: git-log-assistant
description: >
  Asisten git dan log harian dengan AI lokal (llama.cpp + Ministral-3B lewat
  llama-server OpenAI-compatible). Memberi model 5 tool aman: git_status,
  git_diff, git_log, read_file (whitelist), write_file (hanya folder output),
  lalu menghasilkan SATU draft pesan commit Conventional Commits untuk direview
  manusia. Tidak pernah commit/push sendiri dan tidak punya shell bebas.
  Use when: (1) user minta usulan pesan commit dari perubahan repo,
  (2) user minta ringkasan git status / diff / riwayat commit,
  (3) user minta merangkum file kerja atau log ke satu file output.
  Triggers: "usulkan commit", "cek git status", "lihat diff", "ringkas log git",
  "draft commit message", "apa yang berubah di repo ini".
---

# Git & Log Assistant

Harness ramping Python yang menghubungkan AI lokal ke pekerjaan git harian.
Skrip: `D:\AI\tools\git-log-assistant.py`.

## Prasyarat

Server model lokal hidup (OpenAI-compatible di `http://127.0.0.1:5001/v1`), mis.:

```powershell
powershell -ExecutionPolicy Bypass -File D:\AI\jalankan-ministral.ps1
```

## Cara pakai

```powershell
python D:\AI\tools\git-log-assistant.py "usulan pesan commit dari perubahan"
python D:\AI\tools\git-log-assistant.py --scope research_assistant "ringkas perubahan di folder ini"
python D:\AI\tools\git-log-assistant.py --save "cek isi rencana-setup-llm-lokal.md dan ringkas"
```

Opsi: `--workspace`, `--scope`, `--save`, `--max-turns`.

## Konfigurasi (env var, semua opsional)

| Env var | Default |
|---|---|
| `GLA_BASE_URL` | `http://127.0.0.1:5001/v1` |
| `GLA_MODEL` | `D:\AI\models\gguf\Ministral-3-3B-Instruct-2512-Q4_K_M.gguf` |
| `GLA_OUT_DIR` | `D:\AI\logs\git-assistant` |
| `GLA_WORKSPACE` | `D:\AI Agent\Opencode\Main-Workspace` |
| `GLA_READ_ROOTS` | `D:\AI\logs;D:\AI Agent\Opencode\Main-Workspace;D:\AI\tools` (dipisah `;`) |
| `GLA_GIT_EXE` | `C:\Program Files\Git\cmd\git.exe` |

## Kontrak keamanan

- `git_status`, `git_diff`, `git_log`, `read_file`: hanya baca (read_file dibatasi whitelist folder).
- `write_file`: hanya ke `GLA_OUT_DIR`.
- Tidak ada shell bebas, tidak ada commit/push otomatis: output adalah draft untuk direview.

## Batasan jujur

Model 3B bisa bertele-tele dan usulan commit-nya bisa meleset; perlakukan hasilnya
sebagai draft, verifikasi sebelum commit.

Repo publik: https://github.com/jab1e/llm-local-git-log-assistant
