#!/usr/bin/env python3
"""
视频转 WebP 转换工具
支持视频裁剪、批量转换、多种参数配置
使用 ffmpeg 提取帧 + Pillow 生成 WebP 动图
"""

import os
import sys
import subprocess
import argparse
import tempfile
import shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from PIL import Image


class VideoToWebPConverter:
    """视频转 WebP 转换器"""

    def __init__(self, quality=80, fps=15, width=None, start_time=None, duration=None,
                 loop=0, verbose=False):
        """
        初始化转换器

        Args:
            quality: 输出质量 (1-100)
            fps: 输出帧率
            width: 输出宽度（高度按比例自动计算）
            start_time: 起始时间 (格式: HH:MM:SS 或 秒数)
            duration: 持续时间 (秒数)
            loop: 循环次数 (0 = 无限循环)
            verbose: 是否显示详细输出
        """
        self.quality = quality
        self.fps = fps
        self.width = width
        self.start_time = start_time
        self.duration = duration
        self.loop = loop
        self.verbose = verbose

    def get_video_info(self, video_path):
        """获取视频信息"""
        cmd = [
            'ffprobe', '-v', 'quiet', '-print_format', 'json',
            '-show_format', '-show_streams', video_path
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            import json
            info = json.loads(result.stdout)
            video_stream = next((s for s in info.get('streams', []) if s.get('codec_type') == 'video'), None)
            return {
                'duration': float(info.get('format', {}).get('duration', 0)),
                'width': int(video_stream.get('width', 0)) if video_stream else 0,
                'height': int(video_stream.get('height', 0)) if video_stream else 0,
                'fps': self._parse_fps(video_stream.get('r_frame_rate', '30/1')) if video_stream else 15
            }
        except Exception as e:
            if self.verbose:
                print(f"获取视频信息失败: {e}")
            return None

    def _parse_fps(self, fps_str):
        """解析帧率字符串"""
        try:
            if '/' in fps_str:
                num, den = fps_str.split('/')
                return round(int(num) / int(den), 2)
            return float(fps_str)
        except:
            return 15

    def _extract_frames(self, input_path):
        """
        使用 ffmpeg 提取视频帧到临时目录

        Args:
            input_path: 输入视频路径

        Returns:
            str: 临时目录路径，包含提取的帧
        """
        temp_dir = tempfile.mkdtemp(prefix='video_frames_')

        cmd = ['ffmpeg', '-y']

        if self.start_time:
            cmd.extend(['-ss', str(self.start_time)])

        cmd.extend(['-i', input_path])

        if self.duration:
            cmd.extend(['-t', str(self.duration)])

        vf_filters = []
        if self.width:
            vf_filters.append(f'scale={self.width}:-1:flags=lanczos')
        vf_filters.append(f'fps={self.fps}')

        cmd.extend(['-vf', ','.join(vf_filters)])
        cmd.extend(['-f', 'image2'])
        cmd.extend([os.path.join(temp_dir, 'frame_%04d.png')])

        if self.verbose:
            print(f"提取帧命令: {' '.join(cmd)}")

        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            if self.verbose:
                print(f"ffmpeg 提取帧失败:\n{result.stderr}")
            shutil.rmtree(temp_dir, ignore_errors=True)
            return None

        frame_files = sorted([f for f in os.listdir(temp_dir) if f.endswith('.png')])

        if not frame_files:
            if self.verbose:
                print("没有提取到任何帧")
            shutil.rmtree(temp_dir, ignore_errors=True)
            return None

        return temp_dir

    def _create_webp_animation(self, frames_dir, output_path):
        """
        使用 Pillow 创建 WebP 动图

        Args:
            frames_dir: 包含帧的目录
            output_path: 输出 WebP 路径

        Returns:
            bool: 是否成功
        """
        try:
            frame_files = sorted([f for f in os.listdir(frames_dir) if f.endswith('.png')])

            if not frame_files:
                return False

            frames = []
            for frame_file in frame_files:
                frame_path = os.path.join(frames_dir, frame_file)
                img = Image.open(frame_path).convert('RGBA')
                frames.append(img)

            if not frames:
                return False

            duration_ms = int(1000 / self.fps)

            frames[0].save(
                output_path,
                save_all=True,
                append_images=frames[1:],
                duration=duration_ms,
                loop=self.loop,
                quality=self.quality,
                optimize=True
            )

            return True

        except Exception as e:
            if self.verbose:
                print(f"创建 WebP 动图失败: {e}")
            return False

    def convert_single(self, input_path, output_path):
        """
        转换单个视频文件为 WebP

        Args:
            input_path: 输入视频路径
            output_path: 输出 WebP 路径

        Returns:
            bool: 转换是否成功
        """
        if not os.path.exists(input_path):
            print(f"❌ 文件不存在: {input_path}")
            return False

        input_path = os.path.abspath(input_path)
        output_path = os.path.abspath(output_path)

        os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)

        if self.verbose:
            print(f"开始转换: {input_path}")

        frames_dir = self._extract_frames(input_path)

        if frames_dir is None:
            print(f"❌ 提取帧失败: {input_path}")
            return False

        try:
            success = self._create_webp_animation(frames_dir, output_path)

            if not success:
                print(f"❌ 创建 WebP 失败: {input_path}")
                return False

            input_size = os.path.getsize(input_path) / 1024
            output_size = os.path.getsize(output_path) / 1024
            ratio = (1 - output_size / input_size) * 100 if input_size > 0 else 0

            print(f"✅ 成功: {os.path.basename(input_path)} -> {os.path.basename(output_path)}")
            print(f"   体积变化: {input_size:.1f} KB -> {output_size:.1f} KB (压缩 {ratio:.1f}%)")

            return True

        finally:
            shutil.rmtree(frames_dir, ignore_errors=True)

    def convert_batch(self, input_pattern, output_dir, max_workers=4):
        """
        批量转换

        Args:
            input_pattern: 输入文件模式 (支持通配符或文件夹路径)
            output_dir: 输出目录
            max_workers: 最大并行任务数
        """
        input_files = []

        if os.path.isdir(input_pattern):
            for ext in ['mp4', 'avi', 'mov', 'mkv', 'gif', 'webm', 'flv']:
                input_files.extend(Path(input_pattern).glob(f'*.{ext}'))
                input_files.extend(Path(input_pattern).glob(f'*.{ext.upper()}'))
        elif '*' in input_pattern:
            input_files = list(Path('.').glob(input_pattern))
        else:
            input_files = [Path(input_pattern)]

        input_files = [f for f in input_files if f.is_file()]

        if not input_files:
            print("❌ 没有找到匹配的文件")
            return

        os.makedirs(output_dir, exist_ok=True)

        print(f"找到 {len(input_files)} 个文件待转换\n")

        results = {'success': 0, 'failed': 0}

        def convert_task(input_file):
            output_name = input_file.stem + '.webp'
            output_path = os.path.join(output_dir, output_name)
            success = self.convert_single(str(input_file), output_path)
            return input_file.name, success

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(convert_task, f): f for f in input_files}

            for future in as_completed(futures):
                name, success = future.result()
                if success:
                    results['success'] += 1
                else:
                    results['failed'] += 1

        print(f"\n{'='*40}")
        print(f"批量转换完成: 成功 {results['success']}, 失败 {results['failed']}")


