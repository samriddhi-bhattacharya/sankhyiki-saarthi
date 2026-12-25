import { useEffect, useState } from "react";
import { API_BASE, authHeaders } from "../config";

export default function Intelligence({ onNavigate }) {
  const [data, setData] = useState(null);
  useEffect(() => {
    const controller = new AbortController();
    fetch(API_BASE + "/api/competency/prediction", {
      headers: authHeaders(), signal: controller.signal,
    }).then(async response => {
      if (!response.ok) throw new Error();
      setData(await response.json());
    }).catch(() => {
      if (!controller.signal.aborted) setData({ error: true });
    });
    return () => controller.abort();
  }, []);

  const weak = data?.skills?.filter(s => s.weak) ?? [];
  const estimates = data?.skills?.filter(s => s.probability !== null) ?? [];
  const practice = weak[0]?.skill ?? estimates[0]?.skill;
  const report = data?.benchmark;
  return (
    <section className="mt-4 rounded-[20px] bg-[#003049] p-5 text-xs leading-5 text-[#FDF0D5]">
      <h2 className="font-mogilte text-[23px] leading-7">AI Competency Intelligence</h2>
      {!data ? <p>Reading assessment history…</p> : data.error ?
        <p>Estimates unavailable. Check your connection or sign in again.</p> : <>
        <div className="my-4 grid gap-4 sm:grid-cols-2">
          <div>
            <h3 className="mb-1 text-[#FFB703]">Predicted next-attempt success</h3>
            {estimates.map(s => <div key={s.skill} className="mb-2">
              <div className="flex justify-between gap-3">
                <span>{s.skill} · {s.attempts} questions</span>
                <strong>{Math.round(s.probability * 100)}%</strong>
              </div>
              <div className="mt-1 h-1 rounded-full bg-white/15">
                <div className="h-full rounded-full bg-[#FFB703]" style={{width: s.probability * 100 + "%"}} />
              </div>
            </div>)}
            {!estimates.length && <p>{data.status === "unavailable"
              ? "Model unavailable. Using quiz scores for guidance."
              : `Complete 5 questions overall and 3 in one competency. You have completed ${data.questions} overall.`}</p>}
          </div>
          <div>
            <h3 className="text-[#FFB703]">Weak competencies</h3>
            <p>{weak.map(s => s.skill + (s.probability === null ? " (quiz score)" : "")).join(", ") || "No gaps identified yet."}</p>
            <p className="mt-2">Recommended practice · {practice ? "Try an adaptive quiz in " + practice : "Take a short diagnostic quiz"}.</p>
            <button onClick={() => onNavigate("AdaptiveQuiz")} className="mt-2 rounded-full bg-[#FFB703] px-4 py-1.5 font-semibold text-[#003049]">Start practice →</button>
          </div>
        </div>
        <p className="text-[#FDF0D5]/80">Estimates are less reliable with short histories and do not account for question difficulty. Gaps use a 70% threshold, using quiz scores when estimates are unavailable. ASSISTments is school-learning data. Official-statistics validation remains pending.</p>
        <details className="mt-3 border-t border-white/20 pt-2">
          <summary className="cursor-pointer text-[#FFB703]">Model benchmark</summary>
          {report ? <>
            <p className="my-2">{report.selected} · {report.version} · {report.dataset} · {report.splits.test.learners} held-out learners</p>
            <div className="overflow-x-auto">
              <table className="w-full whitespace-nowrap text-right text-xs">
                <thead><tr>{["Model", "Accuracy", "Precision", "Recall", "F1", "ROC-AUC", "Brier"].map(x =>
                  <th className="p-2 first:text-left" key={x}>{x}</th>)}</tr></thead>
                <tbody>{Object.entries(report.metrics).map(([name, values]) =>
                  <tr key={name} className={name === report.selected ? "bg-white/10 text-[#FFB703]" : ""}>
                    <td className="p-2 text-left">{name}</td>
                    {["accuracy","precision","recall","f1","roc_auc","brier"].map(k =>
                      <td className="p-2 tabular-nums" key={k}>{values[k].toFixed(4)}</td>)}
                  </tr>)}</tbody>
              </table>
            </div>
            <p>Selected by lowest validation Brier score. Table shows independent test results. Lower Brier is better.</p>
          </> : <p>Benchmark unavailable.</p>}
        </details>
      </>}
    </section>
  );
}
