LQ3 三路图像地面接收

LQ3 设备管理 IP：天空端 192.168.1.200，地面端 192.168.1.201。
Jetson 数据网口使用 192.168.1.202/24，地面电脑网卡设为 192.168.1.203/24。
主机地址需要确认未被其他设备占用，LQ3 数据网口须支持两端 IP 网络互通。
安装 Python 3.10 或更新版本，无需安装其他 Python 包。
Windows：双击 start_ground.bat。
Linux：python3 ground_preview.py --open-browser
页面：http://127.0.0.1:8091
检查：python ground_preview.py --check
也可直接浏览：http://192.168.1.202:8090

完整说明见 lq3-transmission.md。
第四格当前仅为待标定占位画面，尚未实现融合。请只保留一个预览窗口，以免重复占用图传带宽。
