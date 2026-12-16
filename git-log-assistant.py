#!/usr/bin/env python3
"""Git & Log Assistant v1.1 — harness ramping untuk AI lokal (Ministral-3-3B).

Memakai llama-server lokal (http://127.0.0.1:5001, OpenAI-compatible) dengan
tool calling level API. Prasyarat: server Ministral sudah jalan, mis.:
  powershell -ExecutionPolicy Bypass -File D:\\AI\\jalankan-ministral.ps1

v1.1 (perbaikan dari smoke test):
  - git_status kini memisahkan file TRACKED (prioritas, selalu ditampilkan)
    dari file UNTRACKED (di-ringkas per folder dengan jumlah, bukan 90 baris).
  - Tool baru git_log: 10 commit terakhir agar gaya pesan commit mengikuti
    riwayat repo, bukan asumsi.
  - Argumen baru --scope: kunci operasi ke satu subfolder sehingga model tidak
    kebanjiran proteksi seluruh workspace.
  - git_diff menerima param path untuk diff per file tertentu.
  - System prompt menegaskan: jika hanya untracked noise, JANGAN mengarang
    commit; cukup usulkan .gitignore bila pantas.

Contoh:
  python D:\\AI\\tools\\git-log-assistant.py "usulan pesan commit dari perubahan"
  python D:\\AI\\tools\\git-log-assistant.py --scope research_assistant "ringkas perubahan di folder ini"
  python D:\\AI\\tools\\git-log-assistant.py --save "cek isi rencana-setup-llm-lokal.md dan ringkas"
"""

import argparse
import json
import os
import subprocess
import sys
import urllib.request
from collections import OrderedDict
from datetime import datetime
from pathlib import Path

# Semua nilai dapat di-override lewat env var (GLA_*). Default sesuai mesin ini.
BASE_URL = os.environ.get("GLA_BASE_URL", "http://127.0.0.1:5001/v1")
MODEL = os.environ.get(
    "GLA_MODEL", r"D:\AI\models\gguf\Ministral-3-3B-Instruct-2512-Q4_K_M.gguf"
)
OUT_DIR = Path(os.environ.get("GLA_OUT_DIR", r"D:\AI\logs\git-assistant"))
DEFAULT_WORKSPACE = Path(
    os.environ.get("GLA_WORKSPACE", r"D:\AI Agent\Opencode\Main-Workspace")
)
DEFAULT_READ_ROOTS = os.environ.get(
    "GLA_READ_ROOTS",
    ";".join(
        [
            r"D:\AI\logs",
            r"D:\AI Agent\Opencode\Main-Workspace",
            r"D:\AI\tools",
        ]
    ),
)
READ_ROOTS = [Path(r) for r in DEFAULT_READ_ROOTS.split(";") if r.strip()]
MAX_READ_CHARS = 12000
MAX_DIFF_CHARS = 9000
MAX_STATUS_LINES = 45
GIT_EXE = os.environ.get("GLA_GIT_EXE", r"C:\Program Files\Git\cmd\git.exe")

