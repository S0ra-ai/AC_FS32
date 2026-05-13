#!/usr/bin/env python3
"""Convert AC_FS32 custom CHANGELOG to TaskFlow DSL format.

Input:  CHANGELOG (current custom format, 22 entries)
Output: CHANGELOG.dsl (TaskFlow DSL with header + :history + entries)

Rules:
- Header: :project / :author / :desc / :version / :last_update / :history
- Each entry: 4-space indent for version line, 8-space for :brief and bullets
- Date: YYYY-MM-DD -> YYYY/MM/DD
- Drop leading `v` from version: vX.Y.Z -> X.Y.Z
- Duplicate versions (v0.7.2 x2, v0.7.1 x2) get .1 suffix on second occurrence
- Each ### Section -> :brief Section text (concatenated if multiple)
- Top-level `- ` bullets stay as `- ` items (8-space indent)
- Nested `  - ` sub-bullets keep relative indent, become 12-space lines
- Skip `Co-authored-by:` trailer lines
"""

import re
import sys
from pathlib import Path

REPO = Path(r"E:\Project\ARCHIVE\AC_FS32")
SRC = REPO / "CHANGELOG"
DST = REPO / "CHANGELOG.dsl"

text = SRC.read_text(encoding="utf-8")
lines = text.splitlines()

VERSION_RE = re.compile(r"^-{0,3}(v\d+\.\d+(?:\.\d+){0,3})\s+-\s+(\d{4}-\d{2}-\d{2})\s+\(([0-9a-f]{7,})\)\s+\[([^\]]+)\]")

entries = []
cur = None
for ln in lines:
    m = VERSION_RE.match(ln)
    if m:
        if cur:
            entries.append(cur)
        cur = {
            "version": m.group(1)[1:],  # drop leading 'v'
            "date": m.group(2).replace("-", "/"),
            "hash": m.group(3),
            "branch": m.group(4),
            "body": [],
        }
    elif cur is not None:
        cur["body"].append(ln)
if cur:
    entries.append(cur)

print(f"Parsed {len(entries)} entries", file=sys.stderr)

# Disambiguate duplicate versions (use commit order)
seen = {}
for e in entries:
    v = e["version"]
    if v in seen:
        seen[v] += 1
        e["version"] = f"{v}.{seen[v]}"
        print(f"Renamed dup {v} -> {e['version']} ({e['hash']})", file=sys.stderr)
    else:
        seen[v] = 0


def render_entry(e):
    """Render one entry in TaskFlow DSL format."""
    out = []
    out.append(f"    {e['version']} - {e['date']} ({e['hash']}) [{e['branch']}]")

    body = [l for l in e["body"] if not l.startswith("Co-authored-by:")]
    # Strip leading/trailing blank lines, separator lines
    while body and (not body[0].strip() or body[0].strip() == "---"):
        body.pop(0)
    while body and (not body[-1].strip() or body[-1].strip() == "---"):
        body.pop()

    sections = []  # list of (header, [lines])
    cur_section = None
    for ln in body:
        s = ln.strip()
        if s == "---":
            continue
        if s.startswith("### "):
            cur_section = s[4:]
            sections.append((cur_section, []))
        else:
            if not sections:
                sections.append(("Changes", []))
            sections[-1][1].append(ln)

    # Build :brief from section headers
    headers = [h for h, _ in sections if h and h != "Changes"]
    brief = " / ".join(headers) if headers else "Changes"
    out.append(f"        :brief {brief}")

    # Emit bullets from each section
    for header, slines in sections:
        for ln in slines:
            stripped = ln.rstrip()
            if not stripped.strip():
                continue
            # Determine indent level (count leading spaces)
            leading = len(ln) - len(ln.lstrip(" "))
            content = ln.strip()
            if content.startswith("- "):
                if leading == 0:
                    out.append(f"        - {content[2:]}")
                else:
                    out.append(f"            {content}")
            elif content.startswith("|"):
                # markdown table -> indent as 12-space data line
                out.append(f"            {content}")
            else:
                # Plain prose line under a bullet -> 12-space continuation
                out.append(f"            {content}")

    return "\n".join(out)


# Build full output
header = """\
'''
:project AC_FS32 - 智能机器人控制系统
:author k1d (https://github.com/ZhuchenZhong)
:desc 记录项目的重大变更和版本历史
:version 0.7.11.10
:last_update 2026/05/13
'''

:history
"""

entry_blocks = [render_entry(e) for e in entries]

# Insert anchor entry pointing to v1 archive after newest
anchor = """\
    0.1.0 - 2025/12/14 [main]
        :brief 项目初始版本（v1.x 完整历史已归档至 doc/changelog/v1/CHANGELOG）
        - feat: 初始化项目结构与核心模块（EventBus / StateStore / DataBuffer / StreamChannel）
        - feat: 硬件抽象层（Camera / AudioInput / AudioOutput / MotorDriver）
        - feat: MainController 主控与生命周期管理
        - docs: 完整 v0.9.2 ~ v1.39.1 历史保留在 doc/changelog/v1/CHANGELOG（1952 行 DSL 格式）
"""

full = header + "\n\n".join(entry_blocks) + "\n\n" + anchor

# Write CRLF + UTF-8 no BOM
full_crlf = full.replace("\r\n", "\n").replace("\n", "\r\n")
DST.write_bytes(full_crlf.encode("utf-8"))

print(f"Written {DST} ({len(full_crlf)} bytes, {full.count(chr(10))} lines)", file=sys.stderr)
