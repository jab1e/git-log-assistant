#!/usr/bin/env python3
"""Install Git & Log Assistant config untuk banyak AI agent sekaligus.

Path & bentuk konfigurasi diverifikasi ke dokumentasi resmi tiap agent
(Des 2026). Ringkas:

- Skill  : folder <name>/SKILL.md (OpenCode, Claude Code, OpenHands)
- Rule   : satu file markdown di folder konfigurasi agent
  (Cursor, Windsurf, Cline, Roo, Continue, Copilot, Kiro, Amazon Q)
- Snippet: blok markdown yang di-append ke file instruksi repo
  (AGENTS.md, GEMINI.md, QWEN.md, CONVENTIONS.md, .goosehints, .junie/AGENTS.md)

Catatan path global per agent (flag --global):
  opencode  ~/.config/opencode/skills/<name>/SKILL.md
  claude    ~/.claude/skills/<name>/SKILL.md
  codex     ~/.codex/AGENTS.md  (AGENTS.override.md menang bila ada)
  gemini    ~/.gemini/GEMINI.md
  qwen      ~/.qwen/QWEN.md
  roo       ~/.roo/rules/<file>.md
  zed       %APPDATA%/Zed/AGENTS.md (Windows) | ~/.config/zed/AGENTS.md
  amp       ~/.config/amp/AGENTS.md
  warp      ~/.agents/AGENTS.md
  kiro      ~/.kiro/steering/<file>.md
  goose     ~/.config/goose/.goosehints
  openhands ~/.agents/skills/<name>/SKILL.md

Pemakaian:
  python install_agent_config.py --list
  python install_agent_config.py --agent all --workspace "D:\\proyek-saya"
  python install_agent_config.py --agent cursor --workspace . --dry-run
  python install_agent_config.py --agent claude-code --global
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

SKILL_NAME = "git-log-assistant"
START = "<!-- git-log-assistant:start -->"
END = "<!-- git-log-assistant:end -->"

SKILL_MD = """---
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
Skrip: `D:\\AI\\tools\\git-log-assistant.py`.

## Prasyarat

Server model lokal hidup (OpenAI-compatible di `http://127.0.0.1:5001/v1`), mis.:

```powershell
powershell -ExecutionPolicy Bypass -File D:\\AI\\jalankan-ministral.ps1
```

## Cara pakai

```powershell
python D:\\AI\\tools\\git-log-assistant.py "usulan pesan commit dari perubahan"
python D:\\AI\\tools\\git-log-assistant.py --scope research_assistant "ringkas perubahan di folder ini"
python D:\\AI\\tools\\git-log-assistant.py --save "cek isi rencana-setup-llm-lokal.md dan ringkas"
```

Opsi: `--workspace`, `--scope`, `--save`, `--max-turns`.

## Konfigurasi (env var, semua opsional)

| Env var | Default |
|---|---|
| `GLA_BASE_URL` | `http://127.0.0.1:5001/v1` |
| `GLA_MODEL` | `D:\\AI\\models\\gguf\\Ministral-3-3B-Instruct-2512-Q4_K_M.gguf` |
| `GLA_OUT_DIR` | `D:\\AI\\logs\\git-assistant` |
| `GLA_WORKSPACE` | `D:\\AI Agent\\Opencode\\Main-Workspace` |
| `GLA_READ_ROOTS` | `D:\\AI\\logs;D:\\AI Agent\\Opencode\\Main-Workspace;D:\\AI\\tools` (dipisah `;`) |
| `GLA_GIT_EXE` | `C:\\Program Files\\Git\\cmd\\git.exe` |

## Kontrak keamanan

- `git_status`, `git_diff`, `git_log`, `read_file`: hanya baca (read_file dibatasi whitelist folder).
- `write_file`: hanya ke `GLA_OUT_DIR`.
- Tidak ada shell bebas, tidak ada commit/push otomatis: output adalah draft untuk direview.

## Batasan jujur

Model 3B bisa bertele-tele dan usulan commit-nya bisa meleset; perlakukan hasilnya
sebagai draft, verifikasi sebelum commit.

Repo publik: https://github.com/jab1e/git-log-assistant
"""

RULES_BLOCK = """## Git & Log Assistant (AI lokal)

Saat tugas git/log muncul (usulkan commit, cek status/diff, ringkas log), jalankan:

```powershell
python D:\\AI\\tools\\git-log-assistant.py "<permintaan>"
```

