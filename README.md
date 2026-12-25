# QuickSend

Send files between a browser on your computer and a phone on the same network. You start one Flask process, open the desktop page, and scan a QR code with the phone. No app on the phone, no account.

在同一网络下，把电脑浏览器和手机之间的文件互传。启动一个 Flask 进程，打开桌面页面，用手机扫二维码即可。手机不用装 App，也不需要账号。

Python 3 and Flask are the only backend dependencies. The QR code comes from the bundled `static/qr.js`.

后端只依赖 Python 3 和 Flask。二维码来自项目自带的 `static/qr.js`。

## Run it / 运行

From the repository root:

在仓库根目录执行：

    python -m pip install flask
    python main.py

The console prints `QuickSend ready on http://127.0.0.1:51234`. Open that URL and press **Connect**. The page then shows a network address dropdown and a QR code. Scan the code, or open the phone URL by hand, for example `http://192.168.1.100:51234/client?token=6765432`. The port and the tokens are generated when the process starts and change on the next start.

控制台会打印 `QuickSend ready on http://127.0.0.1:51234`。打开这个地址，点击 **Connect**。页面随后显示网卡地址下拉框和二维码。扫码，或者手动打开手机地址，例如 `http://192.168.1.100:51234/client?token=6765432`。端口和两个 token 在进程启动时生成，下次启动会变。

The desktop page is four numbered rows. Row 01 is `Start a transfer` with the Connect button. Row 02 is `Pair with your phone` with the address dropdown and QR code. Row 03 is `Activity`, the log of SSE connection and file changes. Row 04 is `Files`, with upload, refresh, and both file lists.

桌面页面是四行编号区块。第 01 行是 `Start a transfer`，带 Connect 按钮。第 02 行是 `Pair with your phone`，带地址下拉框和二维码。第 03 行是 `Activity`，记录 SSE 连接和文件变化。第 04 行是 `Files`，包含上传、刷新和两个文件列表。

## What happens to your files / 文件发生了什么

- Every start runs `clean_temp()` and empties `temp/`, so uploads from the previous run are gone.
- Desktop uploads go to `temp/server/`; phone uploads go to `temp/client/`.
- A filename is cut down to its base name before saving: `../../notes.txt` is stored as `notes.txt`. An existing name is overwritten without a warning.
- Both lists show every uploaded file, and either token can download it.
- The receiving page refreshes its list from an SSE `transfer` event; nothing polls on a timer.

- 每次启动都会执行 `clean_temp()` 清空 `temp/`，上一次运行上传的文件不会保留。
- 桌面端上传进入 `temp/server/`，手机端上传进入 `temp/client/`。
- 保存前会截掉文件名前的路径：`../../notes.txt` 存为 `notes.txt`。同名文件直接覆盖，不提示。
- 两个列表都显示所有已上传文件，任一 token 都可以下载。
- 接收页通过 SSE 的 `transfer` 事件刷新列表，不靠定时轮询。

## API in one example / 一个例子看完整 API

Every endpoint returns `{ok, data, error}`. For a failure, use the HTTP status:

每个接口都返回 `{ok, data, error}`。失败时看 HTTP 状态码：

    GET /server/link/ HTTP/1.1
    Host: 127.0.0.1:51234

    HTTP/1.1 200 OK
    {"ok":true,"data":{"serverToken":3768614,"clientToken":9398789},"error":null}

Calling `/server/link/` again returns `409` with `error.code` set to `already_paired`.

再次调用 `/server/link/` 会返回 `409`，`error.code` 为 `already_paired`。

    POST /server/filelist/ HTTP/1.1
    Content-Type: application/json

    {"token":"9398789"}

The `data` field is `{"server":["report.pdf"],"client":["photo.jpg"]}`. Upload is `multipart/form-data` with `token`, `role` (`server` or `client`), and `files`; its response `data` is `{"success":1,"fail":0,"files":["photo.jpg"]}`. Download is `GET /server/download/photo.jpg?token=9398789`, which returns the file body.

`data` 字段为 `{"server":["report.pdf"],"client":["photo.jpg"]}`。上传使用 `multipart/form-data`，字段是 `token`、`role`（`server` 或 `client`）和 `files`；响应的 `data` 为 `{"success":1,"fail":0,"files":["photo.jpg"]}`。下载为 `GET /server/download/photo.jpg?token=9398789`，返回文件内容。

Each server-sent event carries the same shape:

每个 server-sent event 结构相同：

    data: {"type":"transfer","data":{"success":1,"fail":0,"files":["photo.jpg"],"role":"client"}}



## Limitations and known issues / 局限与已知问题

- One desktop and one phone per process. `/server/link/` succeeds once, both tokens are fixed at startup, and there is no way to reset a pairing without restarting.
- One SSE connection per side is accepted. After a browser tab closes, the slot frees on the next keep-alive write, about ten seconds later; reopening before then gets `invalid_token`.
- No HTTPS, and the token is in the URL path and query. Use it only on a network you trust.
- The upload button is disabled while a request is in flight. Selecting files again after it returns starts another request without waiting for the first one to finish.
- The phone URL uses the host address from the desktop page. If the dropdown's first address is a loopback or the wrong interface, pick another entry. The list comes from `ipconfig` on Windows and `ifconfig` on Linux and macOS; a machine without either may expose only `127.0.0.1` and `::1`.
- `MAX_CONTENT_LENGTH` is 4 GB. There is no per-file quota and no chunked upload.

- 每个进程只支持一台桌面和一台手机。`/server/link/` 只能成功一次，两个 token 启动时固定，不重启无法重置配对。
- 每端只接受一个 SSE 连接。浏览器标签关闭后，槽位要等到下一次 keep-alive 写入才释放，大约十秒；在此之前重新打开会得到 `invalid_token`。
- 没有 HTTPS，token 出现在 URL 路径和查询参数里。只在可信网络使用。
- 上传请求进行中时上传按钮会禁用。请求返回后再次选文件，会在上一个请求结束前直接发起新请求。
- 手机地址使用桌面页面里的主机地址。如果下拉框第一项是回环地址或选错网卡，换一个。地址列表在 Windows 来自 `ipconfig`，在 Linux 和 macOS 来自 `ifconfig`；两者都没有的机器可能只暴露 `127.0.0.1` 和 `::1`。
- `MAX_CONTENT_LENGTH` 为 4 GB。没有单文件配额，也不支持分块上传。