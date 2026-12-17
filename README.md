# 量力 (Liangli)

**一个防过载的本地个人待办工作台**——用每日精力预算替代无限堆积的待办清单，内置课表耗电折算与一键翘课释放、7 态动态小猫状态机、Windows 桌面置顶浮窗与右下角系统托盘，以及人机双向实时同步 CLI。

> 纯本地 JSON 原子持久化，零云端强制登录；Web 工作台本体零第三方依赖（仅 Python 标准库）。

---

## 界面预览

### 奶油暖阳主题 · 主工作台
![量力 奶油暖阳主题](docs/preview-warm.png)

### 深夜专注主题 · 主工作台
![量力 深夜专注主题](docs/preview-dark.png)

### 桌面置顶待办浮窗（支持最小化收进右下角托盘）
![量力 桌面置顶待办浮窗](docs/preview-widget.png)

---

## 核心特性

1. **每日精力带宽硬上限 + 满载熔断**
   - 预设「轻装日 4.5h / 常规日 5.5h / 冲刺日 6.5h」全天精力预算（也可 `±30m` 微调）。
   - 排满即触发熔断提示，新增普通待办自动引导存入右侧「待办蓄水池」或挪位替换，防止今天塞爆。
   - **急事红牌插队通道**：只有突发急事才允许突破上限并置顶亮红灯。

2. **真实联动课表：精力折算 + 一键翘课释放**
   - 按日期自动计算学期第 N 周与当日课表，支持「玩手机为主 30%」「半听半摸 50%」「认真硬啃 80%」三档耗电折算（支持全局切换与单课独立微调）。
   - 每节课卡片自带 **「翘课 · 释放」** 开关，勾选后立刻把释放出来的折算时间并入今日可用任务带宽，随时可恢复。

3. **7 态动态小猫状态机**
   - 随当前剩余负载与急事自动切换 7 种状态：躺平晒太阳猫 → 戴耳机开干猫 → 认真冒小汗猫 → 叼咖啡黑眼圈猫 → 摊成猫饼拒接猫 / 红灯炸毛救火猫 → 墨镜收工大佬猫。
   - 每次打勾完成即时撒花回血。

4. **Windows 桌面置顶浮窗 + 系统托盘（WebView2）**
   - 主工作台顶栏点击 **「桌面浮窗」** 弹出无边框圆角悬浮小窗（基于 Windows 原生 WebView2），支持按住顶栏 125Hz 丝滑拖动、3 档透明度、置顶开关、直接打勾与回车快记 `30m` 待办。
   - 点击浮窗右上角 **`—`** 或 **`✕`** 会彻底隐藏到 Windows 右下角任务栏小箭头里的**托盘小猫图标**（不占主任务栏）；左键点小猫随时唤出/收起，右键带快捷菜单（显隐、打开完整工作台、置顶开关、彻底退出）。

5. **人机双向实时同步（Web + CLI）**
   - 唯一数据真相源为本地 `data/liangli_state.json`，网页端每 `2s` 自动同步；外部脚本或 AI Agent 可通过 `tools/liangli_cli.py` 直接查询或替你打勾完成。

---

## 快速开始

### 1. 启动本地 Web 工作台（全平台 · 零第三方依赖）

```bash
git clone https://github.com/Benson9167/Liangli.git
cd Liangli
python -X utf8 server.py --host 127.0.0.1 --port 18765
```

浏览器打开 `http://127.0.0.1:18765` 即可使用（首次启动会自动生成干净的 `data/liangli_state.json`，可在其中自定义自己的课表与开学日期）。

### 2. 启用 Windows 桌面置顶浮窗 & 桌面快捷方式（可选）

```powershell
pip install -r requirements.txt
```

- **生成桌面快捷方式**：右键以 PowerShell 运行 `create_shortcut.ps1`（或执行 `powershell -ExecutionPolicy Bypass -File .\create_shortcut.ps1`），会在桌面生成带小猫图标的 `量力` 快捷方式，双击即无黑框以 Edge 独立应用窗口启动。
- **直接拉起浮窗**：可在主工作台顶栏点「桌面浮窗」，或运行：
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\launch_liangli.ps1 -Mode widget
  ```

---

## AI / 命令行双向同步（`tools/liangli_cli.py`）

```bash
# 查看今日带宽、课表与待办状态
python -X utf8 tools/liangli_cli.py status

# 替用户打勾完成某项任务（网页与浮窗 2 秒内同步撒花回血）
python -X utf8 tools/liangli_cli.py done "关键词" --actor ai

# 新增普通待办（若今日满载则自动存入蓄水池）
python -X utf8 tools/liangli_cli.py add "完成实验报告" --min 45 --cat 学习复习 --pool today --auto-backlog --actor ai

# 急事红牌插队
python -X utf8 tools/liangli_cli.py add "紧急修复线上问题" --min 30 --cat 个人项目 --urgent --actor ai

# 翘课 / 恢复上课
python -X utf8 tools/liangli_cli.py skip "心理" --actor user
python -X utf8 tools/liangli_cli.py attend "心理" --actor user
```

---

## 目录结构

```text
Liangli/
├── core.py                 # 核心规则引擎、课表折算、7态小猫状态机与原子 JSON 存储
├── server.py               # 零依赖本地 HTTP 服务与 REST API
├── float_widget.py         # Windows WebView2 置顶浮窗与右下角系统托盘
├── launch_liangli.ps1      # 独立应用窗口 / 浮窗启动脚本
├── start_liangli.vbs       # Windows 无黑框静默启动入口
├── create_shortcut.ps1     # 一键生成桌面小猫快捷方式
├── liangli.ico             # 多尺寸戴耳机小橘猫图标
├── requirements.txt        # 桌面浮窗可选依赖
├── tools/
│   ├── liangli_cli.py      # 命令行 / AI 双向同步工具
│   └── build_cat_icon.py   # 小猫图标矢量渲染脚本
├── web/
│   ├── index.html / styles.css / app.js     # 双主题主工作台前端
│   ├── widget.html / widget.css / widget.js # 桌面浮窗前端
│   ├── cat.js                               # 7 态动态 SVG 小猫与分层山景
│   └── cat-icon.png                         # 小猫高清图标
└── docs/                   # README 预览截图
```

---

## 开源协议

本项目基于 [MIT License](LICENSE) 开源。
