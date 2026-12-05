from flask import Flask, jsonify, request,render_template,Response
from werkzeug.serving import make_server
import os
import socket
import threading
import sys
import queue
import random
import shutil
import platform
import subprocess
import re
import json
class ServerLink():
    def __init__(self):
        self.islink = False
        self.filelist = []
        self.token = random.randint(1,4999)
        self.issse = False
    def try_link(self):
        if self.islink == False:
            self.islink = True
            return self.token
        else:
            return 0

class ClientLink():
    def __init__(self):
        self.islink = False
        self.filelist = []
        self.token = random.randint(5000,9999)
        self.issse = False
    def try_link(self):
        if self.islink == False:
            self.islink = True
            return self.token
        else:
            return 0
        

app = Flask(__name__)
server_event_queue = queue.Queue()
client_event_queue = queue.Queue()
server_link = ServerLink()
client_link = ClientLink()


def get_available_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))  
        port = s.getsockname()[1]
    return port

def get_all_ips():
    ips = set()
    ips.add("127.0.0.1")
    ips.add("::1")

    try:
        hostname = socket.gethostname()
        for res in socket.getaddrinfo(hostname, None, socket.AF_UNSPEC, socket.SOCK_STREAM):
            ip = res[4][0]
            ips.add(ip)
    except Exception:
        pass

    sys_os = platform.system()

    try:
        if sys_os == "Windows":
            output = subprocess.check_output("ipconfig", encoding='gbk', errors='ignore')
            ipv4_list = re.findall(r'IPv4 [ .]*: ([0-9.]+)', output)
            ipv6_list = re.findall(r'IPv6 [ .]*: ([a-fA-F0-9:]+)', output)
            for ip in ipv4_list: ips.add(ip)
            for ip in ipv6_list: ips.add(ip)
        elif sys_os in ["Linux", "Darwin"]:
            output = subprocess.check_output(["ifconfig"], encoding='utf-8', errors='ignore')
            ipv4_list = re.findall(r'inet\s+(?:addr:)?([0-9.]+)', output)
            ipv6_list = re.findall(r'inet6\s+(?:addr:)?([a-fA-F0-9:]+)', output)
            for ip in ipv4_list: ips.add(ip)
            for ip in ipv6_list:
                if '%' in ip:
                    ip = ip.split('%')[0]
                ips.add(ip)
    except Exception:
        pass

    return sorted([ip for ip in ips if ip])

def clean_temp():
    temp_dir=os.path.join(os.getcwd(),"temp")
    if os.path.exists(temp_dir) and not os.path.isdir(temp_dir):
        os.remove(temp_dir)
    os.makedirs(temp_dir,exist_ok=True)
    for name in os.listdir(temp_dir):
        p = os.path.join(temp_dir, name)
        if os.path.isdir(p) and not os.path.islink(p):
            shutil.rmtree(p)
        else:
            os.remove(p)
@app.route("/server/")
@app.route("/")
def server():
    return render_template("server.html")

@app.route("/client/")
def client():
    return render_template("client.html")

@app.route("/server/link/")
def slink():
    Slink=server_link.try_link()
    if Slink == 0:
        return jsonify({"code":0})
    else:
        return jsonify({"code":Slink})

@app.route("/server/getip/",methods=['POST'])
def getips():
    requ_json = request.get_json()
    token = requ_json.get('token')
    if token == server_link.token:
        return jsonify({"ip":ips,"port":port})
    else:
        return jsonify({"ip":None,"port":0})

@app.route("/client/link/")
def clink():
    if server_link.token == 0:
        return jsonify({"code": 0})
    CLink = client_link.try_link()
    if CLink == 0:
        return jsonify({"code": 0})
    return jsonify({"code": CLink})

@app.route("/server/sse/<token>")
def server_sse_return(token):
    return Response(server_sse(token), mimetype="text/event-stream")
def server_sse(token):
    if token == str(server_link.token) and server_link.issse == False:
        server_link.issse = True
        server_event_queue.put({"type":"sys","message":"link successfully"})
        try:
            while True:
                try:
                    s_msg = server_event_queue.get(timeout=10)
                    yield f"data: {json.dumps(s_msg)}\n\n"
                except queue.Empty:
                    yield ": keep-alive\n\n"
        except GeneratorExit:
                pass
    else:
        yield f"data: {json.dumps({'type':'sys','message':'Invalid token'})}\n\n"
@app.route("/client/sse/<token>")
def client_sse_return(token):
    return Response(client_sse(token), mimetype="text/event-stream")


def client_sse(token):
    if token == str(client_link.token) and client_link.issse == False:
        client_link.issse = True
        client_event_queue.put({"type":"sys","message":"link successfully"})
        server_event_queue.put({"type":"sys","message":"Your device link successfully"})
        try:
            while True:
                try:
                    c_msg = client_event_queue.get(timeout=10)
                    yield f"data: {json.dumps(c_msg)}\n\n"
                except queue.Empty:
                    yield ": keep-alive\n\n"
        except GeneratorExit:
                pass
    else:
        yield f"data: {json.dumps({'type':'sys','message':'Invalid token'})}"

@app.route("/server/")
def s_upload():
    pass

if __name__ == "__main__":
    clean_temp()
    ips = get_all_ips()
    port = get_available_port()
    sock = socket.create_server(("::", port), family=socket.AF_INET6, dualstack_ipv6=socket.has_dualstack_ipv6())
    server = make_server("::", port, app, threaded=True, fd=sock.fileno())
    server.log_startup()
    server.serve_forever()