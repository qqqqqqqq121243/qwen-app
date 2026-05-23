import paramiko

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

# Test CSS is being served correctly
print("\n🔍 CSS file response:")
ec, out, _ = run(client, 'curl -sI -H "Host: lakewander.space" http://127.0.0.1/qwen/static/style.css 2>&1 | head -10')
print(out[:300])

# Test the HTML for correct CSS reference
print("\n🔍 HTML includes CSS correctly:")
ec, out, _ = run(client, 'curl -s -H "Host: lakewander.space" http://127.0.0.1/qwen/ | grep -o "href=[^ >]*" | head -5')
print(out)

# Check that the server has external connectivity
print("\n� External port check:")
ec, out, _ = run(client, 'curl -s -o /dev/null -w "%{http_code}" --connect-timeout 5 http://8.148.212.167/qwen/ 2>/dev/null || echo "Timeout/error"')
print(f"   External self-test: {out}")

# Check if port 80 is open
ec, out, _ = run(client, "ss -tlnp | grep ':80 '")
print(f"\n   Port 80 listener: {out[:200]}")

# Verify the final nginx config
print("\n📄 Final config:")
ec, out, _ = run(client, "grep -A 20 'QWEN-CHAT-PROXY-START' /www/server/panel/vhost/nginx/lakewander.space.conf")
print(out)

client.close()