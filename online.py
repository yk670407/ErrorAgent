"""Local launcher for three Chat Completions endpoints."""
import os
import json
import urllib.request
import urllib.error
import webbrowser
from urllib.parse import urlsplit
from concurrent.futures import ThreadPoolExecutor
import models
import app

URL = "https://api.siliconflow.cn/v1/chat/completions"
DEFAULTS = ["Qwen/Qwen3.5-4B", "THUDM/GLM-4-9B-0414", "deepseek-ai/DeepSeek-V4-Flash"]
PRESETS = [("https://api.ofox.ai/v1","openai/gpt-6.3-astra"),
           ("https://models.sjtu.edu.cn/api/v1","deepseek-reasoner"),
           ("https://api.ofox.ai/v1","openai/gpt-6-sol")]


def available(base,key):
    base=base.strip().rstrip("/").removesuffix("/chat/completions")
    if base not in {x[0] for x in PRESETS}:
        raise ValueError("仅支持查询预设平台的模型列表，其他平台请手填 ID。")
    req=urllib.request.Request(base+"/models")
    if key.strip():
        req.add_unredirected_header("Authorization","Bearer "+key.strip())
    with urllib.request.urlopen(req,timeout=12) as response:
        rows=json.loads(response.read(5000000))["data"]
    return sorted(r["id"] for r in rows if isinstance(r.get("id"),str) and
                  (not r.get("supported_endpoints") or "/v1/chat/completions" in r["supported_endpoints"]))


def independent(rows):
    routes=[]
    for i,(url,name,key) in enumerate(rows,1):
        url,name,key=url.strip().rstrip("/"),name.strip(),key.strip()
        parts=urlsplit(url)
        if (parts.scheme!="https" or not parts.hostname or parts.username is not None
                or parts.query or parts.fragment or "\\" in url or any(c.isspace() for c in url)):
            raise ValueError(f"第 {i} 路请使用可信的 HTTPS 接口地址，不要在地址中填写密钥。")
        if not parts.path:
            url+="/v1"
        if not url.endswith("/chat/completions"):
            url+="/chat/completions"
        if not key or not key.isascii() or not key.isprintable() or " " in key:
            raise ValueError(f"请检查第 {i} 路 API Key。")
        if not name or any(c.isspace() for c in name):
            raise ValueError(f"请检查第 {i} 路模型 ID。")
        routes.append(dict(name=name,key=key,url=url,weight=1,timeout=180))
    if len({(r["url"],r["name"]) for r in routes})!=3 or len(routes)!=3:
        raise ValueError("请填写三组不同的接口和模型组合。")
    if any(r["key"] in x["name"] or r["key"] in x["url"] for r in routes for x in routes):
        raise ValueError("密钥只能填在密码框。")
    return routes


def settings(token, names):
    token = token.strip()
    names = [x.strip() for x in names]
    if not token or not token.isascii() or any(c.isspace() for c in token):
        raise ValueError("请粘贴完整的硅基流动 API Key。")
    if len(names)!=3 or not all(names) or len(set(names))!=3 or any(token in x for x in names):
        raise ValueError("请填写三个不同的模型 ID，密钥只能填在密码框。")
    return [dict(name=name, key=token, url=URL, weight=1, timeout=60) for name in names]


def probe(routes):
    sample = {k:models.EXAMPLES[0][k] for k in ("stem","key","answer","work")}
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(lambda route:models.query(route,sample),routes))


