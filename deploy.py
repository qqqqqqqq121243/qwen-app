import paramiko
import os
import time
import base64

HOST = "8.148.212.167"
USER = "root"
PASSWORD = "Lzp13672410468"
PORT = 22

REMOTE_DIR = "/opt/qwen-chat"
DOMAIN = "lakewander.space"
SUB_PATH = "/qwen"

def run(client, cmd, timeout=300):
    stdin, stdout, stderr = client.exec_command(cmd, timeout=timeout)
    exit_code = stdout.channel.recv_exit_status()
    out = stdout.read().decode("utf-8", errors="ignore").strip()
    err = stderr.read().decode("utf-8", errors="ignore").strip()
    return exit_code, out, err

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(HOST, PORT, USER, PASSWORD, look_for_keys=False, allow_agent=False)
print("✅ Connected")

# ---- Stop old service ----
print("\n⏹️  Stopping old service...")
run(client, "systemctl stop qwen-chat 2>/dev/null; systemctl disable qwen-chat 2>/dev/null")
print("✅ Stopped")

# ---- Upload project ----
print(f"\n📁 Uploading to {REMOTE_DIR}...")
run(client, f"rm -rf {REMOTE_DIR} && mkdir -p {REMOTE_DIR}")

sftp = client.open_sftp()
skip_dirs = {".git", "__pycache__", "conda_env", ".idea", ".vscode", "node_modules"}
skip_files = {".db", ".pyc", ".exe", ".zip"}
local_dir = os.path.dirname(os.path.abspath(__file__))
for root, dirs, files in os.walk(local_dir):
    dirs[:] = [d for d in dirs if d not in skip_dirs]
    for f in files:
        if any(f.endswith(s) for s in skip_files):
            continue
        if f in (".env",) or f in ("deploy.py", "check_server.py"):
            continue
        local_path = os.path.join(root, f)
        rel = os.path.relpath(local_path, local_dir)
        rpath = os.path.join(REMOTE_DIR, rel).replace("\\", "/")
        rdir = os.path.dirname(rpath)
        try:
            sftp.stat(rdir)
        except FileNotFoundError:
            run(client, f"mkdir -p '{rdir}'")
        print(f"  📄 {rel}")
        sftp.put(local_path, rpath)

sftp.close()
print("✅ Upload done")

# ---- Create .env ----
print("\n🔑 Creating .env...")
sftp = client.open_sftp()
with sftp.open(f"{REMOTE_DIR}/.env", "w") as f:
    f.write("DASHSCOPE_API_KEY=sk-1fc2f7b44247415e8922696ad31b7da5\n")
sftp.close()
print("✅ .env created")

# ---- Install Miniconda ----
CONDA_BIN = "/root/miniconda3/bin/conda"
QWEEN_PYTHON = "/root/miniconda3/envs/qwen/bin/python"

print("\n📦 Checking/Installing Miniconda...")
ec, out, _ = run(client, f"test -x {CONDA_BIN} && echo EXISTS || echo NOT_EXISTS")
if "NOT_EXISTS" in out:
    print("   Downloading Miniconda...")
    run(client, """curl -fL https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh -o /tmp/miniconda.sh 2>&1""", timeout=120)
    run(client, "bash /tmp/miniconda.sh -b -p /root/miniconda3 2>&1 | tail -3", timeout=120)
    run(client, "rm -f /tmp/miniconda.sh")
else:
    print("   Miniconda already installed")

# ---- Create Python 3.11 conda env with pip ----
print("\n🐍 Setting up qwen Python env (with pip)...")
ec, out, _ = run(client, f"test -d /root/miniconda3/envs/qwen && echo EXISTS || echo NOT_EXISTS")
if "NOT_EXISTS" in out:
    ec, out, err = run(client, f"{CONDA_BIN} create -y -n qwen python=3.11 pip -c conda-forge --override-channels 2>&1 | tail -5", timeout=600)
    print(f"   Created: {out[:200]}")
else:
    # Ensure pip is installed in existing env
    print("   qwen env exists, ensuring pip...")
    ec, out, _ = run(client, f"{QWEEN_PYTHON} -m pip --version 2>&1")
    if "No module named pip" in out:
        run(client, f"{CONDA_BIN} install -y -n qwen pip -c conda-forge --override-channels 2>&1 | tail -3", timeout=300)
    print("   pip ready")