SYSTEM = (
    "Kamu asisten git dan log lokal berbahasa Indonesia.\n"
    "Urutan kerja wajib:\n"
    "1) git_status lebih dulu. File tracked yang berubah (M/A/D/R) adalah yang "
    "relevan untuk commit; daftar untracked hanya disediakan sebagai ringkasan.\n"
    "2) Untuk file tracked yang berubah, panggil git_diff (bisa per-file lewat "
    "param path) supaya usulanmu berdasar isi nyata, bukan tebakan.\n"
    "3) git_log untuk membaca gaya pesan commit pada 10 commit terakhir dan "
    "samakan gaya (type(scope): ringkasan bila repo memakainya).\n"
    "4) Akhiri dengan SATU usulan pesan commit tegas (tanpa daftar alternatif "
    "bersyarat) + daftar file yang berubah.\n"
    "Aturan tegas: JANGAN mengarang isi diff/status yang tidak kamu lihat dari "
    "hasil tool. Bila tidak ada file tracked yang berubah dan sisanya hanya file "
    "untracked/tmp noise, katakan 'tidak ada perubahan yang layak commit'; "
    "bila pantas, usulkan tambahan .gitignore untuk push tanpa membawa noise. "
    "Gunakan Bahasa Indonesia kecuali jenis/scope commit (conventional)."
)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "git_status",
            "description": "Status repo: file tracked yang berubah (prioritas) + ringkasan file untracked, cakupannya sesuai scope sesi.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_diff",
            "description": "Isi diff. staged=true bila memakai perubahan yang sudah di-stage; path optional untuk satu file saja.",
            "parameters": {
                "type": "object",
                "properties": {
                    "staged": {"type": "boolean", "default": False},
                    "path": {"type": "string", "description": "mis. rencana-setup-llm-lokal.md"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_log",
            "description": "Daftar commit terakhir (pesan satu baris) untuk meniru gaya commit repo.",
            "parameters": {
                "type": "object",
                "properties": {"n": {"type": "integer", "default": 10}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Baca file teks dari folder yang diizinkan (D:\\AI\\logs, workspace, D:\\AI\\tools).",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Simpan teks ke folder output D:\\AI\\logs\\git-assistant dengan nama file yang diberikan.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["filename", "content"],
            },
        },
    },
]


def call_model(messages):
    payload = {
        "model": MODEL,
        "messages": messages,
        "tools": TOOLS,
        "tool_choice": "auto",
        "temperature": 0.0,
    }
    req = urllib.request.Request(
        BASE_URL + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=600) as resp:
        return json.load(resp)


def run_git(workspace: Path, args, scope_rel=None):
    if scope_rel is not None:
        args = list(args) + ["--", str(scope_rel)]
    proc = subprocess.run(
        [GIT_EXE, "-C", str(workspace), *args],
        capture_output=True, text=True, timeout=60,
    )
    return (proc.stdout or "").strip(), (proc.stderr or "").strip(), proc.returncode


def collapse_untracked(lines):
    """Ringkas ??-lines: kumpulkan per folder tingkat pertama paling dalam runtun baris."""
    groups = OrderedDict()
    for ln in lines:
        p = ln[3:].strip()  # strip "?? "
        p = p.rstrip("/")
        parts = p.split("/")
        if len(parts) > 1:
            key = parts[0]
        else:
            key = p
        groups.setdefault(key, []).append(p)
    out = []
    for key, files in groups.items():
        if len(files) == 1 and key == files[0]:
            out.append(key)
        else:
            out.append(f"{key}/  ({len(files)} file)")
    return out


def tool_git_status(workspace: Path, scope_rel=None):
    out, _err, rc = run_git(workspace, ["status", "--short"], scope_rel)
    if rc != 0:
        return "(bukan repo git / git error)"
    if not out:
        return "(bersih: tidak ada perubahan dan tidak ada file untracked)"
    tracked, untracked = [], []
    for ln in out.splitlines():
        code = ln[:2]
        if code.startswith("??"):
            untracked.append(ln)
        else:
            tracked.append(ln.strip())
    parts = [f"branch: {branch_of(workspace)}"]
    if tracked:
        parts.append("TRACKED BERUBAH (prioritas):")
        parts.extend(tracked[:60])
        if len(tracked) > 60:
            parts.append(f"... dan {len(tracked) - 60} baris tracked lagi")
    if untracked:
        collapsed = collapse_untracked(untracked)
        parts.append(f"UNTRACKED (ringkasan, {len(untracked)} baris):")
        parts.extend(collapsed[:MAX_STATUS_LINES])
        if len(collapsed) > MAX_STATUS_LINES:
            parts.append(f"... dan {len(collapsed) - MAX_STATUS_LINES} entri lagi")
        parts.append("Catatan: file untracked TIDAK punya diff; buat pesan commit "
                     "hanya untuk file tracked.")
    return "\n".join(parts)


def branch_of(workspace: Path):
    out, _e, _rc = run_git(workspace, ["branch", "--show-current"])
    return out or "(detached)"


def tool_git_diff(workspace: Path, staged=False, path=None, scope_rel=None):
    args = ["diff", "--cached"] if staged else ["diff"]
    if path:
        args = args + ["--", path]
        diff_out, _e, _rc = run_git(workspace, args)
    else:
        diff_out, _e, _rc = run_git(workspace, args, scope_rel)
    out = diff_out.strip() or "(diff kosong — tidak ada perubahan untuk cakupan ini)"
    if len(out) > MAX_DIFF_CHARS:
        out = out[:MAX_DIFF_CHARS] + "\n...[diff dipotong agar muat konteks]"
    return out


def tool_git_log(workspace: Path, n=10):
    out, _e, _rc = run_git(workspace, ["log", "--oneline", "-n", str(max(1, min(n, 25)))])
    return out or "(belum ada commit di repo ini)"


def tool_read_file(raw_path: str):
    p = Path(raw_path).expanduser().resolve()
    if not any(p == root or root in p.parents for root in READ_ROOTS):
        return f"ERROR: path di luar whitelist: {p}"
    if not p.is_file():
        return f"ERROR: file tidak ditemukan: {p}"
    text = p.read_text(encoding="utf-8", errors="replace")
    if len(text) > MAX_READ_CHARS:
        text = text[:MAX_READ_CHARS] + "\n...[file dipotong agar muat konteks]"
    return text


def tool_write_file(filename: str, content: str):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    safe = Path(filename).name
    if not safe:
        return "ERROR: nama file kosong"
    dest = OUT_DIR / safe
    dest.write_text(content, encoding="utf-8")
    return f"OK tersimpan: {dest} ({len(content)} karakter)"


def main():
    ap = argparse.ArgumentParser(description="Git & Log Assistant (AI lokal) v1.1")
    ap.add_argument("prompt", nargs="+", help="permintaan dalam Bahasa Indonesia")
    ap.add_argument("--workspace", default=str(DEFAULT_WORKSPACE))
    ap.add_argument("--scope", default=None,
                    help="batasi operasi git ke subfolder relatif workspace")
    ap.add_argument("--save", action="store_true",
                    help="simpan jawaban akhir ke D:\\AI\\logs\\git-assistant\\hasil-<ts>.md")
    ap.add_argument("--max-turns", type=int, default=10)
    args = ap.parse_args()

    workspace = Path(args.workspace)
    scope_rel = args.scope.replace("/", "\\") if args.scope else None
    messages = [
        {"role": "system", "content": SYSTEM + f"\nScope git sesi ini: "
         f"{args.scope if args.scope else '(seluruh workspace)'}."},
        {"role": "user", "content": " ".join(args.prompt)},
    ]

    final_text = None
    for turn in range(1, args.max_turns + 1):
        resp = call_model(messages)
        msg = resp["choices"][0]["message"]
        tool_calls = msg.get("tool_calls") or []
        if not tool_calls:
            final_text = msg.get("content") or ""
            print(f"[turn {turn}] jawaban final")
            break
        messages.append(msg)
        for tc in tool_calls:
            fn = tc["function"]["name"]
            try:
                fn_args = json.loads(tc["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                fn_args = {}
            print(f"[turn {turn}] EXEC {fn} {fn_args}")
            if fn == "git_status":
                result = tool_git_status(workspace, scope_rel)
            elif fn == "git_diff":
                result = tool_git_diff(workspace, bool(fn_args.get("staged", False)),
                                       fn_args.get("path"), scope_rel)
            elif fn == "git_log":
                result = tool_git_log(workspace, int(fn_args.get("n", 10)))
            elif fn == "read_file":
                result = tool_read_file(str(fn_args.get("path", "")))
            elif fn == "write_file":
                result = tool_write_file(str(fn_args.get("filename", "")),
                                         str(fn_args.get("content", "")))
            else:
                result = f"ERROR: tool tidak dikenal: {fn}"
            messages.append({
                "role": "tool",
                "tool_call_id": tc.get("id", ""),
                "name": fn,
                "content": result,
            })

    if final_text is None:
        final_text = "(turn maksimum tercapai tanpa jawaban final)"
    print("\n===== JAWABAN ASSISTANT =====\n")
    print(final_text)
    if args.save:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        dest = OUT_DIR / f"hasil-{ts}.md"
        dest.write_text(final_text, encoding="utf-8")
        print(f"\n[tersimpan] {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
