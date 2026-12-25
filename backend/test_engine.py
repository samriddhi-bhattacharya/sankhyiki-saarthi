import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
import intelligence
from history import History


class UnitTests(unittest.TestCase):
    def test_features(self):
        h = History()
        self.assertEqual(h.features("A"), [.5, .5, 0, 0, .5, 0, 0])
        h.observe("A", 1)
        h.observe("B", 0)
        self.assertEqual(h.features("A"), [.5, 1, 1, 2, .5, 0, 1])
        for _ in range(10):
            h.observe("B", 1)
        self.assertEqual(h.features("B"), [1, 10/11, 11, 12, 11/12, 10, 0])

    def test_order_and_groups(self):
        from train import examples, split, np
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "fixture.csv"
            path.write_text("user_id,order_id,skill_id,correct\n"
                            "1,20,1,0\n1,10,2,1\n1,10,1,1\n2,5,1,0\n")
            rows = list(examples(path))
            self.assertEqual(len(rows), 3)
            self.assertEqual(rows[1][2:], [1, 1, 1, 1, 1, 1, 0])
            self.assertEqual(rows[2][2:], History().features(1))
            users = np.repeat(np.arange(30), 3)
            train, test = split(np.arange(len(users)), users, .2)
            self.assertFalse(set(users[train]) & set(users[test]))

    def test_mapping(self):
        skill = intelligence.competency("Official Statistics")
        self.assertEqual(skill, "Official Statistics")
        self.assertGreater(intelligence.risk_bonus({skill: .3}, ["Statistical Reasoning"])[0], 0)
        self.assertEqual(intelligence.risk_bonus({skill: .8}, ["Statistical Reasoning"])[0], 0)


class Integration(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(patch.object(database, "DB_PATH", Path(folder.name)/"test.db"))
        database.init_db()
        import app
        self.app = app
        self.client = app.app.test_client()
        self.credentials = dict(name="Test", email="test@example.org", password="testing")
        result = self.client.post("/api/register", json=self.credentials)
        self.assertEqual(result.status_code, 200, result.data)
        login = self.client.post("/api/login", json=self.credentials).json
        self.assertNotIn("password", login["user"])
        self.headers = {"Authorization": "Bearer " + login["token"]}
        self.url = "/api/competency/prediction"
        self.question = dict(question="One plus one?", options=["2","3","4","5"], answer="2")

    def generate(self, difficulty="Adaptive"):
        with patch.object(self.app, "call_gemini",
                          return_value=json.dumps({"questions":[self.question]*5})):
            return self.client.post("/api/quiz/generate", headers=self.headers,
                                    json=dict(user_id=1, difficulty=difficulty, subject="Statistics"))

    def test_workflow(self):
        database.init_db()
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.assertEqual(self.client.get(self.url, headers=self.headers).json["skills"], [])
        quiz = self.generate()
        self.assertEqual(quiz.status_code, 200, quiz.data)
        body = dict(quiz_token=quiz.json["quiz_token"], answers=[0,1,1,1,None], score=100)
        def submit(**extra):
            return self.client.post("/api/quiz/attempt", headers=self.headers, json={**body, **extra})
        self.assertEqual(submit(user_id=2).status_code, 401)
        self.assertEqual(submit(answers=[0]).status_code, 400)
        result = submit()
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(result.json["score"], 20)
        self.assertEqual(submit().status_code, 409)
        data = self.client.get(self.url+"?user_id=2", headers=self.headers).json
        self.assertEqual(data["questions"], 5)
        self.assertEqual(data, result.json["prediction"])
        if intelligence.MODEL is not None:
            self.assertEqual(data["status"], "model")
            self.assertTrue(0 <= data["skills"][0]["probability"] <= 1)
            self.assertEqual(data["benchmark"], json.loads(Path(__file__).with_name("benchmark.json").read_text()))
        for label, level in zip(("Easy", "Medium", "Hard"), ("Beginner", "Intermediate", "Advanced")):
            self.assertEqual(self.generate(label).json["difficulty"], level)
        with patch.object(self.app, "predict", return_value={"probabilities": {"Statistical Methods": .4}}):
            conn = database.get_db()
            conn.execute("UPDATE quiz_attempts SET score=90")
            conn.commit()
            self.assertEqual(self.generate().json["difficulty"], "Beginner")
            conn.execute("UPDATE quiz_attempts SET score=20")
            conn.commit()
            conn.close()
        for route in ["/api/dashboard/1", "/api/recommendations?user_id=1"]:
            response = self.client.get(route, headers=self.headers)
            self.assertEqual(response.status_code, 200, response.data)
            self.assertNotIn(b"password", response.data)
        with patch.object(intelligence, "MODEL", None):
            fallback = self.client.get(self.url, headers=self.headers).json
            self.assertEqual(fallback["status"], "unavailable")
            self.assertIsNone(fallback["skills"][0]["probability"])
            self.assertEqual(self.generate().json["difficulty"], "Beginner")

    def test_legacy_account(self):
        conn = database.get_db()
        conn.execute("INSERT INTO users(name,email,password) VALUES ('Legacy','old','prior')")
        conn.execute("INSERT INTO quiz_attempts(user_id,subject,score) VALUES (2,'Math',83)")
        conn.commit()
        database.init_db()
        result = self.client.post("/api/login", json=dict(email="old", password="prior"))
        self.assertEqual(result.status_code, 200)
        self.assertNotEqual(conn.execute("SELECT password FROM users WHERE id=2").fetchone()[0], "prior")
        self.assertEqual(conn.execute("SELECT score FROM quiz_attempts").fetchone()[0], 83)
        conn.close()
        other = {"Authorization": "Bearer " + result.json["token"]}
        response = self.client.post("/api/quiz/attempt", headers=other,
                                    json=dict(quiz_token=self.generate().json["quiz_token"]))
        self.assertEqual(response.status_code, 403)

    def test_provider_configuration(self):
        with tempfile.TemporaryDirectory() as folder:
            env = Path(folder) / ".env"
            with patch.object(self.app, "ENV_FILE", env), patch.dict(
                    self.app.os.environ, {"GROQ_API_KEY": "", "GEMINI_API_KEY": "process"}):
                self.assertFalse(self.app.provider_key("GROQ_API_KEY"))
                env.write_text("GROQ_API_KEY=local\nGEMINI_API_KEY=file", encoding="utf-8-sig")
                self.assertEqual(self.app.provider_key("GROQ_API_KEY"), "local")
                self.assertEqual(self.app.provider_key("GEMINI_API_KEY"), "process")

    def test_validation(self):
        self.question["question"] = " "
        self.assertFalse(self.generate().json["success"])
        self.question.update(question="Choose one", options=["2","a"," A ","4"])
        self.assertFalse(self.generate().json["success"])
