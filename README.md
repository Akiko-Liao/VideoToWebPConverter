# 视频转 WebP 转换工具

基于 ffmpeg 的视频转 WebP 转换工具，提供命令行、Web 界面两种使用方式，支持视频裁剪、缩放、批量转换和参数配置。

## 功能特点

- **多种使用方式**：命令行工具 + Web 界面
- **支持多种格式**：MP4, AVI, MOV, MKV, GIF, WebM 等
- **视频裁剪**：指定起始时间和时长
- **批量转换**：支持文件夹批量处理
- **丰富参数**：自定义输出质量、帧率、尺寸、循环次数

## 安装依赖

```bash
# 安装 ffmpeg
brew install ffmpeg

# 确保 Python 版本 >= 3.6
python3 --version
```

## 使用方法

### Web 界面（推荐）

```bash
# 启动服务
python3 web_app.py

# 或双击启动服务.command
```

然后在浏览器打开 http://localhost:5001

**Web 界面功能**：
- 拖拽或点击上传视频文件
- 实时预览文件信息
- 可视化配置：质量、帧率、尺寸、循环
- 动态进度条显示转换进度
- 转换完成后直接下载

### 命令行工具

```bash
# 单文件转换
python3 video_to_webp.py input.mp4 -o output.webp

# 批量转换文件夹
python3 video_to_webp.py ./videos/ -o ./output/
```

### 参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `-q, --quality` | 输出质量 (1-100) | 80 |
| `--fps` | 输出帧率 | 15 |
| `-w, --width` | 输出宽度（高度自动计算） | 原尺寸 |
| `-ss` | 起始时间（秒或 HH:MM:SS） | - |
| `-t, --duration` | 持续时间（秒） | - |
| `--loop` | 循环次数（0=无限） | 0 |
| `-j, --jobs` | 批量转换并行任务数 | 4 |
| `-v, --verbose` | 显示详细输出 | - |

### 示例

```bash
# 高质量转换
python3 video_to_webp.py input.mp4 -o output.webp -q 90 --fps 20

# 裁剪视频片段 (从第5秒开始，持续3秒)
python3 video_to_webp.py input.mp4 -o clip.webp -ss 5 -t 3

# 缩放宽度到 480px
python3 video_to_webp.py input.mp4 -o thumb.webp -w 480

# 批量转换整个文件夹
python3 video_to_webp.py ./raw_videos/ -o ./webp_output/

# 显示详细日志
python3 video_to_webp.py input.mp4 -v
```

## 项目结构

```
VideotoWebp/
├── web_app.py              # Web 界面主程序
├── video_to_webp.py        # 命令行核心转换模块
├── video_to_webp_gui.py    # GUI 桌面版本
├── templates/
│   └── index.html          # Web 界面前端页面
├── output/                  # 输出目录
├── temp_input/              # 临时上传目录
└── 启动服务.command          # macOS 快速启动脚本
```

## 注意事项

1. WebP 动图在 Safari 16+ 和 Chrome 完全支持
2. 建议帧率设置在 10-20 之间，过高会增加文件体积
3. 质量 70-85 是文件大小和画质的最佳平衡点
4. 批量转换时建议使用 `-j` 参数控制并行数
