from flask import Flask, jsonify, request, render_template, send_file
from werkzeug.serving import make_server
import os
import sys
import socket
import argparse
import queue
import random
import shutil
import platform
import subprocess
import re
import json


def _log(msg):
    try:
        print("[quicksend] " + msg, flush=True)
    except Exception:
        pass


# ============================================================
# 统一 JSON 信封
#   ok:  { "ok": true,  "data": ..., "error": null }
#   err: { "ok": false, "data": null, "error": {"code": "...", "message": "..."} }
# SSE 事件也用同一套字段：sys/connected/transfer/error
# ============================================================
def ok(data=None):
    return jsonify({"ok": True, "data": data, "error": None})


def err(code, message, status=400):
    return jsonify({"ok": False, "data": None, "error": {"code": code, "message": message}}), status



class ServerLink:
    def __init__(self):
        self.islink = False
        self.token = random.randint(1, 4999999)
        self.issse = False

    def try_link(self):
        if not self.islink:
            self.islink = True
            return self.token
        return 0

    def un_link(self):
        if self.islink:
            self.islink = False
        return 0


class ClientLink:
    def __init__(self):
        self.islink = False
        self.token = random.randint(5000000, 9999999)
        self.issse = False

    def try_link(self):
        if not self.islink:
            self.islink = True
            return self.token
        return 0

    def un_link(self):
        if self.islink:
            self.islink = False
        return 0


app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 4 * 1024 * 1024 * 1024


class _CloseAwareIter:
    """werkzeug 断开连接时只调 close()，不抛 GeneratorExit；包一层保证 finally 执行。
    输出强制转成 bytes（direct_passthrough 模式要求应用返回 bytes）。"""
    def __init__(self, gen):
        self._gen = gen

    def __iter__(self):
        return self

    def __next__(self):
        chunk = next(self._gen)
        if isinstance(chunk, str):
            return chunk.encode("utf-8")
        return chunk

    def close(self):
        self._gen.close()


def sse_stream(gen):
    # 必须用 Flask response_class(direct_passthrough)，且加 no-buffer 头，
    # 否则 Response 会缓冲，浏览器 EventSource 会表现为"一直重连/连不上"。
    resp = app.response_class(_CloseAwareIter(gen), mimetype="text/event-stream", direct_passthrough=True)
    resp.headers["Cache-Control"] = "no-cache"
    resp.headers["X-Accel-Buffering"] = "no"
    resp.headers["Connection"] = "keep-alive"
    return resp


def sse_event(event, data=None):
    return f"data: {json.dumps({'type': event, 'data': data})}\n\n"


server_event_queue = queue.Queue()
client_event_queue = queue.Queue()
server_link = ServerLink()
client_link = ClientLink()


def push_event(role, event):
    if role == "server":
        server_event_queue.put(event)
    else:
        client_event_queue.put(event)


def token_role(token):
    """返回 token 所属端 ('server' / 'client')，无效返回 None。"""
    if token is None:
        return None
    t = str(token)
    if t == str(server_link.token):
        return "server"
    if t == str(client_link.token):
        return "client"
    return None


