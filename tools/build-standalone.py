#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 index.html 与本地音频打包成一个可直接分享的单文件 HTML。

用法:
    python3 tools/build-standalone.py

输入:
    index.html + bgm.mp3 + static/*.mp3 + 图标 + manifest.webmanifest
输出:
    dist/tiandakeng.html + 图标 + manifest.webmanifest

改动游戏请改 index.html（或拆分后的源码），不要直接改 dist/tiandakeng.html，
改完重新运行本脚本即可。脚本会在锚点缺失时直接报错，避免静默生成坏文件。
"""
from pathlib import Path

import base64
import mimetypes
import json
import shutil
import sys

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "index.html"
OUTPUT = ROOT / "dist" / "tiandakeng.html"
MANIFEST = ROOT / "manifest.webmanifest"
ICON_FILES = ("apple-touch-icon.png", "icon-192.png", "icon-512.png")

AUDIO_SUFFIXES = {".mp3", ".wav", ".ogg", ".m4a"}
SKIP_DIRS = {".git", "node_modules"}

PLAY_SOUND_ANCHOR = "const audio = new Audio(filename);"
BGM_INIT_ANCHOR = (
    "    if (this.player) {\n"
    "      this.player.volume = 0.3;\n"
    "    }"
)
BGM_SOURCE_ANCHOR = '  <source src="bgm.mp3" type="audio/mpeg">\n'
HEADER_ANCHOR = '<meta charset="UTF-8">\n'

HEADER_COMMENT = (
    "<!-- 单文件构建产物：由 tools/build-standalone.py 从 index.html 生成；"
    "请修改 index.html 后重新构建，不要直接编辑本文件。 -->\n"
)


def data_uri(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    payload = base64.b64encode(path.read_bytes()).decode("ascii")
    return "data:%s;base64,%s" % (mime, payload)


def replace_once(html: str, anchor: str, replacement: str, label: str) -> str:
    count = html.count(anchor)
    if count != 1:
        raise SystemExit(
            "[build-standalone] 找不到唯一的%s锚点（匹配到 %d 处），"
            "请检查 index.html 是否改动。" % (label, count)
        )
    return html.replace(anchor, replacement)


def collect_audio() -> list:
    files = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() not in AUDIO_SUFFIXES:
            continue
        relative = path.relative_to(ROOT)
        if any(part in SKIP_DIRS or part.startswith(".") for part in relative.parts):
            continue
        files.append(path)
    return sorted(files, key=lambda p: p.relative_to(ROOT).as_posix())


def main() -> int:
    if not SOURCE.exists():
        raise SystemExit("[build-standalone] 找不到 index.html")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    html = SOURCE.read_text(encoding="utf-8")

    html = replace_once(html, HEADER_ANCHOR, HEADER_ANCHOR + HEADER_COMMENT, "head")
    html = replace_once(
        html,
        PLAY_SOUND_ANCHOR,
        "const audio = new Audio(resolveEmbeddedAsset(filename));",
        "playSound",
    )
    html = replace_once(
        html,
        BGM_INIT_ANCHOR,
        "    if (this.player) {\n"
        "      this.player.src = resolveEmbeddedAsset('bgm.mp3');\n"
        "      this.player.volume = 0.3;\n"
        "    }",
        "背景音乐初始化",
    )
    html = replace_once(html, BGM_SOURCE_ANCHOR, "", "BGM <source>")

    audio_files = collect_audio()
    if not audio_files:
        raise SystemExit("[build-standalone] 没有找到任何音频资源")

    key_width = max(len(p.relative_to(ROOT).as_posix()) for p in audio_files)
    entries = []
    for path in audio_files:
        rel = path.relative_to(ROOT).as_posix()
        uri = data_uri(path)
        entries.append(
            "  %-*s : %s," % (key_width + 2, json.dumps(rel), json.dumps(uri))
        )

    embedded = (
        '<script id="embedded-media">\n'
        "/* 由 tools/build-standalone.py 自动生成的内嵌音频，请勿手改。\n"
        "   修改/新增音频后重新运行构建脚本。 */\n"
        "window.__EMBEDDED_ASSETS__ = {\n"
        + "\n".join(entries)
        + "\n};\n"
        "function resolveEmbeddedAsset(name) {\n"
        "  var assets = window.__EMBEDDED_ASSETS__ || {};\n"
        "  return assets[name] || name;\n"
        "}\n"
        "</script>\n"
    )

    # 主屏幕图标：dist 内会复制真实 PNG；如果只分享单个 HTML，图标文件缺失时退回内嵌图标
    apple_icon = ROOT / "apple-touch-icon.png"
    if not apple_icon.exists():
        raise SystemExit("[build-standalone] 找不到 apple-touch-icon.png")
    icon_fallback = (
        '<script id="touch-icon-fallback">\n'
        "/* 单文件分享时图标文件可能不在旁边，加载失败时退回内嵌图标。 */\n"
        "(function () {\n"
        "  var link = document.querySelector('link[rel=\"apple-touch-icon\"]');\n"
        "  if (!link || typeof Image === 'undefined') return;\n"
        "  var probe = new Image();\n"
        "  probe.onerror = function () {\n"
        "    link.href = " + json.dumps(data_uri(apple_icon)) + ";\n"
        "  };\n"
        "  probe.src = link.href;\n"
        "}());\n"
        "</script>\n"
    )

    closing = "</body>"
    closing_count = html.count(closing)
    if closing_count != 1:
        raise SystemExit(
            "[build-standalone] 找不到唯一的 </body>（匹配到 %d 处）。" % closing_count
        )
    html = html.replace(closing, embedded + icon_fallback + closing)

    OUTPUT.write_bytes(html.encode("utf-8"))

    for name in ICON_FILES:
        icon_path = ROOT / name
        if not icon_path.exists():
            raise SystemExit("[build-standalone] 找不到图标文件 %s" % name)
        shutil.copyfile(icon_path, OUTPUT.parent / name)

    if not MANIFEST.exists():
        raise SystemExit("[build-standalone] 找不到 manifest.webmanifest")
    try:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit("[build-standalone] manifest.webmanifest 不是合法 JSON：%s" % exc)
    manifest["start_url"] = "./" + OUTPUT.name
    (OUTPUT.parent / MANIFEST.name).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    source_bytes = SOURCE.stat().st_size
    output_bytes = OUTPUT.stat().st_size
    audio_bytes = sum(p.stat().st_size for p in audio_files)
    print(
        "[build-standalone] 已生成 %s\n"
        "  内嵌音频: %d 个（原始 %.1f KB）\n"
        "  图标与清单: %d 个图标 + manifest.webmanifest 已复制到 %s\n"
        "  index.html: %.1f KB -> %s: %.1f KB"
        % (
            OUTPUT.relative_to(ROOT),
            len(audio_files),
            audio_bytes / 1024.0,
            len(ICON_FILES),
            OUTPUT.parent.relative_to(ROOT),
            source_bytes / 1024.0,
            OUTPUT.relative_to(ROOT).as_posix(),
            output_bytes / 1024.0,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
