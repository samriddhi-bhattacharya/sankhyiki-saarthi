from pathlib import Path
from history import History

MODEL = REPORT = None
try:
    import joblib
    MODEL, REPORT = joblib.load(Path(__file__).with_name("competency.joblib"))
except Exception:
    # Optional local artifact. Rules must also work without sklearn installed.
    pass


def competency(subject):
    name = subject.lower()
    groups = [
        (("official", "government statistics"), "Official Statistics"),
        (("probability", "sampling"), "Probability & Sampling"),
        (("interpret", "data analysis"), "Data Interpretation"),
        (("visual", "chart", "graph"), "Data Visualization"),
        (("quality", "metadata"), "Data Quality & Metadata"),
        (("stat",), "Statistical Methods"),
    ]
    return next((label for keys, label in groups if any(k in name for k in keys)), subject)


def predict(conn, user_id):
    history = History()
    for skill, outcome in conn.execute(
            "SELECT skill, correct FROM question_history WHERE user_id=? ORDER BY id",
            (user_id,)):
        history.observe(skill, outcome)
    scores = dict(conn.execute("SELECT competency, score FROM competencies WHERE user_id=?",
                               (user_id,)).fetchall())
    eligible = [s for s, (n, _) in history.skills.items() if n >= 3 and history.total >= 5]
    probabilities = {}
    status = "cold_start" if MODEL is not None else "unavailable"
    if MODEL is not None and eligible:
        try:
            values = MODEL.predict_proba([history.features(s) for s in eligible])[:, 1]
            probabilities = dict(zip(eligible, map(float, values)))
            status = "model"
        except Exception:
            status = "unavailable"
    skills = []
    for s in scores.keys() | history.skills.keys():
        p = probabilities.get(s)
        score = scores.get(s, 0)
        skills.append(dict(skill=s, probability=p, score=score,
                           attempts=history.skills.get(s, (0,))[0],
                           weak=(p < .7 if p is not None else score < 70)))
    skills.sort(key=lambda s: (s["probability"] if s["probability"] is not None
                               else s["score"]/100, s["skill"]))
    return dict(status=status, questions=history.total, skills=skills,
                benchmark=REPORT, probabilities=probabilities)


def risk_bonus(probabilities, tags):
    aliases = {"Statistical Methods": "Statistical Reasoning",
               "Official Statistics": "Statistical Reasoning",
               "Probability & Sampling": "Statistical Reasoning",
               "Data Quality & Metadata": "Data Analysis",
               "Data Interpretation": "Data Analysis"}
    risks = [(p, s) for s, p in probabilities.items()
             if p < .7 and (s in tags or aliases.get(s) in tags)]
    if not risks:
        return 0, None
    p, skill = min(risks)
    return round(40 * (1-p)), skill
