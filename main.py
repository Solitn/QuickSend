from flask import Flask, jsonify, request,render_template,Response
import os
import socket
import threading
import webbrowser
import sys
import queue
import json
app = Flask(__name__)
event_queue = queue.Queue()

def get_available_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))  
        port = s.getsockname()[1]
    return port

@app.route('/', methods=['GET'])
def home():
    return render_template('server.html')

@app.route('/client/', methods=['GET'])
def client():
    return render_template('client.html')

@app.route('/api/sse', methods=['GET'])
def stream_sse():
    def generate():
        init_msg = {"type": "log", "data": "[System] SSE connection established."}
        yield f'data: {json.dumps(init_msg)}\n\n'
        
        while True:
            try:
                msg = event_queue.get(timeout=10)
                yield f'data: {msg}\n\n'
            except queue.Empty:
                yield ': keep-alive\n\n'
                
    return Response(generate(), mimetype='text/event-stream')
                
def open_browser(port):
    webbrowser.open_new(f"http://localhost:{port}")

if __name__ == '__main__':
    port = get_available_port()
    noopen = False

    for arg in sys.argv[1:]:
        if arg == '--noopen':
            noopen = True
        elif arg.isdigit():
            port = int(arg)

    print("========================================")
    print(f"Starting server on port {port}...")
    if noopen:
        print("Browser auto-open is disabled.")
    print("========================================")
    if not noopen:
        threading.Timer(1.5, open_browser, args=[port]).start()

    app.run(host='0.0.0.0', port=port, debug=False, threaded=True)