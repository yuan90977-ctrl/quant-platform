import subprocess
import sys
import time
import os
import re

os.chdir(r"C:\Users\lenovo\Desktop\论文\quant-platform")

streamlit = subprocess.Popen(
    [sys.executable, "-m", "streamlit", "run", "app.py"],
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)

time.sleep(8)

print("Streamlit started. Opening tunnel...")
print()

tunnel = subprocess.Popen(
    ["ssh", "-o", "StrictHostKeyChecking=no", "-o", "ServerAliveInterval=30",
     "-R", "80:localhost:8501", "serveo.net"],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
)

url = None
start = time.time()
while time.time() - start < 30:
    line = tunnel.stdout.readline()
    if not line:
        break
    print(line, end="")
    match = re.search(r"https://[\w\-]+\.serveousercontent\.com", line)
    if match:
        url = match.group(0)
        with open("public_url.txt", "w") as f:
            f.write(url + "\n")
        break

if url:
    print()
    print("=" * 50)
    print("  PUBLIC URL (share this):")
    print(f"  {url}")
    print("=" * 50)
    print()
    print("URL saved to public_url.txt")
    print("Press Ctrl+C to stop.")

    try:
        while True:
            time.sleep(60)
    except KeyboardInterrupt:
        tunnel.terminate()
        streamlit.terminate()
        print("Stopped.")
else:
    print("ERROR: Could not get public URL")
    streamlit.terminate()
