import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from ai_resume_screener.demo_data import DEMO_JOB_DESCRIPTION, DEMO_RESUMES
from ai_resume_screener.server import make_handler
from ai_resume_screener.store import ScreeningStore


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = ScreeningStore()
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(cls.store))
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.store.close()

    def url(self, path):
        return f"http://127.0.0.1:{self.port}{path}"

    def get(self, path):
        with urllib.request.urlopen(self.url(path), timeout=5) as response:
            return response.status, response.headers.get_content_type(), response.read().decode()

    def post(self, path, payload):
        request = urllib.request.Request(
            self.url(path),
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, response.read().decode()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read().decode()

    def test_dashboard_served(self):
        status, content_type, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertEqual(content_type, "text/html")
        self.assertIn("AI Resume Screener", body)

    def test_health(self):
        status, _ct, body = self.get("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["status"], "ok")

    def test_demo_endpoint(self):
        status, _ct, body = self.get("/api/demo")
        data = json.loads(body)
        self.assertEqual(status, 200)
        self.assertEqual(len(data["resumes"]), 3)
        self.assertIn("fictional", data["note"])

    def test_demo_rankings_endpoint(self):
        status, _ct, body = self.get("/api/rankings")
        ranking = json.loads(body)["ranking"]
        self.assertEqual(status, 200)
        self.assertEqual(ranking[0]["candidate_id"], "demo-candidate-a")

    def test_score_endpoint(self):
        status, body = self.post("/api/score", {
            "jd_text": DEMO_JOB_DESCRIPTION,
            "resume_text": DEMO_RESUMES[0][1],
            "candidate_id": "demo-candidate-a",
        })
        data = json.loads(body)
        self.assertEqual(status, 200)
        self.assertGreaterEqual(data["total_score"], 75)
        self.assertIn("Python", data["matched_skills"])

    def test_score_validation_error(self):
        status, body = self.post("/api/score", {"jd_text": "Python role"})
        self.assertEqual(status, 400)
        self.assertIn("resume_text", json.loads(body)["error"])

    def test_rank_endpoint(self):
        status, body = self.post("/api/rank", {
            "jd_text": DEMO_JOB_DESCRIPTION,
            "resumes": [{"candidate_id": cid, "text": text} for cid, text in DEMO_RESUMES],
        })
        ranking = json.loads(body)["ranking"]
        self.assertEqual(status, 200)
        self.assertEqual([r["candidate_id"] for r in ranking],
                         ["demo-candidate-a", "demo-candidate-b", "demo-candidate-c"])

    def test_export_csv_endpoint(self):
        status, body = self.post("/api/export", {
            "jd_text": DEMO_JOB_DESCRIPTION,
            "resumes": [{"candidate_id": cid, "text": text} for cid, text in DEMO_RESUMES],
            "format": "csv",
        })
        self.assertEqual(status, 200)
        self.assertIn("candidate_id", body.splitlines()[0])

    def test_export_bad_format(self):
        status, _body = self.post("/api/export", {
            "jd_text": DEMO_JOB_DESCRIPTION,
            "resumes": [{"candidate_id": "x", "text": "Python"}],
            "format": "xml",
        })
        self.assertEqual(status, 400)

    def test_unknown_route_404(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/api/nope")
        self.assertEqual(ctx.exception.code, 404)

    def test_store_rankings_after_scoring(self):
        self.post("/api/score", {
            "jd_text": DEMO_JOB_DESCRIPTION,
            "resume_text": DEMO_RESUMES[1][1],
            "candidate_id": "stored-candidate",
        })
        status, _ct, body = self.get("/api/rankings?source=store")
        self.assertEqual(status, 200)
        ids = [row["candidate_id"] for row in json.loads(body)["screenings"]]
        self.assertIn("stored-candidate", ids)


if __name__ == "__main__":
    unittest.main()
