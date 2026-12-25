# Predictive Competency Intelligence

## Local demo on Windows

Use Python 3.12 and Node 24. From the repository root in PowerShell, skip environment creation if .venv already exists. The demo lock contains the local packages used for training and testing.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r backend/requirements-demo.txt
.venv\Scripts\python backend/train.py
.venv\Scripts\python -m unittest discover -s backend -v
.venv\Scripts\python backend/app.py
```

Training is optional when the trusted local backend/competency.joblib is present. Never load a joblib file from an untrusted source. Training requires backend/datasets/assistments.csv and stops if absent. Restart Flask after replacing the model. Without it, historical scores guide practice and difficulty. Flask initializes the schema on startup. Do not seed over an existing database.

For live generation, set GROQ_API_KEY in backend/.env. Set GEMINI_API_KEY for embedding retrieval and SECRET_KEY to a long random private value for stable session signing. Keep secrets out of Git and Vite. Without SECRET_KEY, tokens expire on process restart. Login tokens last 24 hours and quiz tickets last four hours. Sign out and back in after expiration. This is a local demo. Legacy endpoints such as profiles and notes still accept IDs without session checks. Review access control before public deployment.

In another terminal from the repository root run

```powershell
Set-Location frontend
npm.cmd ci
$env:VITE_API_URL="http://127.0.0.1:5000"
npm.cmd run build
npm.cmd run dev
```

1. Open Vite's local URL. Register a demo learner or log in again to obtain a signed session.
2. On Dashboard, expand Model benchmark. A new learner has no predicted percentage.
3. Open Adaptive Quiz, choose Official Statistics, Adaptive, five questions. Submit answers. The results use the signed quiz key and show a next-attempt estimate if available.
4. Return to Dashboard. Inspect AI Competency Intelligence, question counts, weak skills and practice. Open Recommendations. A probability below 70% boosts courses tagged with matching or related skills. A boost need not change the top three.
5. Repeat the same adaptive subject. Below 50% the engine selects Beginner. Below 70% it caps Advanced at Intermediate. Otherwise the prior score rule applies. Manual selection remains available.

## Data and evaluation

Inspected 525,534 rows. Used user_id, order_id, skill_id and correct. Excluded untagged rows. Kept the lowest tagged skill per learner/order, counting repeated tags only once. Retained original and scaffold questions. This loses secondary tags. Sorted by learner and order_id as the chronology proxy. Never used attempt_count, answer fields, hints, timing or future outcomes.

For each question compute accuracy over the previous ten observations, skill accuracy, skill and overall counts, overall accuracy, and current correct and incorrect streaks before updating state. Unseen skills use prior overall accuracy, initially 0.5. Evaluation updates held-out histories only after each prediction. It measures sequential next-question outcomes, including cold starts. The baseline uses prior learner accuracy or training prevalence at first contact.

Seed 42. Split by learner into 2,664 training, 666 validation and 833 test learners. Select the lowest validation Brier score and retain that fitted classifier. All six test metrics are interaction-weighted. Classification uses probability >= 0.5 for correct. See [benchmark.json](backend/benchmark.json) for exact scores, sample counts and CSV digest. Charts show [accuracy](backend/accuracy.svg), [precision](backend/precision.svg), [recall](backend/recall.svg), [F1](backend/f1.svg), [ROC-AUC](backend/roc_auc.svg) and [Brier](backend/brier.svg).

ASSISTments is school-learning data. Official-statistics validation remains pending. The model uses performance history, without item difficulty or content. Live subjects approximate skills. The app requires five logged questions overall and three per displayed skill. These thresholds are demo safeguards, not calibrated confidence intervals. Old aggregate scores remain unchanged, including any historically mis-scaled scores. No past question labels are inferred.

## API

Login and registration return a token. Send Authorization Bearer credentials to GET /api/competency/prediction and both quiz POST routes. The prediction route derives identity from the token. POST /api/quiz/generate returns quiz_token. POST /api/quiz/attempt accepts that ticket and answers, an ordered array of zero-based option indices with null for unanswered questions. Unanswered counts as incorrect. Score-only clients must upgrade. Duplicate submissions roll back. The new question_history table stores outcomes in quiz display order at submission time. It does not store text, notes or learner answers. The client still receives answers for review, so this is unsuitable as a secure examination platform.

Tests use temporary SQLite databases and mock generation. They require no external keys. Production retrieval and generation need live credentials.