class WebPToMP4Converter:
    """WebP 转 MP4 转换器"""

    def __init__(self, fps=15, width=None, crf=23, preset='medium', verbose=False):
        """
        初始化转换器

        Args:
            fps: 输出帧率
            width: 输出宽度（高度按比例自动计算）
            crf: 视频质量 (0-51, 越低质量越好, 默认 23)
            preset: 编码速度 (ultrafast, fast, medium, slow, veryslow)
            verbose: 是否显示详细输出
        """
        self.fps = fps
        self.width = width
        self.crf = crf
        self.preset = preset
        self.verbose = verbose

    def _extract_webp_frames(self, input_path):
        """
        使用 Pillow 提取 WebP 帧到临时目录

        Args:
            input_path: 输入 WebP 路径

        Returns:
            str: 临时目录路径，包含提取的帧
            float: 每帧持续时间（毫秒）
        """
        temp_dir = tempfile.mkdtemp(prefix='webp_frames_')

        try:
            img = Image.open(input_path)
            if not hasattr(img, 'n_frames'):
                img.close()
                return None, 0

            n_frames = img.n_frames
            if n_frames <= 1:
                img.close()
                return None, 0

            durations = []
            if hasattr(img, 'info') and 'duration' in img.info:
                base_duration = img.info['duration']
            else:
                base_duration = int(1000 / self.fps)

            for i in range(n_frames):
                img.seek(i)
                frame = img.copy().convert('RGBA')
                frame.save(os.path.join(temp_dir, f'frame_{i:06d}.png'), 'PNG')
                durations.append(base_duration)

            img.close()
            return temp_dir, base_duration

        except Exception as e:
            if self.verbose:
                print(f"提取 WebP 帧失败: {e}")
            shutil.rmtree(temp_dir, ignore_errors=True)
            return None, 0

    def get_webp_info(self, webp_path):
        """获取 WebP 动图信息"""
        try:
            img = Image.open(webp_path)
            info = {
                'frames': getattr(img, 'n_frames', 1),
                'width': img.width,
                'height': img.height,
            }
            if hasattr(img, 'info') and 'duration' in img.info:
                info['duration_ms'] = img.info['duration']
            else:
                info['duration_ms'] = int(1000 / self.fps)
            img.close()
            return info
        except Exception as e:
            if self.verbose:
                print(f"获取 WebP 信息失败: {e}")
            return None

    def convert_single(self, input_path, output_path):
        """
        转换单个 WebP 文件为 MP4

        Args:
            input_path: 输入 WebP 路径
            output_path: 输出 MP4 路径

        Returns:
            bool: 转换是否成功
        """
        if not os.path.exists(input_path):
            print(f"❌ 文件不存在: {input_path}")
            return False

        input_path = os.path.abspath(input_path)
        output_path = os.path.abspath(output_path)

        os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)

        if self.verbose:
            print(f"开始转换: {input_path}")

        frames_dir, _ = self._extract_webp_frames(input_path)

        if frames_dir is None:
            print(f"❌ 提取 WebP 帧失败: {input_path}")
            return False

        try:
            frame_files = sorted([f for f in os.listdir(frames_dir) if f.endswith('.png')])

            if not frame_files:
                print(f"❌ 没有提取到帧: {input_path}")
                return False

            first_frame = Image.open(os.path.join(frames_dir, frame_files[0])).convert('RGBA')
            orig_w, orig_h = first_frame.width, first_frame.height
            first_frame.close()

            vf_filters = []
            if self.width:
                vf_filters.append(f'scale={self.width}:-1:flags=lanczos')
            else:
                vf_filters.append(f'scale={orig_w}:{orig_h}')

            cmd = [
                'ffmpeg', '-y',
                '-framerate', str(self.fps),
                '-i', os.path.join(frames_dir, 'frame_%06d.png'),
            ]

            if vf_filters:
                cmd.extend(['-vf', ','.join(vf_filters)])

            cmd.extend([
                '-c:v', 'libx264',
                '-preset', self.preset,
                '-crf', str(self.crf),
                '-pix_fmt', 'yuva420p',
                '-movflags', '+faststart',
                output_path
            ])

            if self.verbose:
                print(f"编码命令: {' '.join(cmd)}")

            result = subprocess.run(cmd, capture_output=True, text=True)

            if result.returncode != 0:
                print(f"❌ ffmpeg 编码失败:")
                if result.stderr:
                    for line in result.stderr.strip().split('\n')[-5:]:
                        print(f"   {line}")
                return False

            input_size = os.path.getsize(input_path) / 1024
            output_size = os.path.getsize(output_path) / 1024
            ratio = (1 - output_size / input_size) * 100 if input_size > 0 else 0

            print(f"✅ 成功: {os.path.basename(input_path)} -> {os.path.basename(output_path)}")
            print(f"   体积变化: {input_size:.1f} KB -> {output_size:.1f} KB ({ratio:+.1f}%)")

            return True

        finally:
            shutil.rmtree(frames_dir, ignore_errors=True)

    def convert_batch(self, input_pattern, output_dir, max_workers=4):
        """
        批量转换

        Args:
            input_pattern: 输入文件模式 (支持通配符或文件夹路径)
            output_dir: 输出目录
            max_workers: 最大并行任务数
        """
        input_files = []

        if os.path.isdir(input_pattern):
            input_files.extend(Path(input_pattern).glob('*.webp'))
            input_files.extend(Path(input_pattern).glob('*.WEBP'))
        elif '*' in input_pattern:
            input_files = list(Path('.').glob(input_pattern))
        else:
            input_files = [Path(input_pattern)]

        input_files = [f for f in input_files if f.is_file()]

        if not input_files:
            print("❌ 没有找到匹配的 WebP 文件")
            return

        os.makedirs(output_dir, exist_ok=True)

        print(f"找到 {len(input_files)} 个 WebP 文件待转换\n")

        results = {'success': 0, 'failed': 0}

        def convert_task(input_file):
            output_name = input_file.stem + '.mp4'
            output_path = os.path.join(output_dir, output_name)
            success = self.convert_single(str(input_file), output_path)
            return input_file.name, success

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(convert_task, f): f for f in input_files}

            for future in as_completed(futures):
                name, success = future.result()
                if success:
                    results['success'] += 1
                else:
                    results['failed'] += 1

        print(f"\n{'='*40}")
        print(f"批量转换完成: 成功 {results['success']}, 失败 {results['failed']}")


