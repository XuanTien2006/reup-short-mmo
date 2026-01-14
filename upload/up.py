import os
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

# --- PHẦN IMPORT CỦA GOOGLE API ---
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# Khai báo Scope
SCOPES = ['https://www.googleapis.com/auth/youtube.upload', 'https://www.googleapis.com/auth/youtube']

class YouTubeUploaderApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Tool Auto Upload YouTube - Gemini Build")
        self.root.geometry("600x750")
        
        # Style cho đẹp hơn chút
        style = ttk.Style()
        style.theme_use('clam') 

        # --- GIAO DIỆN ---
        
        # 1. Chọn Video
        frame_video = ttk.LabelFrame(root, text="1. Chọn Video", padding=10)
        frame_video.pack(fill="x", padx=10, pady=5)
        
        self.entry_video = ttk.Entry(frame_video)
        self.entry_video.pack(side="left", fill="x", expand=True, padx=(0, 5))
        ttk.Button(frame_video, text="Duyệt file...", command=self.browse_video).pack(side="right")

        # 2. Chọn Thumbnail
        frame_thumb = ttk.LabelFrame(root, text="2. Chọn Thumbnail (Ảnh bìa)", padding=10)
        frame_thumb.pack(fill="x", padx=10, pady=5)
        
        self.entry_thumb = ttk.Entry(frame_thumb)
        self.entry_thumb.pack(side="left", fill="x", expand=True, padx=(0, 5))
        ttk.Button(frame_thumb, text="Duyệt ảnh...", command=self.browse_thumb).pack(side="right")

        # 3. Thông tin chi tiết
        frame_info = ttk.LabelFrame(root, text="3. Thông tin Video", padding=10)
        frame_info.pack(fill="both", expand=True, padx=10, pady=5)

        # Tiêu đề
        ttk.Label(frame_info, text="Tiêu đề:").pack(anchor="w")
        self.entry_title = ttk.Entry(frame_info)
        self.entry_title.pack(fill="x", pady=(0, 10))

        # Mô tả
        ttk.Label(frame_info, text="Mô tả:").pack(anchor="w")
        self.text_desc = scrolledtext.ScrolledText(frame_info, height=8, width=50)
        self.text_desc.pack(fill="both", expand=True, pady=(0, 10))

        # Cài đặt (Category & Privacy)
        frame_settings = ttk.Frame(frame_info)
        frame_settings.pack(fill="x")
        
        ttk.Label(frame_settings, text="Quyền riêng tư:").pack(side="left")
        self.combo_privacy = ttk.Combobox(frame_settings, values=["public", "private", "unlisted"], state="readonly")
        self.combo_privacy.current(0) # Mặc định Public
        self.combo_privacy.pack(side="left", padx=(5, 20))

        ttk.Label(frame_settings, text="Category ID:").pack(side="left")
        self.entry_cat = ttk.Entry(frame_settings, width=5)
        self.entry_cat.insert(0, "22") # Mặc định People & Blogs
        self.entry_cat.pack(side="left", padx=5)

        # 4. Nút Upload và Log
        frame_action = ttk.Frame(root, padding=10)
        frame_action.pack(fill="x")

        self.btn_upload = ttk.Button(frame_action, text="BẮT ĐẦU UPLOAD", command=self.start_upload_thread)
        self.btn_upload.pack(fill="x", ipady=10)

        self.lbl_status = ttk.Label(root, text="Trạng thái: Sẵn sàng", foreground="blue")
        self.lbl_status.pack(pady=5)

    # --- CÁC HÀM XỬ LÝ GIAO DIỆN ---
    def browse_video(self):
        filename = filedialog.askopenfilename(filetypes=[("Video files", "*.mp4 *.mov *.avi *.mkv")])
        if filename:
            self.entry_video.delete(0, tk.END)
            self.entry_video.insert(0, filename)

    def browse_thumb(self):
        filename = filedialog.askopenfilename(filetypes=[("Image files", "*.jpg *.png *.jpeg")])
        if filename:
            self.entry_thumb.delete(0, tk.END)
            self.entry_thumb.insert(0, filename)

    def log(self, message):
        self.lbl_status.config(text=f"Trạng thái: {message}")
        self.root.update_idletasks()

    # --- LOGIC UPLOAD (CHẠY NGẦM) ---
    def start_upload_thread(self):
        # Kiểm tra đầu vào
        if not self.entry_video.get():
            messagebox.showerror("Lỗi", "Chưa chọn file Video!")
            return
        if not self.entry_title.get():
            messagebox.showerror("Lỗi", "Chưa nhập tiêu đề!")
            return
        
        # Khóa nút bấm để tránh spam
        self.btn_upload.config(state="disabled")
        
        # Chạy luồng riêng để không đơ UI
        t = threading.Thread(target=self.run_upload_process)
        t.start()

    def run_upload_process(self):
        try:
            self.log("Đang xác thực tài khoản Google...")
            youtube = self.get_authenticated_service()

            video_path = self.entry_video.get()
            thumb_path = self.entry_thumb.get()
            title = self.entry_title.get()
            desc = self.text_desc.get("1.0", tk.END)
            privacy = self.combo_privacy.get()
            cat_id = self.entry_cat.get()

            # 1. Upload Video
            self.log("Đang upload video... (Vui lòng chờ)")
            video_id = self.upload_video_api(youtube, video_path, title, desc, cat_id, privacy)
            
            # 2. Upload Thumbnail (nếu có chọn)
            if video_id and thumb_path:
                self.log("Đang upload thumbnail...")
                self.set_thumbnail_api(youtube, video_id, thumb_path)
            
            self.log(f"Hoàn tất! Video ID: {video_id}")
            messagebox.showinfo("Thành công", f"Đã đăng video thành công!\nID: {video_id}")

        except Exception as e:
            self.log("Gặp lỗi!")
            messagebox.showerror("Lỗi", f"Chi tiết lỗi: {e}")
        finally:
            self.btn_upload.config(state="normal")

    # --- HÀM GỌI API GOOGLE ---
    def get_authenticated_service(self):
        flow = InstalledAppFlow.from_client_secrets_file('client_secrets.json', SCOPES)
        # Lưu ý: Chỗ này sẽ mở trình duyệt
        credentials = flow.run_local_server(port=0)
        return build('youtube', 'v3', credentials=credentials)

    def upload_video_api(self, youtube, file_path, title, description, category_id, privacy_status):
        body = {
            'snippet': {
                'title': title,
                'description': description,
                'categoryId': category_id
            },
            'status': {
                'privacyStatus': privacy_status
            }
        }
        media = MediaFileUpload(file_path, chunksize=-1, resumable=True)
        request = youtube.videos().insert(
            part=','.join(body.keys()),
            body=body,
            media_body=media
        )
        response = request.execute()
        return response['id']

    def set_thumbnail_api(self, youtube, video_id, thumbnail_path):
        youtube.thumbnails().set(
            videoId=video_id,
            media_body=MediaFileUpload(thumbnail_path)
        ).execute()

if __name__ == "__main__":
    root = tk.Tk()
    app = YouTubeUploaderApp(root)
    root.mainloop()
