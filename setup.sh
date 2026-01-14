#!/bin/bash

# Màu sắc
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}📦 Cài đặt môi trường cho Video Tool...${NC}"

# Cài các dependencies hệ thống
echo -e "${YELLOW}Cài đặt system dependencies...${NC}"
sudo apt update
sudo apt install -y python3-venv python3-tk ffmpeg imagemagick

# Tạo virtual environment
echo -e "${YELLOW}Tạo virtual environment...${NC}"
python3 -m venv ~/venv/video-tool

# Kích hoạt và cài packages
echo -e "${YELLOW}Cài đặt Python packages...${NC}"
source ~/venv/video-tool/bin/activate
pip install --upgrade pip
pip install yt-dlp moviepy pillow

echo -e "${GREEN}✅ Hoàn tất!${NC}"
echo -e "${YELLOW}Để chạy app, dùng lệnh:${NC}"
echo "source ~/venv/video-tool/bin/activate && python3 AutoVideoMerger.py"
