#!/usr/bin/env python3
"""在小橘云盘存取测试用的文件。只传和取，不建分享链接，也不打印任何链接：本仓库公开，编译日志谁都能看。

    cloud.py put <本地文件> <云盘路径>
    cloud.py get <云盘路径> <本地文件> [sha256]
    cloud.py fget <文件名> <本地文件> <sha256>    直接从家里电脑取，不经过云盘，快
    cloud.py fput <本地文件> <文件名>             直接传到家里电脑

需要环境变量 XIAOJU_TOKEN。
"""
import hashlib, http.client, json, os, sys, time, urllib.error, urllib.parse, urllib.request

BASE = (os.environ.get("XIAOJU_URL") or "https://node.tail823dbd.ts.net").rstrip("/") + "/api/agent/v1"


def call(method, path, body=None):
    head = {"Authorization": "Bearer " + os.environ["XIAOJU_TOKEN"].strip(), "Content-Type": "application/octet-stream"}
    try:
        with urllib.request.urlopen(urllib.request.Request(BASE + path, data=body, method=method, headers=head), timeout=2400) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def put(src, dest):
    data = open(src, "rb").read()
    q = {"path": dest}
    code, b = call("PUT", "/files?" + urllib.parse.urlencode(q), data)
    if code == 409:
        q["overwrite"] = "true"
        code, b = call("PUT", "/files?" + urllib.parse.urlencode(q), data)
    if code >= 300:
        sys.exit(f"上传失败 {code}")
    print(f"已上传 {len(data) / 1048576:.1f} MB")


def get(src, dest, sha=""):
    code, b = call("GET", "/items?" + urllib.parse.urlencode({"path": src}))
    if code != 200:
        sys.exit(f"云盘里找不到文件 {code}")
    item = json.loads(b)
    for n in range(5):  # 文件大，家里的网偶尔会断，断了重来
        try:
            code, b = call("GET", "/items/%s/content" % (item.get("item") or item)["id"])
            break
        except (http.client.HTTPException, OSError) as e:
            print(f"第 {n + 1} 次下载断了：{type(e).__name__}", flush=True)
            time.sleep(10)
    else:
        sys.exit("下载一直断")
    if code != 200:
        sys.exit(f"下载失败 {code}")
    if sha and hashlib.sha256(b).hexdigest() != sha:
        sys.exit("文件和仓库里记的校验值不一样")
    open(dest, "wb").write(b)
    print(f"已下载 {len(b) / 1048576:.1f} MB，校验通过" if sha else f"已下载 {len(b) / 1048576:.1f} MB")


FAST = "https://node.tail823dbd.ts.net:10000/t/"


def fast(name, **kw):
    h = {"Authorization": "Bearer " + os.environ["XIAOJU_TOKEN"].strip(), **kw.pop("headers", {})}
    return urllib.request.urlopen(urllib.request.Request(FAST + urllib.parse.quote(name), headers=h, **kw), timeout=60)


def fget(name, dest, sha):
    b = bytearray()
    for n in range(30):  # 断了从断的地方接着取
        try:
            with fast(name, headers={"Range": f"bytes={len(b)}-"}) as r:
                size = int(r.headers["Content-Range"].split("/")[1])
                while d := r.read(1 << 18):
                    b += d
            if len(b) >= size:
                break
        except (http.client.HTTPException, OSError) as e:
            print(f"断了：{type(e).__name__}，已有 {len(b) / 1048576:.1f} MB", flush=True)
            time.sleep(4)
    if hashlib.sha256(b).hexdigest() != sha:
        sys.exit("没取全，或者和仓库里记的校验值不一样")
    open(dest, "wb").write(b)
    print(f"已下载 {len(b) / 1048576:.1f} MB，校验通过")


def fput(src, name):
    size = os.path.getsize(src)
    for n in range(4):
        try:
            with open(src, "rb") as f, fast(name, data=f, method="PUT", headers={"Content-Length": str(size), "Content-Type": "application/octet-stream"}):
                pass
            return print(f"已上传 {size / 1048576:.1f} MB")
        except (http.client.HTTPException, OSError) as e:
            print(f"第 {n + 1} 次上传断了：{type(e).__name__}", flush=True)
            time.sleep(5)
    sys.exit("上传一直断")


if len(sys.argv) < 4 or sys.argv[1] not in ("put", "get", "fget", "fput"):
    sys.exit(__doc__)
if not os.environ.get("XIAOJU_TOKEN"):
    sys.exit("缺少 XIAOJU_TOKEN")
{"put": put, "get": get, "fget": fget, "fput": fput}[sys.argv[1]](*sys.argv[2:])
