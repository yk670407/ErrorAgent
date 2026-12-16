"""ErrorAgent local, single-machine teaching application."""
import json
import os
import re
import sqlite3
import sys
import time
import webbrowser
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from core import SKILLS, K, normalize, recommend, exercise, update, equal
from models import EXAMPLES, configs, diagnose

ROOT=Path(__file__).resolve().parent
DB=ROOT/"progress.db"


def init():
    with closing(sqlite3.connect(DB)) as db:
        db.execute("CREATE TABLE IF NOT EXISTS profiles(code TEXT PRIMARY KEY,rev INTEGER,state TEXT)")


def read(db,code):
    row=db.execute("SELECT state FROM profiles WHERE code=?",(code,)).fetchone()
    return json.loads(row[0]) if row else dict(rev=0,scores=[100]*K,history=[],plans=[],queue=[],
                                               cursor=0,serial=0,draft=None,feedback=[])


def text(d,key,limit=1200,required=False):
    s=d.get(key,"")
    if not isinstance(s,str) or len(s)>limit or (required and not s.strip()):
        raise ValueError("请完整填写，并检查输入长度。")
    return s.strip()


def plan(s,d):
    errors=[e["p"] for e in s["history"][s["cursor"]:] if e["p"]]
    n=d.get("n",6)
    alpha=d.get("alpha",.5)
    if type(n)!=int or type(alpha) not in (int,float):
        raise ValueError("计划参数无效")
    return recommend(s["scores"],errors,n,alpha)


def record(s,item,k=None):
    before=s["scores"]
    after=update(before,item["p"],k if item["correct"] else None)
    s["scores"]=after
    s["history"].append(dict(item,before=before,after=after,target=k,at=time.time()))


def change(s,d):
    action=d["action"]
    if action=="analyze":
        data={k:text(d,k,1200 if k in ("stem","work") else 80,k!="key")
              for k in ("stem","work","answer","key")}
        equal(data["answer"],data["answer"])
        if data["key"]:
            equal(data["key"],data["key"])
        s["draft"]=diagnose(data)
    elif action=="discard" and s["draft"]:
        s["draft"]=None
    elif action=="confirm" and s["draft"]:
        item=s["draft"]
        if not item["correct"]:
            if d.get("manual") or item["p"] is None:
                p=d.get("p")
                if not isinstance(p,list) or len(p)!=K:
                    raise ValueError("请选择错因")
                item.update(original=item["p"],p=normalize(p),source="人工标注",
                            issue=text(d,"issue",1200,True))
        record(s,item)
        s["draft"]=None
    elif action=="generate" and not s["queue"]:
        batch=plan(s,d)
        s["plans"].append(dict(batch,at=time.time(),start=len(s["history"])))
        s["cursor"]=len(s["history"])
        # Interleave the largest remaining quotas, with stable tie breaking.
        counts=batch["counts"].copy()
        while sum(counts):
            k=max(range(K),key=counts.__getitem__)
            counts[k]-=1
            s["serial"]+=1
            task=exercise(k,s["serial"])
            while any(h["stem"]==task["stem"] for h in s["history"]):
                s["serial"]+=1
                task=exercise(k,s["serial"])
            s["queue"].append(task)
    elif action=="solve" and s["queue"]:
        task=s["queue"][0]
        answer=text(d,"answer",80,True)
        equal(answer,answer)
        item=diagnose(dict(stem=task["stem"],answer=answer,work=text(d,"work"),key=task["key"]),task)
        record(s,item,task["k"])
        s["queue"].pop(0)
    elif action=="feedback":
        ratings=d["ratings"]
        if not isinstance(ratings,list) or len(ratings)!=3 or not all(type(v)==int and 1<=v<=5 for v in ratings):
            raise ValueError("请完成三项评分")
        s["feedback"].append(dict(ratings=ratings,comment=text(d,"comment",1200,True),at=time.time()))
    else:
        raise ValueError("操作已过期，请刷新页面。")


def public(s):
    queue=s["queue"]
    return dict(s,queue=[dict(stem=t["stem"],k=t["k"]) for t in queue],
                skills=SKILLS,models=len(configs()),examples=EXAMPLES,
                preview=plan(s,{}))


def api(d):
    code=text(d,"code",20,True)
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,20}",code):
        raise ValueError("代号限 1–20 位英文字母、数字、下划线或短横线。")
    with closing(sqlite3.connect(DB)) as db:
        s=read(db,code)
        if d["action"]=="state":
            return public(s)
        if d.get("rev")!=s["rev"]:
            raise ValueError("进度已改变，请刷新后重试。")
        if d["action"]=="preview":
            return plan(s,d)
        change(s,d)
        db.execute("BEGIN IMMEDIATE")
        if read(db,code)["rev"]!=s["rev"]:
            raise ValueError("进度已改变，请刷新后重试。")
        s["rev"]+=1
        db.execute("INSERT OR REPLACE INTO profiles VALUES(?,?,?)",(code,s["rev"],json.dumps(s,allow_nan=False)))
        db.commit()
        return public(s)


class Handler(BaseHTTPRequestHandler):
    def send(self,body,status=200,mime="application/json"):
        if not isinstance(body,bytes):
            body=json.dumps(body,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        assets={"/":("index.html","text/html"),"/ui.js":("ui.js","text/javascript"),
                "/style.css":("style.css","text/css")}
        if self.path not in assets:
            return self.send({},404)
        name,mime=assets[self.path]
        self.send((ROOT/name).read_bytes(),mime=mime)

    def do_POST(self):
        try:
            size=int(self.headers.get("Content-Length",0))
            if (self.path!="/api" or self.headers.get_content_type()!="application/json"
                    or not 0<size<=32000 or self.headers.get("Host")!=f"127.0.0.1:{self.server.server_port}"):
                return self.send({},400)
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict):
                raise ValueError("请求无效")
            result=api(data)
        except (KeyError,TypeError,OverflowError):
            return self.send({"error":"输入格式无效"},400)
        except ValueError as e:
            return self.send({"error":str(e)},400)
        self.send(result)


if __name__=="__main__":
    init()
    server=ThreadingHTTPServer(("127.0.0.1",int(os.getenv("EA_PORT","8787"))),Handler)
    url=f"http://127.0.0.1:{server.server_port}"
    print("ErrorAgent",url,"models:",len(configs()),flush=True)
    if "--open" in sys.argv:
        webbrowser.open(url)
    server.serve_forever()
