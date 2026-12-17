#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
使用 Playwright Chromium 渲染正版「戴耳机小橘猫」高清图标：
- 输出 web/cat-icon.png (128x128)
- 输出 liangli.ico (16, 24, 32, 48, 64, 128, 256)
- 通知 Windows 资源管理器刷新桌面快捷方式图标缓存
"""
from __future__ import annotations

import ctypes
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright

APP_DIR = Path(__file__).resolve().parent.parent
WEB_ICON = APP_DIR / "web" / "cat-icon.png"
ICO_PATH = APP_DIR / "liangli.ico"
TMP_PNG = APP_DIR / "tools" / "_cat_icon_512.png"

# 直接沿用 web/cat.js 中「戴耳机开干猫」的正版配色与五官，做特写居中构图
ICON_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<style>
  html, body {
    margin: 0;
    padding: 0;
    width: 256px;
    height: 256px;
    background: transparent;
    overflow: hidden;
  }
  svg {
    display: block;
    width: 256px;
    height: 256px;
  }
</style>
</head>
<body>
<svg viewBox="0 0 256 256" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="bgGrad" x1="0" y1="0" x2="0.2" y2="1">
      <stop offset="0%" stop-color="#fff4db"/>
      <stop offset="55%" stop-color="#ffe0b5"/>
      <stop offset="100%" stop-color="#f7b97c"/>
    </linearGradient>
    <linearGradient id="ginger" x1="0" y1="0" x2="0.25" y2="1">
      <stop offset="0%" stop-color="#ffca79"/>
      <stop offset="100%" stop-color="#f49946"/>
    </linearGradient>
    <clipPath id="cardClip">
      <rect x="10" y="10" width="236" height="236" rx="58"/>
    </clipPath>
  </defs>

  <!-- 暖阳圆角底板 -->
  <rect x="10" y="10" width="236" height="236" rx="58" fill="url(#bgGrad)" stroke="#e69e5c" stroke-width="6"/>

  <!-- 柔和山景底纹（与主台呼应） -->
  <g clip-path="url(#cardClip)">
    <circle cx="196" cy="58" r="24" fill="#fffbe6" opacity="0.9"/>
    <path d="M10 198 Q78 164 146 190 Q206 206 246 176 V246 H10 Z" fill="#9eb886" opacity="0.55"/>
    <path d="M10 214 Q112 186 246 212 V246 H10 Z" fill="#7aa078" opacity="0.55"/>
  </g>

  <!-- 戴耳机小橘猫特写（居中放大，小尺寸在托盘/桌面也超清晰） -->
  <g transform="translate(128, 140) scale(1.62) translate(-110, -76)">
    <!-- 软萌小身体半身隐入底部 -->
    <ellipse cx="110" cy="116" rx="38" ry="26" fill="url(#ginger)" stroke="#57351f" stroke-width="3.2"/>
    <ellipse cx="110" cy="120" rx="21" ry="15" fill="#fff3e2"/>

    <!-- 耳机头梁（位于头顶后方） -->
    <path d="M66 72 C66 22, 154 22, 154 72" fill="none" stroke="#2c9b6f" stroke-width="8" stroke-linecap="round"/>

    <!-- 尖耳朵 -->
    <path d="M78 58 L69 29 L98 46 Z" fill="url(#ginger)" stroke="#57351f" stroke-width="3.2" stroke-linejoin="round"/>
    <path d="M80 51 L75 37 L91 47 Z" fill="#f79c9c" opacity="0.72"/>
    <path d="M142 58 L151 29 L122 46 Z" fill="url(#ginger)" stroke="#57351f" stroke-width="3.2" stroke-linejoin="round"/>
    <path d="M140 51 L145 37 L129 47 Z" fill="#f79c9c" opacity="0.72"/>

    <!-- 圆脸 -->
    <ellipse cx="110" cy="74" rx="42" ry="34" fill="url(#ginger)" stroke="#57351f" stroke-width="3.2"/>
    <ellipse cx="110" cy="88" rx="20" ry="12" fill="#fff4dc" opacity="0.88"/>

    <!-- 橘猫额头三道杠 -->
    <path d="M101 44 L101 53 M110 42 L110 54 M119 44 L119 53" stroke="#d98236" stroke-width="3.2" stroke-linecap="round"/>

    <!-- 腮红 -->
    <ellipse cx="82" cy="83" rx="6.2" ry="3.6" fill="#f79c9c" opacity="0.7"/>
    <ellipse cx="138" cy="83" rx="6.2" ry="3.6" fill="#f79c9c" opacity="0.7"/>

    <!-- 亮晶晶大眼睛 -->
    <circle cx="94" cy="74" r="5.3" fill="#57351f"/>
    <circle cx="92.3" cy="71.8" r="2" fill="#ffffff"/>
    <circle cx="126" cy="74" r="5.3" fill="#57351f"/>
    <circle cx="124.3" cy="71.8" r="2" fill="#ffffff"/>

    <!-- 胡须 -->
    <path d="M63 76 L76 78 M63 84 L76 83 M157 76 L144 78 M157 84 L144 83" stroke="#57351f" stroke-width="2.2" stroke-linecap="round" opacity="0.75"/>

    <!-- 小鼻子和微笑嘴 -->
    <polygon points="107,79 113,79 110,83.5" fill="#e57373"/>
    <path d="M103.5 84.5 Q110 90 116.5 84.5" fill="none" stroke="#57351f" stroke-width="2.6" stroke-linecap="round"/>

    <!-- 耳机耳罩 -->
    <rect x="59" y="63" width="14" height="26" rx="7" fill="#68dabc" stroke="#57351f" stroke-width="2.8"/>
    <rect x="147" y="63" width="14" height="26" rx="7" fill="#68dabc" stroke="#57351f" stroke-width="2.8"/>
  </g>
</svg>
</body>
</html>
"""


def main() -> int:
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="msedge", headless=True)
        except Exception:
            browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 256, "height": 256}, device_scale_factor=2)
        page.set_content(ICON_HTML)
        page.screenshot(path=str(TMP_PNG), omit_background=True)
        browser.close()

    img512 = Image.open(TMP_PNG).convert("RGBA")
    img128 = img512.resize((128, 128), Image.Resampling.LANCZOS)
    img128.save(WEB_ICON, format="PNG")
    img512.save(
        ICO_PATH,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    TMP_PNG.unlink(missing_ok=True)

    # 通知 Windows Explorer 刷新图标缓存
    try:
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0x0000, None, None)
    except Exception:
        pass

    print(f"Generated: {WEB_ICON} and {ICO_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