def main():
    parser = argparse.ArgumentParser(
        description='视频/WebP 转换工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
转换方向:
  默认模式 (视频 -> WebP):
    %(prog)s input.mp4 -o output.webp                    # 基本转换
    %(prog)s input.mp4 -o output.webp -q 90 --fps 20      # 高质量
    %(prog)s input.mp4 -o clip.webp -ss 5 -t 3             # 裁剪片段
    %(prog)s input.mp4 -o thumb.webp -w 480               # 缩放宽度
    %(prog)s ./videos/ -o ./output/                       # 批量转换

  逆向模式 (WebP -> MP4):
    %(prog)s input.webp -o output.mp4 --reverse           # 基本转换
    %(prog)s input.webp -o output.mp4 --reverse --fps 30  # 高帧率
    %(prog)s input.webp -o output.mp4 --reverse -w 1280   # 缩放宽度
    %(prog)s ./webp_files/ -o ./output/ --reverse          # 批量转换
        """
    )

    parser.add_argument('input', help='输入视频文件或 WebP 文件（或文件夹）')
    parser.add_argument('-o', '--output', help='输出文件或目录')
    parser.add_argument('-q', '--quality', type=int, default=80,
                        help='WebP 输出质量 1-100 (默认: 80)')
    parser.add_argument('--fps', type=int, default=15,
                        help='输出帧率 (默认: 15)')
    parser.add_argument('-w', '--width', type=int,
                        help='输出宽度，高度按比例自动计算')
    parser.add_argument('-ss', '--start', help='起始时间 (秒或 HH:MM:SS)')
    parser.add_argument('-t', '--duration', type=float,
                        help='持续时间 (秒)')
    parser.add_argument('--loop', type=int, default=0,
                        help='WebP 循环次数，0=无限 (默认: 0)')
    parser.add_argument('-j', '--jobs', type=int, default=4,
                        help='批量转换并行任务数 (默认: 4)')
    parser.add_argument('-v', '--verbose', action='store_true',
                        help='显示详细输出')
    parser.add_argument('--reverse', action='store_true',
                        help='逆向模式: WebP 转 MP4')
    parser.add_argument('--crf', type=int, default=23,
                        help='MP4 编码质量 (CRF 0-51, 越低越好, 默认: 23)')
    parser.add_argument('--preset', default='medium',
                        help='MP4 编码速度: ultrafast/fast/medium/slow (默认: medium)')

    args = parser.parse_args()

    if args.reverse:
        converter = WebPToMP4Converter(
            fps=args.fps,
            width=args.width,
            crf=args.crf,
            preset=args.preset,
            verbose=args.verbose
        )

        input_path = args.input
        output_path = args.output

        is_batch = os.path.isdir(input_path) or '*' in input_path

        if is_batch:
            output_dir = output_path if output_path else './mp4_output'
            converter.convert_batch(input_path, output_dir, args.jobs)
        else:
            if not output_path:
                base_name = os.path.splitext(os.path.basename(input_path))[0]
                output_path = f"{base_name}.mp4"
            converter.convert_single(input_path, output_path)
    else:
        converter = VideoToWebPConverter(
            quality=args.quality,
            fps=args.fps,
            width=args.width,
            start_time=args.start,
            duration=args.duration,
            loop=args.loop,
            verbose=args.verbose
        )

        input_path = args.input
        output_path = args.output

        is_batch = os.path.isdir(input_path) or '*' in input_path

        if is_batch:
            output_dir = output_path if output_path else './webp_output'
            converter.convert_batch(input_path, output_dir, args.jobs)
        else:
            if not output_path:
                base_name = os.path.splitext(os.path.basename(input_path))[0]
                output_path = f"{base_name}.webp"
            converter.convert_single(input_path, output_path)


if __name__ == '__main__':
    main()
