import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import yt_dlp
import os
import threading
import tempfile
import math
import time
import re
import numpy as np
from datetime import datetime
import PIL.Image

# --- VÁ LỖI PILLOW CHO PYTHON 3.13 ---
if not hasattr(PIL.Image, 'ANTIALIAS'):
    PIL.Image.ANTIALIAS = PIL.Image.LANCZOS

try:
    from moviepy.editor import VideoFileClip, CompositeVideoClip, ImageClip, concatenate_videoclips
    from moviepy.video.fx.resize import resize
except ImportError:
    messagebox.showerror("Thiếu thư viện", "Chạy: pip install moviepy numpy")

class VideoToolApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Auto Split-Screen Pro - Ultra Blur & Motion Icon")
        self.root.geometry("850x900")
        self.temp_dir = tempfile.gettempdir()
        self.queue = []
        self.is_processing = False

        # --- GIAO DIỆN ---
        frame_input = tk.LabelFrame(root, text="Thiết lập Video", padx=10, pady=10)
        frame_input.pack(pady=5, fill="x", padx=10)

        self.url1_entry = self.create_input(frame_input, "VIDEO 1 (Trái):", 0)
        self.audio1_var = tk.BooleanVar(value=True)
        tk.Checkbutton(frame_input, text="Bật âm", variable=self.audio1_var).grid(row=0, column=2)

        self.url2_entry = self.create_input(frame_input, "VIDEO 2 (Phải):", 1)
        self.audio2_var = tk.BooleanVar(value=False)
        tk.Checkbutton(frame_input, text="Bật âm", variable=self.audio2_var).grid(row=1, column=2)

        # Tùy chỉnh hiệu ứng
        frame_fx = tk.LabelFrame(root, text="Hiệu ứng nâng cao", padx=10, pady=10)
        frame_fx.pack(pady=5, fill="x", padx=10)

        self.ratio_scale = tk.Scale(frame_fx, from_=20, to=80, orient=tk.HORIZONTAL, label="Tỉ lệ chia màn hình (%)")
        self.ratio_scale.set(50)
        self.ratio_scale.pack(fill="x")

        self.blur_width = tk.IntVar(value=100)
        tk.Label(frame_fx, text="Độ rộng vùng làm mờ viền (px):").pack(anchor="w")
        tk.Scale(frame_fx, from_=0, to=250, orient=tk.HORIZONTAL, variable=self.blur_width).pack(fill="x")

        tk.Label(frame_fx, text="Icon đường dẫn (.png/.gif):").pack(side="left")
        self.icon_path = tk.Entry(frame_fx, width=40)
        self.icon_path.pack(side="left", padx=5)
        tk.Button(frame_fx, text="Chọn Icon", command=self.browse_icon).pack(side="left")

        # Nút điều khiển
        btn_frame = tk.Frame(root)
        btn_frame.pack(pady=5)
        tk.Button(btn_frame, text="➕ THÊM VÀO HÀNG ĐỢI", command=self.add_to_queue, bg="#28a745", fg="white", font=("Arial", 10, "bold")).pack(side="left", padx=10)
        tk.Button(btn_frame, text="🗑️ XÓA CHỌN", command=self.delete_task, bg="#dc3545", fg="white").pack(side="left")

        self.task_listbox = tk.Listbox(root, height=8, font=("Courier", 10))
        self.task_listbox.pack(pady=5, fill="both", expand=True, padx=10)

        self.btn_process = tk.Button(root, text="🚀 BẮT ĐẦU RENDER", command=self.start_processing, bg="#007acc", fg="white", font=("Arial", 12, "bold"), height=2)
        self.btn_process.pack(pady=10, fill="x", padx=10)

        self.progress = ttk.Progressbar(root, length=400, mode='determinate')
        self.progress.pack(pady=5, fill="x", padx=10)
        self.status_label = tk.Label(root, text="Sẵn sàng...", fg="green")
        self.status_label.pack()

    def create_input(self, master, label, row):
        tk.Label(master, text=label).grid(row=row, column=0, sticky="w")
        ent = tk.Entry(master, width=50)
        ent.grid(row=row, column=1, padx=5, pady=5)
        return ent

    def browse_icon(self):
        path = filedialog.askopenfilename()
        if path:
            self.icon_path.delete(0, tk.END); self.icon_path.insert(0, path)

    def add_to_queue(self):
        u1, u2 = self.url1_entry.get().strip(), self.url2_entry.get().strip()
        if not u1 or not u2: return
        task = {
            "url1": u1, "url2": u2, "audio1": self.audio1_var.get(), "audio2": self.audio2_var.get(),
            "ratio": self.ratio_scale.get() / 100.0, "blur": self.blur_width.get(), "icon": self.icon_path.get()
        }
        self.queue.append(task); self.refresh_listbox()

    def refresh_listbox(self):
        self.task_listbox.delete(0, tk.END)
        for i, t in enumerate(self.queue):
            self.task_listbox.insert(tk.END, f"#{i+1} | {t['url1'][:30]}... | Blur: {t['blur']}px")

    def delete_task(self):
        try:
            idx = self.task_listbox.curselection()[0]
            self.queue.pop(idx); self.refresh_listbox()
        except: pass

    def start_processing(self):
        if not self.queue or self.is_processing: return
        self.is_processing = True
        self.btn_process.config(state="disabled")
        threading.Thread(target=self.work_thread, daemon=True).start()

    # --- PHẦN 1: SỬA LẠI HÀM TẠO MASK TRONG SUỐT ---
    def make_gradient_mask(self, h, w, blur_w, side="left"):
        """Tạo mask trong suốt để hòa quyện biên video (Alpha Mask)"""
        # Tạo mảng 1.0 (hiển thị hoàn toàn)
        mask = np.ones((h, w), dtype=float)
        
        if blur_w > 0:
            # Tạo dải mờ từ 1 (hiển thị) về 0 (trong suốt)
            gradient = np.linspace(1.0, 0.0, blur_w)
            
            if side == "left":
                # Video trái: mờ dần (trong suốt) về phía bên phải
                mask[:, -blur_w:] = gradient
            else:
                # Video phải: mờ dần (trong suốt) về phía bên trái
                mask[:, :blur_w] = gradient[::-1]
                
        return ImageClip(mask, ismask=True)

    # --- PHẦN 2: CẬP NHẬT LOGIC TRONG PROCESS_VIDEO ---
    def process_video(self, task, idx):
        try:
            f1 = self.download(task['url1'], "v1")
            f2 = self.download(task['url2'], "v2")
            if not f1 or not f2: return False

            clip1 = VideoFileClip(f1); clip2 = VideoFileClip(f2)

            # --- ĐỒNG BỘ THỜI LƯỢNG ---
            dur = max(clip1.duration, clip2.duration)
            if task['audio1'] and not task['audio2']: dur = clip1.duration
            if task['audio2'] and not task['audio1']: dur = clip2.duration

            def sync(c, d):
                if c.duration < d:
                    return concatenate_videoclips([c] * math.ceil(d/c.duration)).subclip(0, d)
                return c.subclip(0, d)

            clip1, clip2 = sync(clip1, dur), sync(clip2, dur)
            if not task['audio1']: clip1 = clip1.without_audio()
            if not task['audio2']: clip2 = clip2.without_audio()

            # --- CẤU HÌNH BỐ CỤC ---
            TW, TH = 1080, 1920
            ratio = task['ratio']
            bw = task['blur']

            # Tăng nhẹ chiều rộng mỗi clip bằng 1/2 độ rộng vùng mờ 
            # để chúng "gối" đầu lên nhau, tạo hiệu ứng tan vào nhau ở giữa
            target_w1 = int(TW * ratio) + (bw // 2)
            target_w2 = (TW - int(TW * ratio)) + (bw // 2)

            # XỬ LÝ VIDEO 1 (Bên trái)
            c1 = resize(clip1, width=target_w1)
            if c1.h > TH: c1 = c1.crop(y_center=c1.h/2, height=TH)
            
            # XỬ LÝ VIDEO 2 (Bên phải)
            c2 = resize(clip2, width=target_w2)
            if c2.h > TH: c2 = c2.crop(y_center=c2.h/2, height=TH)

            # ÁP DỤNG MASK TRONG SUỐT (Đây là phần thay đổi)
            if bw > 0:
                c1 = c1.set_mask(self.make_gradient_mask(c1.h, c1.w, bw, "left"))
                c2 = c2.set_mask(self.make_gradient_mask(c2.h, c2.w, bw, "right"))

            # Vị trí
            pos_y1 = (TH - c1.h) / 2
            pos_y2 = (TH - c2.h) / 2

            layers = [
                c1.set_position((0, pos_y1)),
                # Đặt video 2 lùi lại một chút (TW - target_w2) để phần mờ đè lên nhau
                c2.set_position((TW - target_w2, pos_y2))
            ]

            # --- ICON (Giữ nguyên logic của bạn) ---
            if task['icon'] and os.path.exists(task['icon']):
                icon = ImageClip(task['icon']).resize(width=120).set_duration(dur)
                def move_icon(t):
                    start_x, end_x = 100, TW - 220
                    cycle = 3.0
                    pos_x = start_x + (end_x - start_x) * (0.5 + 0.5 * np.sin(2 * np.pi * t / cycle))
                    return (pos_x, TH - 300)
                icon = icon.set_position(move_icon)
                layers.append(icon)

            # Đặt bg_color=None hoặc giữ (0,0,0) để nền phía sau vùng trong suốt là màu đen
            final = CompositeVideoClip(layers, size=(TW, TH), bg_color=(0,0,0))
            out = f"Final_{idx+1}_{int(time.time())}.mp4"
            final.write_videofile(out, fps=24, codec="libx264", audio_codec="aac", preset="ultrafast", logger=None)
            
            clip1.close(); clip2.close(); final.close()
            return True
        except Exception as e:
            print(f"Error: {e}"); return False
    def work_thread(self):
        total = len(self.queue); idx = 0
        while self.queue:
            if self.process_video(self.queue[0], idx):
                self.queue.pop(0); self.task_listbox.delete(0); idx += 1
                self.progress['value'] = (idx/total)*100
            else:
                if not messagebox.askokcancel("Lỗi", "Lỗi render. Tiếp tục?"): break
                self.queue.pop(0); self.task_listbox.delete(0)
        self.is_processing = False; self.btn_process.config(state="normal")
        self.status_label.config(text="✅ XONG!")

    def download(self, url, tag):
        p = os.path.join(self.temp_dir, f"dl_{tag}_{int(time.time())}")
        opts = {'outtmpl': p + '.%(ext)s', 'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best', 'quiet': True}
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                return ydl.prepare_filename(ydl.extract_info(url, download=True))
        except: return None

if __name__ == "__main__":
    root = tk.Tk(); app = VideoToolApp(root); root.mainloop()
