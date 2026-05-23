import paramiko
import os
import time

HOST = "8.148.212.167"
USER = "root"
PASSWORD = "Lzp13672410468"
PORT = 22

def run(client, cmd, timeout=120):
    stdin, stdout, stderr = client.exec_command(cmd, timeout=timeout)
    exit_code = stdout.channel.recv_exit_status()
    out = stdout.read().decode("utf-8", errors="ignore").strip()
    err = stderr.read().decode("utf-8", errors="ignore").strip()
    return exit_code, out, err

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(HOST, PORT, USER, PASSWORD, look_for_keys=False, allow_agent=False)
print("✅ Connected")

files_to_upload = [
    (r"s:\ForAI\ai_items\project-LLMapp\app\services\qwen_service.py", "/opt/qwen-chat/app/services/qwen_service.py"),
    (r"s:\ForAI\ai_items\project-LLMapp\app\routes\chat.py", "/opt/qwen-chat/app/routes/chat.py"),
    (r"s:\ForAI\ai_items\project-LLMapp\app\templates\chat.html", "/opt/qwen-chat/app/templates/chat.html"),
    (r"s:\ForAI\ai_items\project-LLMapp\app\static\style.css", "/opt/qwen-chat/app/static/style.css"),
]

sftp = client.open_sftp()
for local_path, remote_path in files_to_upload:
    print(f"📁 Uploading {os.path.basename(local_path)}...")
    sftp.put(local_path, remote_path)
    print(f"   ✅ Done")
sftp.close()

print("\n🔄 Restarting service...")
run(client, "systemctl restart qwen-chat")
time.sleep(3)
_, status, _ = run(client, "systemctl is-active qwen-chat")
print(f"   Service: {status}")

_, out, _ = run(client, 'curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/')
print(f"   Backend: HTTP {out}")

print("\n✅ Update complete!")
client.close()