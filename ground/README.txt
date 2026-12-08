LQ3 三路图像地面接收

LQ3 设备管理 IP：天空端 192.168.1.200，地面端 192.168.1.201。
Jetson 数据网口使用 192.168.1.202/24，地面电脑网卡设为 192.168.1.203/24。
主机地址需要确认未被其他设备占用，LQ3 数据网口须支持两端 IP 网络互通。
安装 Python 3.10 或更新版本。三路预览无需其他 Python 包。
第一格默认使用原始 InsPLAD 部件检测器画候选框，需要 onnxruntime、opencv-python、numpy 和 models/insplad/detector-640-int8.onnx。也可用 --detector-model 指定后训的 insulator_pilot_v2.pt（需 ultralytics 与 PyTorch）。识别只处理已有的可见光预览帧，不额外开持续取流；模型缺失或依赖未安装时预览仍可使用。室内测试曾将物体误识别为杆塔编号牌；识别结果仅供试验，不能直接判断设备故障。
Windows：双击 start_ground.bat。
Linux：python3 ground_preview.py --open-browser
页面：http://127.0.0.1:8091
检查：python ground_preview.py --check
也可直接浏览：http://192.168.1.202:8090

完整说明见 lq3-transmission.md。
第四格以红外框中心裁取可见光局部，粗叠加红外和紫外画面。紫色虚线框对应紫外完整画幅；整幅画面的亮像素参与叠加，黑底按阈值透明化。设备自带白框和文字也会显现，不能视为放电信号。可单独调整紫外位置、大小和亮度阈值。紫外镜头相对可见光右移约 41 mm，但目标距离未知，页面位置仅是手动初值。尚未完成空间标定与时间配帧，不能用于精确定位或判定放电。第一格仍显示完整画面。请只保留一个预览窗口，以免重复占用图传带宽。