# ---- Install dependencies via pip ----
print("\n📦 Installing Python dependencies...")
ec, out, err = run(client, f"{QWEEN_PYTHON} -m pip install -r {REMOTE_DIR}/requirements.txt -q 2>&1 | tail -10", timeout=600)
print(f"   Result: {out[:300]}")

# Verify uvicorn
ec, out, _ = run(client, f"{QWEEN_PYTHON} -m uvicorn --version 2>&1")
print(f"   uvicorn: {out}")

# ---- Create systemd service ----
print("\n⚙️  Creating systemd service...")
SERVICE_CONTENT = f"""[Unit]
Description=Qwen Chat  
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory={REMOTE_DIR}
EnvironmentFile={REMOTE_DIR}/.env
ExecStart={QWEEN_PYTHON} -m uvicorn app.main:app --host 127.0.0.1 --port 8000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
"""
encoded = base64.b64encode(SERVICE_CONTENT.encode()).decode()
run(client, f"echo '{encoded}' | base64 -d > /etc/systemd/system/qwen-chat.service")
print("✅ Service file created")

# ---- Start service ----
print("\n▶️  Starting service...")
run(client, "systemctl daemon-reload")
run(client, "systemctl enable qwen-chat")
run(client, "systemctl restart qwen-chat")
time.sleep(4)
_, status, _ = run(client, "systemctl is-active qwen-chat")
print(f"   Status: {status}")

if status != "active":
    _, log, _ = run(client, "journalctl -u qwen-chat -n 20 --no-pager")
    print(f"   Logs:\n{log}")

# ---- Configure nginx ----
print(f"\n🌐 Configuring Nginx for {DOMAIN}{SUB_PATH}...")

# Remove any conflicting separate config file
run(client, "rm -f /www/server/panel/vhost/nginx/qwen-chat.conf")

location_block = """
    # QWEN-CHAT-PROXY-START
    location ^~ /qwen/static/ {
        alias /opt/qwen-chat/app/static/;
        expires 7d;
        access_log off;
        add_header Cache-Control "public, immutable";
    }
    location ^~ /qwen/ {
        client_max_body_size 20M;
        proxy_pass http://127.0.0.1:8000/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Prefix /qwen;
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 86400s;
    }
    # QWEN-CHAT-PROXY-END
"""

encoded_location = base64.b64encode(location_block.encode()).decode()

ec, out, _ = run(client, "grep -c 'QWEN-CHAT-PROXY-START' /www/server/panel/vhost/nginx/lakewander.space.conf || echo 0")
if "0" in out:
    print("   Inserting /qwen/ proxy location into existing lakewander.space.conf...")
    cmd = f"CONF=/www/server/panel/vhost/nginx/lakewander.space.conf && head -n -1 $CONF > /tmp/conf_new.txt && echo '{encoded_location}' | base64 -d >> /tmp/conf_new.txt && echo '}}' >> /tmp/conf_new.txt && cp /tmp/conf_new.txt $CONF && rm -f /tmp/conf_new.txt && echo OK"
    ec, out, _ = run(client, cmd)
    print(f"   Result: {out[:100]}")
else:
    print("   Already configured, skipping")

# Verify and reload nginx
_, out, _ = run(client, "/www/server/nginx/sbin/nginx -t 2>&1")
print(f"   Test: {out[:200]}")

if "successful" in out:
    run(client, "/www/server/nginx/sbin/nginx -s reload 2>&1")
    print("✅ Nginx reloaded")
else:
    print("❌ Nginx config test failed!")

# ---- Final verification ----
print("\n🔍 Final verification...")
time.sleep(2)
_, out, _ = run(client, "systemctl is-active qwen-chat")
print(f"   Service: {out}")
_, out, _ = run(client, "ss -tlnp | grep 8000")
print(f"   Port 8000: {out[:100] or 'NOT LISTENING'}")
_, out, _ = run(client, "curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/")
print(f"   Backend: HTTP {out}")

client.close()

print("\n" + "=" * 55)
print("  🎉 Deployment complete!")
print(f"  🌍 http://{DOMAIN}{SUB_PATH}/")
print("=" * 55)