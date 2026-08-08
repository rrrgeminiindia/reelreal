import urllib.request
import zipfile
import os
import shutil

url = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"
zip_path = "ffmpeg.zip"
extract_path = "ffmpeg_extracted"

print("Downloading FFmpeg...")
urllib.request.urlretrieve(url, zip_path)

print("Extracting...")
with zipfile.ZipFile(zip_path, 'r') as zip_ref:
    zip_ref.extractall(extract_path)

print("Copying binaries...")
bin_dir = os.path.join(extract_path, "ffmpeg-master-latest-win64-gpl", "bin")
for filename in os.listdir(bin_dir):
    if filename.endswith(".exe"):
        src = os.path.join(bin_dir, filename)
        dest = os.path.join(".venv", "Scripts", filename)
        shutil.copy2(src, dest)

print("Cleaning up...")
os.remove(zip_path)
shutil.rmtree(extract_path)

print("Done! FFmpeg is now in .venv/Scripts")
