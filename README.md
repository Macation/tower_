# tower_ 地面端预览

`ground/` 是 LQ3 三路相机的地面端接收与预览程序。显示可见光、红外、紫外三路画面；第四格以红外框中心裁取可见光局部，粗叠加红外和紫外画面。紫色虚线框对应紫外完整画幅，整幅画面的亮像素参与叠加；紫外位置、大小与亮度阈值可独立调节。设备画面自带的白框和文字也会显现。它尚未完成空间标定和时间配帧，不能用于精确定位或判定放电。

## 运行

1. 安装 Python 3.10 或更新版本。三路预览只使用 Python 标准库；第一格默认用原始 InsPLAD 检测器画部件候选框，另需 `onnxruntime`、`opencv-python`、`numpy`，并把原始 `detector-640-int8.onnx` 放到 `ground/models/insplad/`。模型文件不随公开仓库上传。可用 `--detector-model models/insulator_pilot_v2.pt` 选择后来训练的绝缘子试验模型，后者还需 `ultralytics` 与 PyTorch。
2. 将连接 LQ3 的网卡配置为与 Jetson `192.168.1.202/24` 同网段且未被占用的地址。
3. Windows 在 `ground/` 双击 `start_ground.bat`，访问 `http://127.0.0.1:8091`。

运行 `python ground_preview.py --check` 可检查三路天空端画面。详见 [ground/README.txt](ground/README.txt) 和 [ground/lq3-transmission.md](ground/lq3-transmission.md)。

每个预览网页会单独向天空端取流，请只保留一个观看窗口。天空端代码和相机账号不在此仓库中。
