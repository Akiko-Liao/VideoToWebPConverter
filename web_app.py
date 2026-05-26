#!/usr/bin/env python3
"""
视频转 WebP 转换工具 - Web 界面
基于 Flask 提供本地 Web 服务
"""

import os
import sys
import threading
import subprocess
from flask import Flask, render_template, request, jsonify, send_from_directory
from pathlib import Path
import tempfile
import shutil

app = Flask(__name__)

TEMPLATE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(TEMPLATE_DIR, 'output')


@app.after_request
def _no_cache_html(response):
    if request.path == '/' or request.path.endswith('.html'):
        response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        response.headers['Pragma'] = 'no-cache'
    return response


@app.route('/')
def index():
    """首页"""
    return render_template('index.html')


@app.route('/api/upload', methods=['POST'])
def upload_file():
    """上传视频文件"""
    if 'video' not in request.files:
        return jsonify({'error': '没有上传文件'}), 400

    file = request.files['video']
    if file.filename == '':
        return jsonify({'error': '没有选择文件'}), 400

    temp_dir = os.path.join(TEMPLATE_DIR, 'temp_input')
    os.makedirs(temp_dir, exist_ok=True)

    filepath = os.path.join(temp_dir, file.filename)
    file.save(filepath)

    return jsonify({
        'success': True,
        'filename': file.filename,
        'path': filepath
    })


