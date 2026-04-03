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


@app.route('/api/batch', methods=['POST'])
def batch_convert():
    """批量转换"""
    data = request.json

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


@app.route('/output/<path:filename>')
def download_file(filename):
    """下载输出文件"""
    return send_from_directory(OUTPUT_DIR, filename)


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(os.path.join(TEMPLATE_DIR, 'temp_input'), exist_ok=True)

    print("\n" + "="*50)
    print("视频转 WebP 转换工具")
    print("="*50)
    print("\n请在浏览器中打开以下地址:")
    print("http://localhost:5001")
    print("\n按 Ctrl+C 停止服务\n")

    app.run(host='0.0.0.0', port=5001, debug=False)


if __name__ == '__main__':
    main()
