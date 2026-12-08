# InsPLAD 检测模型

`detector-640-int8.onnx` 来自 [ACloudCenter/yolo11s-insplad-powerline](https://huggingface.co/ACloudCenter/yolo11s-insplad-powerline)，版本 `e444141f5e91f26acc7ecc809b462bc32b2f1d17`。原模型标注为 [CC BY-NC 3.0](https://creativecommons.org/licenses/by-nc/3.0/)；仅用于非商业研究联调。当前文件为原项目提供的 640 像素 INT8 ONNX 检测器，SHA-256 与桌面原始副本一致。

仓库仅包含检测器，用于绘制部件候选框；不包含原分类器，也不输出故障结论。模型在室内画面出现过误报。
