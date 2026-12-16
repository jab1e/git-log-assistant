# Git & Log Assistant

Harness Python ramping yang menghubungkan AI lokal (llama.cpp `llama-server`, OpenAI-compatible) ke pekerjaan git harian: model bisa melihat status repo, membaca diff, membaca riwayat commit, dan membaca/menulis file yang diizinkan, lalu mengusulkan satu pesan commit Conventional Commits yang siap kamu review.

Dibangun dan diuji di laptop RTX 3050 4GB dengan Ministral-3-3B Q4_K_M (ctx 8192, KV q8_0, flash-attention on, full-VRAM ±2,6GB, ±66 t/s decode).

## Kenapa harness ramping, bukan agent besar?

Percobaan di mesin yang sama menunjukkan harness agent besar (mis. OpenCode) mengirim prompt ±40 ribu token — melebihi konteks lokal yang praktis di VRAM 4GB, dan prefill-nya runtuh di puluhan detik per ribuan token. Harness ini mengirim system prompt pendek + 5 skema tool kecil, sehingga muat di ctx 8192.

## Tool yang tersedia untuk model

| Tool | Kenapa aman |
|---|---|
| `git_status` | Hanya baca. File tracked diprioritaskan; untracked di-ringkas per folder. |
| `git_diff` | Hanya baca. `git diff` tetap (tanpa shell bebas), opsional per-file/staged. |
| `git_log` | Hanya baca. Meniru gaya commit repo. |
| `read_file` | Whitelist folder: `D:\AI\logs`, workspace, `D:\AI\tools`. |
| `write_file` | Hanya ke folder output `D:\AI\logs\git-assistant\`. |

Tidak ada tool eksekusi shell bebas dan tidak ada tool commit/push otomatis: model hanya menghasilkan draft, kamu yang memutuskan.

## Prasyarat

- Windows, Python 3, Git for Windows (`C:\Program Files\Git\cmd\git.exe`)
- llama.cpp build CUDA + model lokal, mis.:
  ```powershell
  powershell -ExecutionPolicy Bypass -File D:\AI\jalankan-ministral.ps1
  ```
  Server OpenAI-compatible harus hidup di `http://127.0.0.1:5001/v1`.

## Pemakaian

```powershell
python D:\AI\tools\git-log-assistant.py "usulan pesan commit dari perubahan"
python D:\AI\tools\git-log-assistant.py --scope research_assistant "ringkas perubahan di folder ini"
python D:\AI\tools\git-log-assistant.py --save "cek isi rencana-setup-llm-lokal.md dan ringkas"
```

Opsi: `--workspace` (default workspace OpenCode), `--scope` (batasi git ke subfolder), `--save` (simpan jawaban ke `D:\AI\logs\git-assistant\hasil-<ts>.md`), `--max-turns`.

## Batasan yang jujur

Model 3B kadang bertele-tele dan usulan commit-nya bisa meleset; posisinya generator draft untuk direview, bukan committer otomatis. File untracked tidak punya diff sehingga hanya disebut sebagai ringkasan.

## Konfigurasi (env var, opsional)

| Env var | Default |
|---|---|
| `GLA_BASE_URL` | `http://127.0.0.1:5001/v1` |
| `GLA_MODEL` | `D:\AI\models\gguf\Ministral-3-3B-Instruct-2512-Q4_K_M.gguf` |
| `GLA_OUT_DIR` | `D:\AI\logs\git-assistant` |
| `GLA_WORKSPACE` | `D:\AI Agent\Opencode\Main-Workspace` |
| `GLA_READ_ROOTS` | `D:\AI\logs;D:\AI Agent\Opencode\Main-Workspace;D:\AI\tools` |
| `GLA_GIT_EXE` | `C:\Program Files\Git\cmd\git.exe` |

## Pakai sebagai Skill (OpenCode)

`SKILL.md` di folder ini bisa disalin ke `.opencode/skills/git-log-assistant/`
sebuah workspace, lalu agen memanggilnya otomatis saat tugas git muncul.
