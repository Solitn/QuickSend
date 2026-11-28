双端实时设备连接与监控系统
本项目是一个基于 Flask 和原生 JavaScript 构建的轻量级双端交互系统。通过扫码，手机端可触发指令，电脑端接收指令后实时改变状态，并配合 SSE (Server-Sent Events) 实现无延迟的日志推送与 UI 切换。

目录结构
text
project/
├── app.py              # Flask 后端主程序
├── templates/
│   ├── server.html     # 电脑端控制面板 (Server)
│   └── client.html     # 手机端扫码页 (Client)
└── README.md           # 项目说明文档
技术架构
后端: Python 3.x, Flask

前端: HTML5, CSS3, Vanilla JS

实时通信: SSE (Server-Sent Events) - 基于单向 HTTP 长连接

消息队列: queue.Queue (线程安全，用于统一管理消息推送)

第三方库: qrcode.js (前端动态生成二维码)

核心设计
统一 SSE 通道：后端仅暴露一个 /api/sse 接口。所有推往前端的数据均通过该通道发送，极大减少了 HTTP 并发连接的开销。

消息类型分流：后端通过 JSON 的 type 字段区分消息类型：

{"type": "log", "data": "日志内容"}：前端收到后追加至伪终端。

{"type": "state", "data": "corrected"}：前端收到后触发布局切换，隐藏二维码并显示文件上传区。

心跳保活机制：后端 while True 循环中配置了 timeout=10，若 10 秒内无业务消息，则发送注释行 : keep-alive，防止代理服务器或浏览器因超时切断长连接。

API 接口说明
接口路径	请求方法	功能说明
/	GET	渲染电脑端页面 (server.html)
/client	GET	渲染手机端页面 (client.html)
/api/sse	GET	建立 SSE 长连接，实时推送状态与日志
/api/device	POST	手机端扫码后调用，触发状态变更
/api/upload	POST	接收前端上传的文件
运行说明
安装依赖

bash
pip install flask
启动服务

在项目根目录执行：

bash
python app.py
(可选参数：python app.py 8080 --noopen 指定端口并禁止自动打开浏览器)

使用流程

电脑浏览器访问 http://127.0.0.1:5000。

页面显示二维码，SSE 连接建立，右下角终端处于待命状态。

手机（需与电脑处于同一局域网）扫描二维码，自动访问 /client 并发送 POST 请求。

电脑端瞬间收到 state 消息，二维码消失，切换为文件上传面板；同时终端自动展开，输出操作日志。

点击上传文件，后端接收后自动通过 SSE 推送成功日志，实时显示在终端上。


渲染 PC 控制端
路径: /
方法: GET
响应: 返回 server.html 页面

渲染手机移动端
路径: /client
方法: GET
响应: 返回 client.html 页面

数据通信接口

建立 SSE 长连接
路径: /api/sse
方法: GET
描述: 建立 Server-Sent Events 长连接，用于接收服务器主动推送的状态和日志。
响应头: Content-Type: text/event-stream
推送数据格式: 所有数据均为 JSON 字符串格式，通过 type 字段区分。

日志类型示例:
{"type": "log", "data": "[System] File received successfully."}

状态变更类型示例:
{"type": "state", "data": "corrected"}

触发设备校准/连接
路径: /api/device
方法: POST
描述: 手机端扫码后自动调用，通知后端设备已连接。后端收到后会修改状态并通过 SSE 推送指令。
请求体 (JSON):
{
"type": "correct"
}
成功响应:
{
"status": "ok"
}

上传文件
路径: /api/upload
方法: POST
描述: PC 端连接成功后，用于上传文件。
请求体 (FormData):
file: [二进制文件数据]
成功响应:
{
"message": "File example.txt received successfully!"
}
失败响应:
{
"message": "No file part"
}