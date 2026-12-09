# SwiftBar CCF Deadlines · macOS Conference Deadline Tracker

SwiftBar CCF Deadlines is a macOS menu bar plugin for tracking computer science conference submission deadlines from CCF-Deadlines (CCFDDL). It shows countdowns for abstract and paper submissions and lets researchers follow conferences by research area and China Computer Federation (CCF) rank.

[简体中文](#中文说明)

## Features

- **Conference deadline countdowns.** See the next upcoming submission deadline in the macOS menu bar. Abstract deadlines, paper deadlines, and separate submission rounds have their own entries.
- **Watchlist by research area and CCF rank.** Browse fields such as artificial intelligence, computer networks, and software engineering, then choose CCF A, B, C, or unranked conferences. Upcoming entries show days and hours remaining. Closed submissions are grayed out.
- **Local time and original time zone.** Expand a deadline to see both, along with any round notes and the conference website. Time-zone conversion supports Anywhere on Earth (AoE) and US Pacific Time with daylight saving.
- **Automatic YAML sync.** Countdown displays refresh every minute, and conference data syncs every six hours. The plugin keeps the last successful snapshot available offline.

## Installation / 安装

Install SwiftBar, choose a plugin folder in its settings, and make sure Python 3.11 or later is available. The installer creates an isolated Python environment in the plugin folder. [SwiftBar](https://github.com/swiftbar/SwiftBar)

安装 SwiftBar 后，在设置中选好插件目录，并准备 Python 3.11 或更新版本。安装脚本会在插件目录内创建独立的 Python 环境。

~~~sh
git clone https://github.com/No1res/swiftbar-ccfddl.git
cd swiftbar-ccfddl
./install.sh
~~~

Pass the plugin folder to `./install.sh "/path/to/SwiftBar Plugins"`, or set `PYTHON3=/path/to/python3` before running the installer. Run `git pull` followed by `./install.sh` to update.

也可通过 `./install.sh "/path/to/SwiftBar Plugins"` 指定插件目录，或用 `PYTHON3=/path/to/python3 ./install.sh` 指定 Python。

## Using the SwiftBar menu

Open **选择关注会议** (Choose Conferences), select a research area and CCF rank, and click a conference to follow it. A checkmark indicates a followed conference. For example, **人工智能 → CCF A → ICML** opens the ICML entry.

**全部截稿** (All Deadlines) lists published upcoming deadlines when a watchlist is active. Open a conference website from its deadline entry to find the call for papers (CFP). Use **立即同步** (Sync Now) to refresh the conference data on demand.

## Conference data

The plugin reads the CCF-Deadlines project’s per-conference YAML files, including `abstract_deadline`, `deadline`, `timezone`, and `rank.ccf`. The upstream repository maintains conference dates and rankings. [CCF-Deadlines YAML](https://github.com/ccfddl/ccf-deadlines/tree/main/conference)

## 中文说明

这是一个 macOS 菜单栏 SwiftBar 插件，用于追踪 CCF 计算机学术会议的摘要和论文投稿截止时间。会议数据来自 CCF-Deadlines（CCFDDL），可以按研究领域和 CCF A/B/C 级别关注会议。

- 点菜单栏倒计时，进入 **选择关注会议 → 领域 → CCF A / B / C / 未评级 → 会议**。点会议名称切换关注。菜单栏优先显示关注会议中最近的截稿。
- 未截稿会议显示最近一项摘要或投稿截止的剩余天数和小时。「已截稿」显示为灰色并禁用点选。「截稿待公布」的会议可以提前关注。
- 展开截止项即可查看本机时间、原始时区、轮次备注和会议官网。点「立即同步」可提前更新会议数据。

关注名单保存在插件目录的 `.ccfddl/watchlist.txt`。升级时先运行 `git pull`，再重新运行安装脚本。安装脚本检测到旧版 `ccfddl.1h.py` 时，会将它备份到 `.ccfddl` 目录。

## License and credits / 来源与许可证

This plugin is based on Super Lee’s SwiftBar CCFDDL plugin and is distributed under the MIT License. [Original plugin](https://github.com/superpung/swiftbar-ccfddl) · [MIT License](LICENSE)
