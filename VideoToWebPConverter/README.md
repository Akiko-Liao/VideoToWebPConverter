# 视频转 WebP 转换工具

基于 ffmpeg 的视频转 WebP 批量转换工具，支持视频裁剪、缩放、参数配置。

## 功能特点

- 支持 MP4, AVI, MOV, MKV, GIF, WebM 等格式
- 支持视频裁剪（指定起始时间和时长）
- 支持批量转换
- 支持自定义输出质量、帧率、尺寸
- 支持循环播放配置

## 安装依赖

```bash
# 安装 ffmpeg (已在项目初始化时安装)
brew install ffmpeg

# 确保 Python 版本 >= 3.6
python3 --version
```

## 使用方法

### 基本用法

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
├── video_to_webp.py    # 主程序
├── README.md           # 使用说明
├── sample/             # 视频素材目录
│   └── input/          # 输入视频
└── output/             # 输出 WebP
```

## 注意事项

1. WebP 动图在 Safari 16+ 和 Chrome 完全支持
2. 建议帧率设置在 10-20 之间，过高会增加文件体积
3. 质量 70-85 是文件大小和画质的最佳平衡点
4. 批量转换时建议使用 `-j` 参数控制并行数
