# 长期机部署(以 macOS 为例)

把 dashboard 常驻在一台一直开机的 Mac 上(如 `jayden-mini`),局域网 / Tailscale
内任意设备访问。数据不在 git 里,需从有数据的机器单独拷。

## 一、首次搬迁

```bash
# 1) 目标机:拉代码(用 sophia 账号登录后在家目录)
cd ~ && git clone https://github.com/Littlear-SH/Wheel-dashboard.git
cd Wheel-dashboard && git checkout claude/wheel-strategy-position-platform-hpoemw

# 2) 源机(有数据的 Mac):拷数据 + 配置过去
rsync -av backend/data/ sophia@jayden-mini:~/Wheel-dashboard/backend/data/
scp backend/.env sophia@jayden-mini:~/Wheel-dashboard/backend/.env

# 3) 目标机:建后端环境
cd ~/Wheel-dashboard/backend
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
```

## 二、常驻服务 + 定时任务(系统级 LaunchDaemon,需 sudo)

三个任务都装成**系统级 LaunchDaemon**(放启动盘 `/Library/LaunchDaemons`),
开机即启动、无需登录、崩溃自动重启。之所以不用用户级 LaunchAgent:当 home
目录在**外置盘**(如 `/Volumes/990Pro/Users`)时,`~/Library/LaunchAgents` 里的
plist 在新版 macOS 上会报 `Input/output error` 加载失败。装的时候会让你输一次
sudo 密码;任务以当前用户身份运行,能读外置盘上的 data/.env。

```bash
cd ~/Wheel-dashboard
./deploy/install-serve-daemon.sh            # 常驻服务 :8000(开机自启)
./deploy/install-refresh-cron.sh 6 0        # 每日刷新(工作日 06:00)
./deploy/install-weekly-sweep.sh            # 每周自动归集(周六 08:00)
```

访问:`http://jayden-mini:8000`(Tailscale 主机名)或 `http://localhost:8000`。
`.env` 设了 `WHEELDECK_ACCESS_TOKEN` 时,访问带 `?token=xxx`。
Flex 是 EOD 结算数据,工作日早上跑一次即可捕获前一结算日。日志见 `refresh.log`。

验证:
```bash
sudo launchctl list | grep wheeldeck        # 三个都应出现
```

## 更新代码后

```bash
cd ~/Wheel-dashboard && git pull
./deploy/install-serve-daemon.sh            # 重新构建前端 + 重载服务
```

## 排查

- 服务日志:`tail -f serve.log`
- 刷新日志:`tail -f refresh.log`
- 看服务是否在跑:`launchctl list | grep wheeldeck`
- 手动重启服务:`launchctl kickstart -k gui/$(id -u)/com.wheeldeck.serve`
