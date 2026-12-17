import json
import unittest
from io import BytesIO
from urllib.error import HTTPError
from unittest.mock import patch
import online
import models


class OnlineTests(unittest.TestCase):
    def test_catalog(self):
        routes=online.independent([(base,name,"dummy-secret") for base,name in online.PRESETS])
        self.assertEqual(routes[1]["url"],"https://models.sjtu.edu.cn/api/v1/chat/completions")
        self.assertEqual(routes[1]["timeout"],180)
        def reply(req,timeout):
            self.assertEqual(req.full_url,"https://api.ofox.ai/v1/models")
            self.assertEqual(req.get_header("Authorization"),"Bearer dummy-secret")
            return BytesIO(b'{"data":[{"id":"chat"},{"id":"image","supported_endpoints":["/images"]}]}')
        with patch("urllib.request.urlopen",reply):
            self.assertEqual(online.available(routes[0]["url"],"dummy-secret"),["chat"])
            with self.assertRaises(ValueError):
                online.available("https://other.invalid","dummy-secret")

    def test_independent(self):
        inputs=[("https://a.invalid","A","test-secret-A"),
                ("https://b.invalid/api/v3","B","test-secret-B"),
                ("https://c.invalid/v1/chat/completions","C","test-secret-C")]
        configs=online.independent(inputs)
        self.assertEqual([c["url"] for c in configs],[
            "https://a.invalid/v1/chat/completions","https://b.invalid/api/v3/chat/completions",
            "https://c.invalid/v1/chat/completions"])
        def reply(req,timeout):
            model=json.loads(req.data)["model"]
            self.assertEqual(req.get_header("Authorization"),"Bearer test-secret-"+model)
            self.assertEqual(req.host,model.lower()+".invalid")
            self.assertNotIn("Authorization",req.headers)
            obj=dict(key="5",solution="解法",issue="分配律",p=[1,0,0,0,0,0])
            return BytesIO(json.dumps(dict(choices=[dict(message=dict(content=json.dumps(obj)))])).encode())
        with patch("urllib.request.urlopen",reply):
            results=online.probe(configs)
        self.assertEqual([x["status"] for x in results],["有效"]*3)
        self.assertNotIn("test-secret",str(results))
        with self.assertRaises(ValueError):
            online.independent([("http://a.invalid","A","test-secret-A"),*inputs[1:]])

    def test_routes(self):
        with self.assertRaises(ValueError):
            online.settings("",online.DEFAULTS)
        with self.assertRaises(ValueError):
            online.settings("dummy",["a","b","a"])

    def test_three_models(self):
        routes=online.settings("dummy-secret",online.DEFAULTS)
        def reply(req,timeout):
            self.assertEqual(req.full_url,online.URL)
            self.assertEqual(req.get_header("Authorization"),"Bearer dummy-secret")
            request=json.loads(req.data)
            self.assertNotIn("dummy-secret",str(request))
            self.assertNotIn("p",json.loads(request["messages"][1]["content"]))
            i=online.DEFAULTS.index(request["model"])
            obj=dict(key=5,solution="解法",issue="分配律",p=[int(j==i) for j in range(6)])
            body="```json\n"+json.dumps(obj)+"\n```"
            return BytesIO(json.dumps(dict(choices=[dict(message=dict(content=body))])).encode())
        with patch("urllib.request.urlopen",reply),patch.object(models,"SESSION",routes):
            self.assertEqual([x["status"] for x in online.probe(routes)],["有效"]*3)
            result=models.diagnose({k:models.EXAMPLES[0][k] for k in ("stem","work","key","answer")})
            self.assertEqual(result["p"],[1/3]*3+[0]*3)
            self.assertNotIn("dummy-secret",str(result))

    def test_auth_error(self):
        routes=online.settings("dummy-secret",online.DEFAULTS)
        with patch("urllib.request.urlopen",side_effect=HTTPError(online.URL,401,"error",{},None)):
            self.assertEqual(online.probe(routes)[0]["status"],"密钥无效")
