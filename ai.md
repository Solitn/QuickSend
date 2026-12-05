双端实时设备连接与监控系统（项目说明）

项目简介：
这是一个基于 Flask 和原生 JavaScript 构建的轻量级双端交互系统。通过扫码，手机端可触发指令，电脑端接收指令后实时改变状态，并配合 SSE (Server-Sent Events) 实现无延迟的日志推送与 UI 切换。

目录结构：
project/
├── app.py              Flask 后端主程序
├── templates/
│   ├── server.html     电脑端控制面板 (Server)
│   └── client.html     手机端扫码页 (Client)
└── README.md           项目说明文档

一、 技术架构与规范
后端：Python 3.x + Flask
前端：原生 HTML / CSS / JavaScript
通信：Server-Sent Events (SSE) 负责单向实时推送
安全规范：除了纯文件下载和 SSE 长连接，其余所有请求（link、getip、upload、filelist）均采用 POST 请求，且必须在请求体中携带 token 参数。

二、 接口与路由设计

【电脑端 (Server)】
1. GET  /                 主页 (localhost)
2. GET  /sse/<token>      服务器端 SSE 链接
3. POST /getip/           获取本机所有可用 IP 及端口
4. POST /upload           服务器端上传文件
5. GET  /download/<filename>?token=id  服务器端下载文件
6. POST /filelist         获取双端文件列表
7. POST /link             尝试连接，成功返回 Token

【客户端 (Client)】
1. GET  /client/<token>   客户端扫码页 (用户扫码后进入)
2. GET  /sse/<token>      客户端 SSE 链接
3. POST /upload           客户端上传文件
4. GET  /download/<filename>?token=id  客户端下载文件
5. POST /filelist         获取双端文件列表
6. POST /link             尝试连接，成功返回 Token

三、 数据格式汇总
为了方便前后端对接，将返回和推送的数据格式统一汇总如下：

1. Link 握手返回
   - 成功：返回纯数字 Token。服务器端范围是 1~4999，客户端范围是 5000~9999。
   - 失败：返回数字 0，前端收到 0 后提示错误并停止后续流程。
   - 格式：{"code": 4999} 或 {"code": 0}

2. 获取 IP 返回 (POST /getip/)
   - 格式：{"ip": ["192.168.1.5", "127.0.0.1"], "port": 5000}

3. 文件列表返回 (POST /filelist)
   - 说明：区分客户端和服务器端两边的文件列表。
   - 格式：{"client": ["client_文件名1", "client_文件名2"], "server": ["server_文件名1"]}

4. SSE 推送消息格式
   连接成功通知：
   {"type": "sys", "message": "link successfully"}
   
   文件上传结果通知：
   {"type": "sys", "success": 3, "fail": 1}

四、 核心业务流程

1. 握手与初始化
   - 前端发起 /link 请求。
   - 若成功拿到 Token（非0），服务器端页面弹出 IP 复选框（请求 /getip/），并在下方展示伪终端 Log 区和二维码（内容为 ip:port/client/token）。
   - 客户端（手机扫完码）直接进入，不需要二维码。

2. 建立实时连接
   - 两端分别建立对应的 /sse/ 链接。
   - 连接成功后，服务端会通过 SSE 推送 {"type":"sys","message":"link successfully"}。
   - 两端收到该消息后，隐藏初始化区域，弹出主控制区域（包含上传区、下载区、刷新按钮）。

3. 文件互传
   - 上传区：点击上传按钮，请求 /upload。上传期间前端禁用上传按钮，防止重复点击。
   - 结果通知：上传完成后，服务端通过 SSE 推送 {"type":"sys","success":num,"fail":num} 通知对端接收结果。
   - 列表刷新：两端页面会定时自动请求 /filelist 刷新文件列表。
   - 下载区：列表中的文件，点击对应的下载按钮，发起 /download/filename 下载（需带上 token 鉴权）。