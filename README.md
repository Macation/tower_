# tower_ 地面端预览

`ground/` 是 LQ3 三路相机的地面端接收与预览程序。显示可见光、红外、紫外三路画面；第四格以红外框中心裁取可见光局部，粗叠加红外和紫外画面。紫色虚线框对应紫外完整画幅，整幅画面的亮像素参与叠加；紫外位置、大小与亮度阈值可独立调节。设备画面自带的白框和文字也会显现。它尚未完成空间标定和时间配帧，不能用于精确定位或判定放电。

## 运行

1. 安装 Python 3.10 或更新版本。克隆仓库后，原始 InsPLAD 检测器已位于 `ground/models/insplad/`。第一格显示其部件候选框。Windows 启动脚本会在缺少依赖时安装 `ground/requirements.txt` 中的 Python 包，首次运行需要联网。
2. 将连接 LQ3 的网卡配置为与 Jetson `192.168.1.202/24` 同网段且未被占用的地址。
3. Windows 在 `ground/` 双击 `start_ground.bat`，访问 `http://127.0.0.1:8091`。

小新电脑首次下载可运行 `git clone https://github.com/Macation/tower_.git`，以后在仓库目录运行 `git pull`。需要能访问 Jetson 的 LQ3 地址 `192.168.1.202`。原始模型仅供非商业研究联调，来源和许可见 [模型说明](ground/models/insplad/MODEL-NOTICE.md)。

运行 `python ground_preview.py --check` 可检查三路天空端画面。详见 [ground/README.txt](ground/README.txt) 和 [ground/lq3-transmission.md](ground/lq3-transmission.md)。

每个预览网页会单独向天空端取流，请只保留一个观看窗口。天空端代码和相机账号不在此仓库中。
