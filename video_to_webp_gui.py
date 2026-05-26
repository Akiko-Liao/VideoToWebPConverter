#!/usr/bin/env python3
"""
视频转 WebP 转换工具 - 图形界面
"""

import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

from video_to_webp import VideoToWebPConverter, WebPToMP4Converter


class VideoToWebPGUI:
    """视频转 WebP 转换工具图形界面"""

    def __init__(self, root):
        self.root = root
        self.root.title("视频转 WebP 转换工具")
        self.root.geometry("600 700")
        self.root.resizable(False, False)

        self.converter = None
        self.is_converting = False

        self._create_widgets()
        self._center_window()

    def _center_window(self):
        """窗口居中"""
        self.root.update_idletasks()
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        x = (self.root.winfo_screenwidth() // 2) - (width // 2)
        y = (self.root.winfo_screenheight() // 2) - (height // 2)
        self.root.geometry(f'{width}x{height}+{x}+{y}')

    def _create_widgets(self):
        """创建界面组件"""
        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)

        title_label = ttk.Label(
            main_frame,
            text="视频 / WebP 双向转换工具",
            font=("Helvetica", 18, "bold")
        )
        title_label.pack(pady=(0, 12))

        mode_frame = ttk.Frame(main_frame)
        mode_frame.pack(fill=tk.X, pady=(0, 12))

        self.mode_var = tk.StringVar(value='webp')
        mode_webp_btn = ttk.Radiobutton(
            mode_frame, text="视频 → WebP", variable=self.mode_var,
            value='webp', command=self._on_mode_change
        )
        mode_webp_btn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))
        mode_mp4_btn = ttk.Radiobutton(
            mode_frame, text="WebP → MP4", variable=self.mode_var,
            value='mp4', command=self._on_mode_change
        )
        mode_mp4_btn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(4, 0))

        input_frame = ttk.LabelFrame(main_frame, text="输入设置", padding="10")
        input_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(input_frame, text="视频文件:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.input_path = tk.StringVar()
        input_entry = ttk.Entry(input_frame, textvariable=self.input_path, width=40)
        input_entry.grid(row=0, column=1, padx=5, pady=5)
        ttk.Button(input_frame, text="浏览...", command=self._browse_input).grid(row=0, column=2, pady=5)

        ttk.Label(input_frame, text="或文件夹:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.folder_path = tk.StringVar()
        folder_entry = ttk.Entry(input_frame, textvariable=self.folder_path, width=40)
        folder_entry.grid(row=1, column=1, padx=5, pady=5)
        ttk.Button(input_frame, text="浏览...", command=self._browse_folder).grid(row=1, column=2, pady=5)

        clip_frame = ttk.LabelFrame(main_frame, text="片段剪辑 (可选)", padding="10")
        clip_frame.pack(fill=tk.X, pady=(0, 10))

        time_row = ttk.Frame(clip_frame)
        time_row.pack(fill=tk.X)

        ttk.Label(time_row, text="起始时间 (秒):").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.start_time = tk.StringVar(value="0")
        ttk.Entry(time_row, textvariable=self.start_time, width=10).grid(row=0, column=1, padx=(5, 20), pady=5)

        ttk.Label(time_row, text="持续时间 (秒):").grid(row=0, column=2, sticky=tk.W, pady=5)
        self.duration = tk.StringVar(value="")
        ttk.Entry(time_row, textvariable=self.duration, width=10).grid(row=0, column=3, padx=5, pady=5)

        param_frame = ttk.LabelFrame(main_frame, text="输出参数", padding="10")
        param_frame.pack(fill=tk.X, pady=(0, 10))

        param_row1 = ttk.Frame(param_frame)
        param_row1.pack(fill=tk.X, pady=5)

        ttk.Label(param_row1, text="质量 (1-100):").grid(row=0, column=0, sticky=tk.W)
        self.quality = tk.IntVar(value=80)
        quality_spin = ttk.Spinbox(param_row1, from_=1, to=100, textvariable=self.quality, width=8)
        quality_spin.grid(row=0, column=1, padx=(5, 30))

        ttk.Label(param_row1, text="帧率:").grid(row=0, column=2, sticky=tk.W)
        self.fps = tk.IntVar(value=15)
        fps_spin = ttk.Spinbox(param_row1, from_=1, to=60, textvariable=self.fps, width=8)
        fps_spin.grid(row=0, column=3, padx=5)

        param_row2 = ttk.Frame(param_frame)
        param_row2.pack(fill=tk.X, pady=5)

        ttk.Label(param_row2, text="宽度 (像素, 空=原尺寸):").grid(row=0, column=0, sticky=tk.W)
        self.width = tk.StringVar(value="")
        ttk.Entry(param_row2, textvariable=self.width, width=10).grid(row=0, column=1, padx=5)

        ttk.Label(param_row2, text="循环 (0=无限):").grid(row=0, column=2, sticky=tk.W, padx=(20, 0))
        self.loop = tk.IntVar(value=0)
        loop_spin = ttk.Spinbox(param_row2, from_=0, to=100, textvariable=self.loop, width=8)
        loop_spin.grid(row=0, column=3, padx=5)

        output_frame = ttk.LabelFrame(main_frame, text="输出设置", padding="10")
        output_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(output_frame, text="输出目录:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.output_path = tk.StringVar(value="output")
        output_entry = ttk.Entry(output_frame, textvariable=self.output_path, width=40)
        output_entry.grid(row=0, column=1, padx=5, pady=5)
        ttk.Button(output_frame, text="浏览...", command=self._browse_output).grid(row=0, column=2, pady=5)

        self.batch_mode = tk.BooleanVar(value=False)
        batch_check = ttk.Checkbutton(
            output_frame,
            text="批量模式 (文件夹)",
            variable=self.batch_mode
        )
        batch_check.grid(row=1, column=0, columnspan=3, sticky=tk.W, pady=(5, 0))

        convert_btn = ttk.Button(main_frame, text="开始转换", command=self._start_convert)
        convert_btn.pack(pady=15)

        log_frame = ttk.LabelFrame(main_frame, text="转换日志", padding="10")
        log_frame.pack(fill=tk.BOTH, expand=True)

        self.log_text = tk.Text(log_frame, height=10, width=60, state=tk.DISABLED)
        self.log_text.pack(fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(self.log_text, command=self.log_text.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.config(yscrollcommand=scrollbar.set)

    def _on_mode_change(self):
        """模式切换时重置"""
        self.input_path.set("")
        self.folder_path.set("")
        self.batch_mode.set(False)

    def _browse_input(self):
        """选择输入文件"""
        if self.mode_var.get() == 'webp':
            filetypes = [
                ("视频文件", "*.mp4 *.avi *.mov *.mkv *.gif *.webm *.flv"),
                ("所有文件", "*.*")
            ]
            title = "选择视频文件"
        else:
            filetypes = [
                ("WebP 文件", "*.webp *.WEBP"),
                ("所有文件", "*.*")
            ]
            title = "选择 WebP 文件"

        filename = filedialog.askopenfilename(
            title=title,
            filetypes=filetypes
        )
        if filename:
            self.input_path.set(filename)
            self.folder_path.set("")

    def _browse_folder(self):
        """选择输入文件夹"""
        folder = filedialog.askdirectory(title="选择文件夹")
        if folder:
            self.folder_path.set(folder)
            self.input_path.set("")
            self.batch_mode.set(True)

    def _browse_output(self):
        """选择输出目录"""
        folder = filedialog.askdirectory(title="选择输出目录")
        if folder:
            self.output_path.set(folder)

    def _log(self, message):
        """添加日志"""
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def _get_input_path(self):
        """获取输入路径"""
        if self.input_path.get():
            return self.input_path.get()
        elif self.folder_path.get():
            return self.folder_path.get()
        else:
            return None

    def _start_convert(self):
        """开始转换"""
        input_path = self._get_input_path()

        if not input_path:
            mode_hint = "视频" if self.mode_var.get() == 'webp' else "WebP 文件"
            messagebox.showwarning("提示", f"请选择{mode_hint}或文件夹")
            return

        if not os.path.exists(input_path):
            messagebox.showerror("错误", f"路径不存在: {input_path}")
            return

        width_value = self.width.get().strip()
        width = int(width_value) if width_value else None

        if self.mode_var.get() == 'webp':
            start = self.start_time.get().strip()
            duration = self.duration.get().strip()

            try:
                self.converter = VideoToWebPConverter(
                    quality=self.quality.get(),
                    fps=self.fps.get(),
                    width=width,
                    start_time=start if start else None,
                    duration=float(duration) if duration else None,
                    loop=self.loop.get(),
                    verbose=True
                )
            except ValueError as e:
                messagebox.showerror("参数错误", f"请检查输入参数: {e}")
                return
        else:
            self.converter = WebPToMP4Converter(
                fps=self.fps.get(),
                width=width,
                crf=23,
                preset='medium',
                verbose=True
            )

        self.is_converting = True
        thread = threading.Thread(target=self._convert_thread)
        thread.daemon = True
        thread.start()

    def _convert_thread(self):
        """转换线程"""
        input_path = self._get_input_path()
        output_path = self.output_path.get()

        mode_name = "视频 → WebP" if self.mode_var.get() == 'webp' else "WebP → MP4"
        self._log(f"[{mode_name}] 开始转换...")
        self._log(f"输入: {input_path}")
        self._log(f"输出: {output_path}")

        try:
            if os.path.isdir(input_path) or self.batch_mode.get():
                self.converter.convert_batch(input_path, output_path)
            else:
                ext = '.webp' if self.mode_var.get() == 'webp' else '.mp4'
                output_file = os.path.join(output_path, Path(input_path).stem + ext)
                self.converter.convert_single(input_path, output_file)

            self._log("\n转换完成！")
            self.root.after(0, lambda: messagebox.showinfo("完成", "转换成功！"))

        except Exception as e:
            self._log(f"\n转换失败: {e}")
            self.root.after(0, lambda: messagebox.showerror("错误", f"转换失败: {e}"))

        finally:
            self.is_converting = False


def main():
    root = tk.Tk()
    app = VideoToWebPGUI(root)
    root.mainloop()


if __name__ == '__main__':
    main()