- Prasyarat: llama-server lokal hidup di `http://127.0.0.1:5001/v1`.
- 5 tool aman: `git_status`, `git_diff`, `git_log`, `read_file` (whitelist),
  `write_file` (folder output saja). Tidak ada shell bebas.
- Output adalah DRAFT pesan commit untuk direview: jangan commit/push tanpa
  konfirmasi user.
- Konfigurasi lewat env var `GLA_*` (lihat
  https://github.com/jab1e/git-log-assistant).
"""


@dataclass(frozen=True)
class AgentSpec:
    key: str
    name: str
    kind: str  # skill | rule | snippet
    project_paths: tuple[str, ...]
    global_paths: tuple[str, ...] = ()
    note: str = ""


AGENTS: dict[str, AgentSpec] = {
    a.key: a
    for a in [
        AgentSpec("opencode", "OpenCode", "skill",
                  (".opencode/skills/git-log-assistant/SKILL.md",),
                  ("~/.config/opencode/skills/git-log-assistant/SKILL.md",)),
        AgentSpec("claude-code", "Claude Code", "skill",
                  (".claude/skills/git-log-assistant/SKILL.md",),
                  ("~/.claude/skills/git-log-assistant/SKILL.md",)),
        AgentSpec("codex", "Codex CLI", "snippet",
                  ("AGENTS.md",), ("~/.codex/AGENTS.md",),
                  note="CODEX_HOME; ~/.codex/AGENTS.override.md menang"),
        AgentSpec("gemini-cli", "Gemini CLI", "snippet",
                  ("GEMINI.md",), ("~/.gemini/GEMINI.md",)),
        AgentSpec("qwen-code", "Qwen Code", "snippet",
                  ("QWEN.md",), ("~/.qwen/QWEN.md",),
                  note="juga membaca AGENTS.md"),
        AgentSpec("cursor", "Cursor", "rule",
                  (".cursor/rules/git-log-assistant.mdc",)),
        AgentSpec("windsurf", "Windsurf", "rule",
                  (".windsurf/rules/git-log-assistant.md",)),
        AgentSpec("cline", "Cline", "rule",
                  (".clinerules/git-log-assistant.md",)),
        AgentSpec("roo", "Roo Code", "rule",
                  (".roo/rules/git-log-assistant.md",),
                  ("~/.roo/rules/git-log-assistant.md",),
                  note="fallback lama: .roorules"),
        AgentSpec("continue", "Continue", "rule",
                  (".continue/rules/git-log-assistant.md",)),
        AgentSpec("copilot", "GitHub Copilot (VS Code)", "rule",
                  (".github/instructions/git-log-assistant.instructions.md",),
                  note="plus blok di .github/copilot-instructions.md"),
        AgentSpec("aider", "Aider", "snippet", ("CONVENTIONS.md",)),
        AgentSpec("zed", "Zed", "snippet", ("AGENTS.md",),
                  ("win:%APPDATA%/Zed/AGENTS.md", "unix:~/.config/zed/AGENTS.md"),
                  note="global: %APPDATA%\\Zed\\AGENTS.md (Windows) / ~/.config/zed/AGENTS.md (Unix)"),
        AgentSpec("amp", "Amp", "snippet", ("AGENTS.md",),
                  ("~/.config/amp/AGENTS.md",)),
        AgentSpec("crush", "Crush", "snippet", ("AGENTS.md",)),
        AgentSpec("warp", "Warp", "snippet", ("AGENTS.md",),
                  ("~/.agents/AGENTS.md",),
                  note="WARP.md masih didukung (legacy, prioritas bila keduanya ada)"),
        AgentSpec("junie", "JetBrains Junie", "snippet",
                  (".junie/AGENTS.md",),
                  note="bisa juga AGENTS.md di root"),
        AgentSpec("kiro", "Kiro", "rule",
                  (".kiro/steering/git-log-assistant.md",),
                  ("~/.kiro/steering/git-log-assistant.md",),
                  note="frontmatter inclusion opsional"),
        AgentSpec("amazon-q", "Amazon Q Developer", "rule",
                  (".amazonq/rules/git-log-assistant.md",)),
        AgentSpec("goose", "Goose", "snippet", (".goosehints",),
                  ("~/.config/goose/.goosehints",)),
        AgentSpec("openhands", "OpenHands", "skill",
                  (".agents/skills/git-log-assistant/SKILL.md",),
                  ("~/.agents/skills/git-log-assistant/SKILL.md",),
                  note="legacy .openhands/skills & .openhands/microagents"),
        AgentSpec("copilot-instructions", "GitHub Copilot (blok repo)",
                  "snippet", (".github/copilot-instructions.md",)),
    ]
}


def list_agents() -> str:
    lines = [f"{len(AGENTS)} agent didukung:", ""]
    for a in AGENTS.values():
        extra = f"  [{a.note}]" if a.note else ""
        g = " + global" if a.global_paths else ""
        lines.append(f"  {a.key:<22} {a.name:<28} {a.kind:<8}{g}{extra}")
        for p in a.project_paths:
            lines.append(f"      project: {p}")
        for p in a.global_paths:
            lines.append(f"      global : {p}")
    return "\n".join(lines)


def rule_frontmatter(agent_key: str) -> str:
    if agent_key == "cursor":
        return ("---\n"
                "description: Git & Log Assistant (AI lokal) untuk status/diff/log "
                "dan draft pesan commit\n"
                "globs:\n"
                "alwaysApply: false\n"
                "---\n\n")
    if agent_key == "copilot":
        return "---\napplyTo: \"**\"\n---\n\n"
    return ""


def upsert_block(path: Path, block: str, dry: bool) -> str:
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if START in text and END in text:
        pre, rest = text.split(START, 1)
        _, post = rest.split(END, 1)
        new = pre + START + "\n" + block + END + post
        action = "UPDATED"
    else:
        sep = "\n\n" if text.strip() else ""
        new = text + sep + START + "\n" + block + END + "\n"
        action = "APPENDED"
    if not dry:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(new, encoding="utf-8", newline="\n")
    return action


def install_one(spec: AgentSpec, target: Path, dry: bool, force: bool) -> str:
    if spec.kind == "skill":
        if target.exists() and not force:
            return f"SKIP exists (pakai --force): {target}"
        if not dry:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(SKILL_MD, encoding="utf-8", newline="\n")
        return f"{'DRY' if dry else 'INSTALLED'} skill -> {target}"

    if spec.kind == "rule":
        if target.exists() and not force:
            return f"SKIP exists (pakai --force): {target}"
        content = rule_frontmatter(spec.key) + RULES_BLOCK
        if not dry:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8", newline="\n")
        return f"{'DRY' if dry else 'INSTALLED'} rule -> {target}"

    # snippet: idempotent block upsert
    action = upsert_block(target, RULES_BLOCK + "\n", dry)
    return f"{'DRY ' if dry else ''}{action} snippet -> {target}"


def resolve(root: Path, raw: str) -> Path | None:
    if raw.startswith("win:"):
        if os.name != "nt":
            return None
        raw = raw[4:]
    elif raw.startswith("unix:"):
        if os.name == "nt":
            return None
        raw = raw[5:]
    raw = os.path.expandvars(raw)
    if "%" in raw:  # env var tidak ada di OS ini
        return None
    if raw.startswith("~/"):
        return Path(os.path.expanduser(raw))
    p = Path(raw)
    return p if p.is_absolute() else root / p


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--agent", default="", help="key agent, 'all', atau kosong untuk --list")
    ap.add_argument("--workspace", default=".", help="root proyek target (default: folder ini)")
    ap.add_argument("--global", dest="globally", action="store_true",
                    help="pakai path user-level (~) bila agent mendukung")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="timpa file yang sudah ada")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    if args.list or not args.agent:
        print(list_agents())
        return 0

    keys = list(AGENTS) if args.agent == "all" else [k.strip() for k in args.agent.split(",")]
    unknown = [k for k in keys if k not in AGENTS]
    if unknown:
        print(f"ERROR: agent tidak dikenal: {', '.join(unknown)}", file=sys.stderr)
        print("Pakai --list untuk daftar.", file=sys.stderr)
        return 2

    root = Path(args.workspace).expanduser().resolve()
    if not root.exists():
        print(f"ERROR: workspace tidak ada: {root}", file=sys.stderr)
        return 2

    seen: dict[Path, str] = {}
    for key in keys:
        spec = AGENTS[key]
        paths = spec.global_paths if (args.globally and spec.global_paths) else spec.project_paths
        if args.globally and not spec.global_paths:
            print(f"  {key:<22} tidak punya path global, dilewati")
            continue
        for raw in paths:
            target = resolve(root, raw)
            if target is None:
                print(f"  {key:<22} path '{raw}' tidak berlaku di OS ini, dilewati")
                continue
            if target in seen:
                print(f"  {key:<22} -> {target} (sudah ditangani oleh {seen[target]})")
                continue
            seen[target] = key
            print(f"  {key:<22} {install_one(spec, target, args.dry_run, args.force)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
