# Clash Traffic Monitor

macOS 本地 Clash 流量看板。按应用和域名统计上传与下载，查看代理流量趋势并对照自定义分流预期。只读访问 Mihomo，页面无需外部资源。

## 安装
需要 macOS、Python 3.10+、已运行的 Clash Verge Rev。使用有 PyYAML 的 Python 环境，或在项目目录运行

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
./scripts/install.sh
```

打开 http://127.0.0.1:8787 。首次采集建立基线，下一次开始显示流量。切换周期或线路，点击应用可展开域名。安装脚本会注册当前用户的 LaunchAgent，登录后自动采集。仅做前台试用时可改为运行 `python3 monitor.py`，不要同时运行两个实例。

## 配置与隐私
首次安装从 config.example.yaml 创建 config.yaml。修改项目中的 config.yaml 后，用同一 Python 环境重新执行安装脚本。脚本复制代码和配置到 ~/Library/Application Support/Clash Traffic Monitor/，保留该目录的 traffic.db。前台模式使用项目内数据库。

- monitor.interval 默认 10 秒，retention_days 默认 10 天，按滚动时间在采样时删除过期记录。休眠、离线及重启期间没有连续统计。
- clash.socket 默认发现 Verge 服务的 Unix socket。可指定绝对路径，或设置 api_url 为本机 HTTP 控制接口，secret 按需填写。控制端口与代理端口不同。
- server 仅监听 127.0.0.1，默认端口 8787。其他本机进程也可读取看板，请勿转发到公网。
- rules 按域名和子域名匹配，只提示差异。alerts.enabled 开启后看板提示当日代理总量及最近一分钟代理上传超限，阈值按 MiB 计算。
- 保存时间、线路、应用、域名和字节数，不保存请求内容。不要提交个人配置、密钥、数据库或包含真实访问记录的截图。

## 统计边界
每次读取 /connections，按连接 ID 计算增量。应用优先取内核上报的进程名，再用 lsof 匹配本地 TCP 源端口。短连接、计数器更新时差会造成误差。全局计数与已识别增量的正差计为未归因，不算入已识别代理。直连仅含 Clash 可见的 DIRECT，系统绕过连接不可见。统计不含套餐倍率及其他设备，不代表服务商账单。

## 停止与测试
运行 `./scripts/uninstall.sh` 停止并移除自启，保留本地数据及配置。运行 `python3 -m unittest discover -s tests` 检查增量与清理逻辑。可选 UI 冒烟测试需 Playwright、Chrome 和已有采样的默认端口服务，运行 `python3 tests/check_ui.py`。