def launch():
    import tkinter as tk
    from tkinter import ttk
    win=tk.Tk()
    win.title("ErrorAgent · 三模型接入")
    panel=ttk.Frame(win,padding=22)
    panel.pack(fill="both",expand=True)
    panel.columnconfigure(0,weight=1)
    win.title("ErrorAgent · Ofox + 交大 · 三模型")
    ttk.Label(panel,text="ErrorAgent  /  三模型接入",font=("Microsoft YaHei",14,"bold")).grid(sticky="w")
    ttk.Label(panel,text="密钥仅在本次运行中使用。三路等权，请核对各自的收件域名和模型 ID。").grid(sticky="w",pady=6)
    tabs=ttk.Notebook(panel)
    tabs.grid(sticky="ew")
    separate=ttk.Frame(tabs,padding=10)
    shared=ttk.Frame(tabs,padding=10)
    tabs.add(separate,text="三个独立 API")
    tabs.add(shared,text="硅基流动共用一个 Key")
    ttk.Label(separate,text="兼容 Chat Completions。填完整接口或 Base URL，包含版本路径。").grid(columnspan=2,sticky="w")
    fields=[]
    def fetch(i):
        base,box,key=fields[i]
        owner=base.get()
        status.set(f"正在查询第 {i+1} 路的模型目录…")
        job=pool.submit(available,owner,key.get())
        def done():
            if not job.done():
                win.after(150,done)
                return
            if owner!=base.get():
                return
            try:
                names=job.result()
                box.configure(values=names)
                msg="当前 ID 在目录中" if box.get() in names else "请在下拉框选择 ID"
                status.set(f"第 {i+1} 路返回 {len(names)} 个模型，{msg}。目录不保证调用权限。")
            except urllib.error.HTTPError as e:
                status.set(f"模型目录 HTTP {e.code}，请检查本路密钥及权限。")
            except Exception:
                status.set("目录读取失败，请检查预设地址和网络，也可以手动填写。")
        win.after(150,done)

    for i in range(3):
        group=[]
        for j,label in enumerate(("接口地址","模型 ID","API Key")):
            ttk.Label(separate,text=f"{i+1} · {label}").grid(row=1+i*3+j,column=0,sticky="w",padx=6,pady=3)
            if j==1:
                entry=ttk.Combobox(separate,width=55,values=["deepseek-reasoner","deepseek-chat","qwen"] if i==1 else [PRESETS[0][1],PRESETS[2][1]])
                ttk.Button(separate,text="查模型",command=lambda i=i:fetch(i)).grid(row=1+i*3+j,column=2,padx=5)
            else:
                entry=ttk.Entry(separate,width=58,show="*" if j==2 else "")
            if j<2:
                entry.insert(0,PRESETS[i][j])
            entry.grid(row=1+i*3+j,column=1,pady=3)
            group.append(entry)
        fields.append(group)
    fields[0][2].focus_set()
    ttk.Button(shared,text="打开官方密钥页",command=lambda:webbrowser.open("https://cloud.siliconflow.cn/account/ak")).grid(sticky="w")
    token=ttk.Entry(shared,show="*",width=62)
    token.grid(sticky="ew",pady=10)
    entries=[]
    for i,name in enumerate(DEFAULTS):
        ttk.Label(shared,text=f"模型 {i+1}   ·   权重 1/3").grid(sticky="w")
        entry=ttk.Entry(shared)
        entry.insert(0,name)
        entry.grid(sticky="ew",pady=4)
        entries.append(entry)
    ttk.Label(panel,text="测试将发送内置方程示例，每个模型请求一次，可能计费。\n请先在平台核对模型权限和价格。正式使用会发送题目和作答。").grid(sticky="w",pady=10)
    status=tk.StringVar(value="等待测试")
    pool=ThreadPoolExecutor(max_workers=1)

    def check():
        try:
            routes=(independent([[x.get() for x in group] for group in fields])
                    if tabs.index("current")==0 else settings(token.get(),[x.get() for x in entries]))
        except ValueError as e:
            status.set(str(e))
            return
        controls=[button,token,*entries,*(x for group in fields for x in group)]
        tabs.tab(1-tabs.index("current"),state="disabled")
        for widget in controls:
            widget.configure(state="disabled")
        status.set("正在并行测试三路，独立接口的网络超时为 180 秒…")
        job=pool.submit(probe,routes)

        def finish():
            if not job.done():
                win.after(150,finish)
                return
            for widget in controls:
                widget.configure(state="normal")
            tabs.tab(1-tabs.index("current"),state="normal")
            try:
                rows=job.result()
            except Exception:
                status.set("测试未完成，请检查网络。")
                return
            report="\n".join(f"模型 {i+1}   {r['status']}   {r['ms']} ms" for i,r in enumerate(rows))
            if not all(r["status"]=="有效" for r in rows):
                status.set(report+"\n未启动。请检查失败项，必要时从平台复制其他对话模型 ID。")
                return
            models.SESSION=routes
            token.delete(0,"end")
            win.destroy()
        win.after(150,finish)

    button=ttk.Button(panel,text="测试三路，通过后打开网页",command=check)
    button.grid(sticky="ew",pady=6)
    ttk.Label(panel,textvariable=status,wraplength=460,foreground="#312bb1").grid(sticky="w")
    win.mainloop()
    pool.shutdown(wait=False,cancel_futures=True)
    if models.SESSION:
        app.init()
        with app.ThreadingHTTPServer(("127.0.0.1",int(os.getenv("EA_ONLINE_PORT","0"))),app.Handler) as server:
            url=f"http://127.0.0.1:{server.server_port}"
            print("3/3 OK",url,"Ctrl+C to stop",flush=True)
            webbrowser.open(url)
            server.serve_forever()


if __name__=="__main__":
    launch()