def get_available_port(host="::"):
    with socket.socket(socket.AF_INET6, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        return s.getsockname()[1]


def get_all_ips():
    ips = set()
    ips.add("127.0.0.1")
    ips.add("::1")

    try:
        hostname = socket.gethostname()
        for res in socket.getaddrinfo(hostname, None, socket.AF_UNSPEC, socket.SOCK_STREAM):
            ips.add(res[4][0].split('%')[0])
    except Exception:
        pass

    sys_os = platform.system()
    try:
        if sys_os == "Windows":
            output = subprocess.check_output("ipconfig", encoding='gbk', errors='ignore')
            for ip in re.findall(r'(?i)IPv4[^\n:：]*[:：]\s*([0-9.]+)', output):
                ips.add(ip)
            for ip in re.findall(r'(?i)IPv6[^\n:：]*[:：]\s*([a-fA-F0-9:%]+)', output):
                ips.add(ip.split('%')[0])
        elif sys_os in ("Linux", "Darwin"):
            output = subprocess.check_output(["ifconfig"], encoding='utf-8', errors='ignore')
            for ip in re.findall(r'inet\s+(?:addr:)?([0-9.]+)', output):
                ips.add(ip)
            for ip in re.findall(r'inet6\s+(?:addr:)?([a-fA-F0-9:]+)', output):
                ips.add(ip.split('%')[0])
    except Exception:
        pass

    return sorted([ip for ip in ips if ip])


def temp_dir():
    return os.path.join(os.getcwd(), "temp")


def role_dir(role):
    d = os.path.join(temp_dir(), role)
    os.makedirs(d, exist_ok=True)
    return d


def clean_temp():
    t = temp_dir()
    if os.path.exists(t) and not os.path.isdir(t):
        os.remove(t)
    os.makedirs(t, exist_ok=True)
    for name in os.listdir(t):
        p = os.path.join(t, name)
        if os.path.isdir(p) and not os.path.islink(p):
            shutil.rmtree(p)
        else:
            os.remove(p)
    role_dir("server")
    role_dir("client")


def safe_filename(name):
    if not name:
        return None
    base = os.path.basename(name.replace("\\", "/")).strip()
    if not base or base in (".", ".."):
        return None
    if any(ch in base for ch in '<>:"|?*'):
        return None
    if len(base) > 180:
        return None
    return base


def valid_role(role):
    return role in ("server", "client")


def list_of(role):
    d = role_dir(role)
    return sorted(n for n in os.listdir(d) if os.path.isfile(os.path.join(d, n)))


# ============================================================
# Pages
# ============================================================
@app.route("/server/")
@app.route("/")
def server():
    return render_template("server.html")


@app.route("/client/")
def client():
    return render_template("client.html")


# ============================================================
# Pairing
# ============================================================
@app.route("/server/link/")
def slink():
    S = server_link.try_link()
    C = client_link.try_link()
    if not S:
        return err("already_paired", "already paired", 409)
    return ok({"serverToken": S, "clientToken": C})


@app.route("/server/getip/", methods=["POST"])
def getips():
    body = request.get_json(silent=True) or {}
    token = body.get("token")
    if token is None:
        token = request.args.get("token")
    if token_role(token) != "server":
        return err("invalid_token", "token does not belong to server", 403)
    return ok({"ips": ips, "port": port})


@app.route("/client/link/")
def clink():
    # 电脑端已打开会话、且 client token 尚未发出时，手机端可单独领取
    if not server_link.islink:
        return err("server_not_ready", "server has not opened a session", 409)
    if client_link.islink:
        return err("already_paired", "client token already issued", 409)
    C = client_link.try_link()
    if not C:
        return err("already_paired", "client token already issued", 409)
    return ok({"clientToken": C})


# ============================================================
# SSE
# ============================================================
@app.route("/server/sse/<token>")
def server_sse_return(token):
    return sse_stream(server_sse(token))


def server_sse(token):
    if token != str(server_link.token) or server_link.issse:
        yield sse_event("error", {"code": "invalid_token", "message": "invalid token"})
        return
    server_link.issse = True
    yield sse_event("sys", {"message": "link successfully"})
    try:
        while True:
            try:
                m = server_event_queue.get(timeout=10)
                yield sse_event(m.pop("type"), m.pop("data"))
            except queue.Empty:
                yield ": keep-alive\n\n"
    except GeneratorExit:
        pass
    finally:
        server_link.issse = False


@app.route("/client/sse/<token>")
def client_sse_return(token):
    return sse_stream(client_sse(token))


def client_sse(token):
    if token != str(client_link.token) or client_link.issse:
        yield sse_event("error", {"code": "invalid_token", "message": "invalid token"})
        return
    client_link.issse = True
    yield sse_event("sys", {"message": "link successfully"})
    server_event_queue.put({"type": "sys", "data": {"message": "Your client link successfully"}})
    try:
        while True:
            try:
                m = client_event_queue.get(timeout=10)
                yield sse_event(m.pop("type"), m.pop("data"))
            except queue.Empty:
                yield ": keep-alive\n\n"
    except GeneratorExit:
        pass
    finally:
        client_link.issse = False


# ============================================================
# Files
# ============================================================
@app.route("/server/upload/", methods=["POST"])
def upload():
    token = request.form.get("token")
    role = request.form.get("role")
    if token_role(token) is None:
        return err("invalid_token", "invalid token", 403)
    if not valid_role(role):
        return err("invalid_role", "role must be server or client", 400)
    files = request.files.getlist("files")
    if not files:
        return err("no_files", "no files in request", 400)

    dest = role_dir(role)
    saved, failed = [], 0
    for f in files:
        base = safe_filename(f.filename)
        if not base:
            failed += 1
            continue
        try:
            f.save(os.path.join(dest, base))
            saved.append(base)
        except Exception:
            failed += 1

    result = {"success": len(saved), "fail": failed, "files": saved}
    event = {"type": "transfer", "data": dict(result, role=role)}
    push_event("server", dict(event))
    push_event("client", dict(event))
    return ok(result)


@app.route("/server/filelist/", methods=["POST"])
def filelist():
    body = request.get_json(silent=True) or {}
    token = body.get("token")
    if token is None:
        token = request.args.get("token")
    if token_role(token) is None:
        return err("invalid_token", "invalid token", 403)
    return ok({"server": list_of("server"), "client": list_of("client")})


@app.route("/server/download/<path:filename>")
def download(filename):
    token = request.args.get("token")
    if token_role(token) is None:
        return err("invalid_token", "invalid token", 403)
    name = safe_filename(filename)
    if not name:
        return err("bad_filename", "invalid filename", 400)
    for role in ("server", "client"):
        p = os.path.join(role_dir(role), name)
        if os.path.isfile(p):
            return send_file(p, as_attachment=True, download_name=name)
    return err("not_found", "file not found", 404)


if __name__ == "__main__":
    clean_temp()
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int,default=argparse.SUPPRESS)
    args = parser.parse_args()
    if hasattr(args, 'port'):
        port = args.port
    else:
        port = get_available_port()
    ips = get_all_ips()
    sock = socket.create_server(("::", port), family=socket.AF_INET6, dualstack_ipv6=socket.has_dualstack_ipv6())
    server = make_server("::", port, app, threaded=True, fd=sock.fileno())
    server.log_startup()
    _log("QuickSend ready on http://127.0.0.1:%d" % port)
    server.serve_forever()
