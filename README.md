# SwiftBar CCF 截稿倒计时

在 macOS 菜单栏查看 CCF 会议的摘要和投稿截止时间。插件自动读取会议 YAML，可按领域和 CCF 级别关注会议。

## 安装

安装 SwiftBar 并在设置中选好插件目录。安装脚本需要 Python 3.11 或更新版本，会在插件目录中创建独立的 Python 环境。[SwiftBar](https://github.com/swiftbar/SwiftBar)

~~~sh
git clone https://github.com/No1res/swiftbar-ccfddl.git
cd swiftbar-ccfddl
./install.sh
~~~

也可通过 `./install.sh "/path/to/SwiftBar Plugins"` 指定插件目录，或用 `PYTHON3=/path/to/python3 ./install.sh` 指定 Python。

## 使用

- 点菜单栏倒计时，进入 **选择关注会议 → 领域 → CCF A / B / C / 未评级 → 会议**。点会议名称可以关注或取消。已有关注时，菜单栏优先显示其中最近的截稿。
- 每组优先显示还有截稿的会议，并在会议名后显示最近一项摘要或投稿的剩余天数与小时。「已截稿」的条目显示为灰色，并禁用点选。
- 摘要截止、投稿截止和不同轮次分别显示。展开一项可查看本机时间、原始时区、备注和会议官网。
- 倒计时每分钟刷新，会议数据每 6 小时同步。可以点「立即同步」提前更新。暂时无法连接时会继续显示上次成功同步的数据。

关注名单保存在 SwiftBar 插件目录的 `.ccfddl/watchlist.txt`。重新运行安装脚本可升级插件，检测到旧版 `ccfddl.1h.py` 时会将其备份到隐藏的 `.ccfddl` 目录。

## 来源与许可证

会议数据来自 [CCF-Deadlines](https://github.com/ccfddl/ccf-deadlines)。插件基于 Super Lee 的 [swiftbar-ccfddl](https://github.com/superpung/swiftbar-ccfddl) 修改，依照 [MIT 许可证](LICENSE) 分发。
