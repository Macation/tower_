# 三路相机通过 LQ3 传到地面

数据路径：三路相机 → Jetson → LQ3 天空端网口 → 无线链路 → LQ3 地面端网口 → 地面电脑。

本方案通过 LQ3 的 IP 数据网络传输三路 JPEG 图像。需要设备的数据网口支持两端网络互通，不能仅连接 HDMI 图传口。软件使用 HTTP/TCP；地面建立连接后，天空端持续发送画面。当前实现实时显示和手动抓拍，不自动归档全程视频，不进行识别或硬件同步。地面第四格提供手动粗叠加预览，尚未完成标定和时间配帧。

## 地址和接线

| 设备 | IP | 说明 |
|---|---|---|
| LQ3 天空端 | 192.168.1.200 | 用户提供的管理 IP，保持不变 |
| LQ3 地面端 | 192.168.1.201 | 用户提供的管理 IP，保持不变 |
| Jetson | 192.168.1.202 | 为有线数据网口准备的地址 |
| 地面电脑 | 192.168.1.203 | 建议配置到连接 LQ3 的网卡 |

上述主机地址按掩码 `255.255.255.0` 配置，使用前确认与 LQ3 的实际网段、掩码一致且没有其他设备占用 `.202/.203`。`.200/.201` 属于图传设备，不能再次分配给 Jetson 或电脑。本程序访问的是 Jetson `.202:8090`。

- Jetson 板载有线口 `enP8p1s0` 接 LQ3 天空端的数据网口。
- 地面电脑网口接 LQ3 地面端的数据网口，配置 `.203/24`，不填写默认网关和 DNS。保留原有 Wi-Fi 上网连接。
- 可见光相机继续使用独立 USB 网卡和 `169.254.253.0/24` 网段；不要占用 LQ3 的板载网口。红外和紫外沿用 USB 连接。
- 如两台 LQ3 设备尚未配对，请按厂家说明完成配对与数据网口设置。软件不会更改图传设备固件或管理 IP。

Jetson 网络配置可用以下命令创建一次；如果已有 `lq3-air`，直接检查它，不重复创建：

```bash
nmcli connection add type ethernet ifname enP8p1s0 con-name lq3-air \
  ipv4.method manual ipv4.addresses 192.168.1.202/24 \
  ipv4.never-default yes ipv6.method disabled connection.autoconnect yes \
  connection.autoconnect-priority 100
nmcli connection up lq3-air
```

没有网线载波时，配置可以保存，但不能激活。网线接好后用 `ip -brief address show enP8p1s0` 确认地址，再从地面电脑测试 `.202:8090`。此配置不设置默认路由。

## 天空端运行

```bash
cd /home/jetson/tower_inspection
python3 web_preview.py --config lq3-preview.json
```

天空端帧率、预览宽度和 JPEG 质量由 Jetson 上的 lq3-preview.json 决定；此仓库不包含天空端配置。

或者安装并启动用户服务：

```bash
mkdir -p ~/.config/systemd/user
cp config/tower-lq3-preview.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user start tower-lq3-preview
systemctl --user status tower-lq3-preview --no-pager
journalctl --user -u tower-lq3-preview -n 30 --no-pager
```

与原来的 `tower-web-preview`、`tower-camera-preview` 服务及巡检采集程序共用相机锁和端口，请先停止正在占用的那个程序。上述命令启动服务，不启用开机自启。相机未连接时服务等待设备，接回后自动重试。账号继续从天空端 `data/web-preview.env` 读取，地面包不包含账号。

## 地面端运行

地面电脑安装 Python 3.10 或更新版本，进入此仓库的 `ground/` 目录。地面程序仅使用 Python 标准库，无需安装 OpenCV、模型或其他 Python 包。

Windows 双击 `start_ground.bat`，或在解压目录运行：

```powershell
python ground_preview.py --air http://192.168.1.202:8090 --open-browser
```

Linux 可用 `python3` 运行同一命令。浏览器访问 `http://127.0.0.1:8091`，查看可见光、红外、紫外三路和第四格融合占位画面。第四格尚未实现标定和融合。支持单路全屏、红外灰度／伪彩切换和抓拍下载。地面程序默认仅监听本机。

也可以不运行地面程序，直接在地面浏览器打开 `http://192.168.1.202:8090`。两种方式都需要 LQ3 的 IP 数据链路互通，地面程序不会绕过物理链路故障。

页面通过状态轮询检查天空端。断开后隐藏旧画面，恢复后自动重连；天空端在线但相机未接时，分别显示各路等待信息。网络故障检测受 HTTP 超时和轮询周期影响，不是瞬时检测。

## 验收与排查

地面电脑执行：

```powershell
Test-NetConnection 192.168.1.202 -Port 8090
python ground_preview.py --check
```

`--check` 从天空端查询状态并逐路接收一张 JPEG，仅三路都收到有效图像时返回退出码 0。测试失败时退出码为 1。接收成功的字节数会打印，但这不是持续传输带宽测试。

验收时确认三路画面均持续更新；断开 LQ3 数据链路后应显示中断，重连后恢复；单独拔掉一台相机时其他两路应继续显示。仅能访问 `.200/.201` 管理页面不能证明 Jetson 与地面电脑的应用数据已互通。检查主机 IP、网线、设备配对、数据网口模式和允许 TCP 8090 的防火墙规则，不要直接关闭防火墙。

软件验证使用本机 TCP 连接、实际天空端 HTTP 处理器和生成的测试图像，覆盖三路并发、后续帧更新、抓拍与伪彩、过期帧隐藏、天空端关闭与重新启动后的恢复。没有相机和 LQ3 连接时，不能据此声称三路实拍或无线实测通过。