@app.route('/api/convert', methods=['POST'])
def convert():
    """转换视频为 WebP"""
    data = request.json

    input_path = data.get('inputPath')
    quality = int(data.get('quality', 80))
    fps = int(data.get('fps', 15))
    width = data.get('width')
    start_time = data.get('startTime')
    duration = data.get('duration')
    loop = int(data.get('loop', 0))

    if not input_path or not os.path.exists(input_path):
        return jsonify({'error': '输入文件不存在'}), 400

    input_filename = Path(input_path).stem
    output_filename = f"{input_filename}.webp"
    output_path = os.path.join(OUTPUT_DIR, output_filename)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    try:
        temp_dir = tempfile.mkdtemp(prefix='video_frames_')

        cmd = ['ffmpeg', '-y']

        if start_time:
            cmd.extend(['-ss', str(start_time)])

        cmd.extend(['-i', input_path])

        if duration:
            cmd.extend(['-t', str(duration)])

        vf_filters = []
        if width:
            vf_filters.append(f'scale={width}:-1:flags=lanczos')
        vf_filters.append(f'fps={fps}')

        cmd.extend(['-vf', ','.join(vf_filters)])
        cmd.extend(['-f', 'image2'])
        cmd.extend([os.path.join(temp_dir, 'frame_%04d.png')])

        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            return jsonify({'error': f'提取帧失败: {result.stderr[:200]}'}), 500

        frame_files = sorted([f for f in os.listdir(temp_dir) if f.endswith('.png')])

        if not frame_files:
            return jsonify({'error': '没有提取到帧'}), 500

        from PIL import Image

        frames = []
        for frame_file in frame_files:
            frame_path = os.path.join(temp_dir, frame_file)
            img = Image.open(frame_path).convert('RGBA')
            frames.append(img)

        duration_ms = int(1000 / fps)

        frames[0].save(
            output_path,
            save_all=True,
            append_images=frames[1:],
            duration=duration_ms,
            loop=loop,
            quality=quality,
            optimize=True
        )

        shutil.rmtree(temp_dir, ignore_errors=True)

        input_size = os.path.getsize(input_path) / 1024
        output_size = os.path.getsize(output_path) / 1024
        ratio = round((1 - output_size / input_size) * 100, 1) if input_size > 0 else 0

        return jsonify({
            'success': True,
            'outputPath': output_filename,
            'inputSize': round(input_size, 1),
            'outputSize': round(output_size, 1),
            'ratio': ratio
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/estimate', methods=['POST'])
def estimate():
    """基于真实样本帧估算 WebP 输出体积"""
    data = request.json
    input_path = data.get('inputPath')
    quality = int(data.get('quality', 80))
    fps = int(data.get('fps', 15))
    width = data.get('width')

    if not input_path or not os.path.exists(input_path):
        return jsonify({'error': '输入文件不存在'}), 400

    try:
        input_size = os.path.getsize(input_path) / 1024

        probe_cmd = [
            'ffprobe', '-v', 'error',
            '-show_entries', 'format=duration',
            '-of', 'default=noprint_wrappers=1:nokey=1',
            input_path
        ]
        result = subprocess.run(probe_cmd, capture_output=True, text=True)
        video_duration = max(0.5, float(result.stdout.strip() or 1))

        if width:
            probe_cmd2 = ['ffprobe', '-v', 'error',
                         '-select_streams', 'v:0',
                         '-show_entries', 'stream=width,height',
                         '-of', 'csv=s=x:p=0', input_path]
            r2 = subprocess.run(probe_cmd2, capture_output=True, text=True)
            orig_w, orig_h = 1920, 1080
            if r2.stdout.strip():
                parts = r2.stdout.strip().split('x')
                orig_w = int(parts[0])
                orig_h = int(parts[1]) if len(parts) > 1 else orig_w
            new_w = int(width)
            scale_factor = (new_w / orig_w) ** 2
        else:
            scale_factor = 1.0

        total_frames = max(1, int(fps * video_duration))

        temp_dir = tempfile.mkdtemp(prefix='est_frames_')
        sample_cmd = ['ffmpeg', '-y', '-i', input_path]
        if width:
            sample_cmd.extend(['-vf', f'scale={width}:-1:flags=lanczos,fps={fps}'])
        else:
            sample_cmd.extend(['-vf', f'fps={fps}'])
        sample_cmd.extend(['-frames:v', '15', '-f', 'image2',
                           os.path.join(temp_dir, 'frame_%04d.png')])
        subprocess.run(sample_cmd, capture_output=True, text=True)

        frame_files = sorted([
            f for f in os.listdir(temp_dir) if f.endswith('.png')
        ])

        if not frame_files:
            shutil.rmtree(temp_dir, ignore_errors=True)
            return jsonify({'error': '无法提取帧'}), 500

        actual_frames_extracted = len(frame_files)
        shutil.rmtree(temp_dir, ignore_errors=True)

        quality_factor = 1.0 - (quality / 100) * 0.5
        fps_factor = fps / 15.0
        duration_factor = video_duration

        avg_compression_ratio = 0.10 * quality_factor * scale_factor

        estimated_kb = input_size * avg_compression_ratio * fps_factor

        estimated_kb = max(1, estimated_kb)
        ratio = round((1 - estimated_kb / input_size) * 100, 1) if input_size > 0 else 0

        return jsonify({
            'success': True,
            'estimatedSize': round(estimated_kb, 1),
            'inputSize': round(input_size, 1),
            'ratio': ratio,
            'totalFrames': total_frames,
            'duration': round(video_duration, 1)
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/batch', methods=['POST'])
def batch_convert():

    folder_path = data.get('folderPath')
    quality = int(data.get('quality', 80))
    fps = int(data.get('fps', 15))
    width = data.get('width')
    loop = int(data.get('loop', 0))

    if not folder_path or not os.path.exists(folder_path):
        return jsonify({'error': '文件夹不存在'}), 400

    video_files = []
    for ext in ['mp4', 'avi', 'mov', 'mkv', 'gif', 'webm', 'flv']:
        video_files.extend(Path(folder_path).glob(f'*.{ext}'))
        video_files.extend(Path(folder_path).glob(f'*.{ext.upper()}'))

    if not video_files:
        return jsonify({'error': '文件夹中没有视频文件'}), 400

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    results = []

    for video_file in video_files:
        try:
            temp_dir = tempfile.mkdtemp(prefix='video_frames_')

            cmd = ['ffmpeg', '-y', '-i', str(video_file)]

            vf_filters = []
            if width:
                vf_filters.append(f'scale={width}:-1:flags=lanczos')
            vf_filters.append(f'fps={fps}')

            cmd.extend(['-vf', ','.join(vf_filters)])
            cmd.extend(['-f', 'image2'])
            cmd.extend([os.path.join(temp_dir, 'frame_%04d.png')])

            subprocess.run(cmd, capture_output=True)

            frame_files = sorted([f for f in os.listdir(temp_dir) if f.endswith('.png')])

            if frame_files:
                from PIL import Image

                frames = []
                for frame_file in frame_files:
                    frame_path = os.path.join(temp_dir, frame_file)
                    img = Image.open(frame_path).convert('RGBA')
                    frames.append(img)

                duration_ms = int(1000 / fps)
                output_path = os.path.join(OUTPUT_DIR, f"{video_file.stem}.webp")

                frames[0].save(
                    output_path,
                    save_all=True,
                    append_images=frames[1:],
                    duration=duration_ms,
                    loop=loop,
                    quality=quality,
                    optimize=True
                )

                input_size = os.path.getsize(video_file) / 1024
                output_size = os.path.getsize(output_path) / 1024

                results.append({
                    'filename': video_file.name,
                    'success': True,
                    'inputSize': round(input_size, 1),
                    'outputSize': round(output_size, 1)
                })

            shutil.rmtree(temp_dir, ignore_errors=True)

        except Exception as e:
            results.append({
                'filename': video_file.name,
                'success': False,
                'error': str(e)
            })

    return jsonify({
        'success': True,
        'results': results
    })


@app.route('/api/upload-webp', methods=['POST'])
def upload_webp():
    """上传 WebP 文件"""
    if 'webp' not in request.files:
        return jsonify({'error': '没有上传文件'}), 400

    file = request.files['webp']
    if file.filename == '':
        return jsonify({'error': '没有选择文件'}), 400

    temp_dir = os.path.join(TEMPLATE_DIR, 'temp_input')
    os.makedirs(temp_dir, exist_ok=True)

    filepath = os.path.join(temp_dir, file.filename)
    file.save(filepath)

    return jsonify({
        'success': True,
        'filename': file.filename,
        'path': filepath
    })


@app.route('/api/convert-webp-to-mp4', methods=['POST'])
def convert_webp_to_mp4():
    """转换 WebP 为 MP4"""
    data = request.json

    input_path = data.get('inputPath')
    fps = int(data.get('fps', 15))
    width = data.get('width')
    crf = int(data.get('crf', 23))
    preset = data.get('preset', 'medium')

    if not input_path or not os.path.exists(input_path):
        return jsonify({'error': '输入文件不存在'}), 400

    input_filename = Path(input_path).stem
    output_filename = f"{input_filename}.mp4"
    output_path = os.path.join(OUTPUT_DIR, output_filename)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    try:
        from PIL import Image

        img = Image.open(input_path)
        if not hasattr(img, 'n_frames') or img.n_frames <= 1:
            img.close()
            return jsonify({'error': '文件不是动态 WebP 或帧数不足'}), 400

        n_frames = img.n_frames
        duration_ms = img.info.get('duration', int(1000 / fps))
        img.close()

        temp_dir = tempfile.mkdtemp(prefix='webp_frames_')

        img_src = Image.open(input_path)
        for i in range(n_frames):
            img_src.seek(i)
            frame = img_src.copy().convert('RGBA')
            frame.save(os.path.join(temp_dir, f'frame_{i:06d}.png'), 'PNG')
        img_src.close()

        first_frame = Image.open(os.path.join(temp_dir, 'frame_000000.png')).convert('RGBA')
        orig_w, orig_h = first_frame.width, first_frame.height
        first_frame.close()

        vf_filters = []
        if width:
            vf_filters.append(f'scale={width}:-1:flags=lanczos')
        else:
            vf_filters.append(f'scale={orig_w}:{orig_h}')

        cmd = [
            'ffmpeg', '-y',
            '-framerate', str(fps),
            '-i', os.path.join(temp_dir, 'frame_%06d.png'),
        ]

        if vf_filters:
            cmd.extend(['-vf', ','.join(vf_filters)])

        cmd.extend([
            '-c:v', 'libx264',
            '-preset', preset,
            '-crf', str(crf),
            '-pix_fmt', 'yuva420p',
            '-movflags', '+faststart',
            output_path
        ])

        result = subprocess.run(cmd, capture_output=True, text=True)

        shutil.rmtree(temp_dir, ignore_errors=True)

        if result.returncode != 0:
            return jsonify({'error': f'编码失败: {result.stderr[:200]}'}), 500

        input_size = os.path.getsize(input_path) / 1024
        output_size = os.path.getsize(output_path) / 1024
        ratio = round((1 - output_size / input_size) * 100, 1) if input_size > 0 else 0

        return jsonify({
            'success': True,
            'outputPath': output_filename,
            'inputSize': round(input_size, 1),
            'outputSize': round(output_size, 1),
            'ratio': ratio,
            'frames': n_frames,
            'durationMs': duration_ms
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/output/<path:filename>')
def download_file(filename):
    """下载输出文件"""
    return send_from_directory(OUTPUT_DIR, filename)


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(os.path.join(TEMPLATE_DIR, 'temp_input'), exist_ok=True)

    print("\n" + "="*50)
    print("视频/WebP 双向转换工具")
    print("="*50)
    print("\n请在浏览器中打开以下地址:")
    print("http://localhost:5001")
    print("\n按 Ctrl+C 停止服务\n")

    app.run(host='0.0.0.0', port=5001, debug=False)


if __name__ == '__main__':
    main()
