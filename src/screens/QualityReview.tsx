import { useEffect, useState } from 'react';
import { request } from '../lib/live';
import { useTask } from '../lib/workflow';
const labels = {
  usefulness: 'Verified reporting usefulness',
  accuracy: 'Accuracy and evidence quality',
  assistance: 'Constructive clarification or resolution help',
  participation: 'Responsible, safe participation',
};
type Field = keyof typeof labels;
export default function QualityReview({ cid, cycle, token }: { cid: string; cycle: number; token: string }) {
  const path = '/officer/cases/' + cid + '/contribution-review',
    headers = { Authorization: 'Bearer ' + token },
    task = useTask();
  const [revision, setRevision] = useState<number | null>(null),
    [scores, setScores] = useState<Partial<Record<Field, number>>>({}),
    [reason, setReason] = useState(''),
    [saved, setSaved] = useState(false);
  const load = () =>
    task.run(async () => {
      const r = await request<{ revision: number; reason?: string } & Partial<Record<Field, number>>>(
        path,
        headers,
      );
      setRevision(r.revision);
      setReason(r.reason || '');
      setScores(
        Object.fromEntries(
          Object.keys(labels)
            .filter((k) => r[k as Field] !== undefined)
            .map((k) => [k, r[k as Field]]),
        ),
      );
    });
  useEffect(() => {
    void load();
  }, [cid, cycle, token]);
  return (
    <details>
      <summary>Review civic contribution quality</summary>
      <p>
        Use the confirmed outcome and documented assistance. A clear text explanation can be sufficient
        evidence. Exclude language, microphone quality, missing GPS and report volume from the assessment.
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void task.run(async () => {
            const r = await request<{ revision: number }>(path, headers, {
              ...scores,
              cycle,
              revision,
              reason,
            });
            setRevision(r.revision);
            setSaved(true);
          });
        }}
      >
        {Object.entries(labels).map(([k, label]) => (
          <label key={k}>
            {label}
            <select
              className="field"
              required
              value={scores[k as Field] ?? ''}
              onChange={(e) => {
                setScores({ ...scores, [k]: e.target.value === '' ? undefined : Number(e.target.value) });
                setSaved(false);
              }}
            >
              <option value="">Choose reviewed rating</option>
              {[
                '0 · No demonstrated contribution',
                '1 · Limited',
                '2 · Useful',
                '3 · Strong',
                '4 · Exceptional',
              ].map((v, i) => (
                <option value={i} key={v}>
                  {v}
                </option>
              ))}
            </select>
          </label>
        ))}
        <label>
          Review evidence and reason
          <textarea
            className="field"
            required
            minLength={10}
            maxLength={400}
            value={reason}
            onChange={(e) => {
              setReason(e.target.value);
              setSaved(false);
            }}
          />
        </label>
        <button disabled={task.busy || revision === null}>Save reviewed assessment</button>
        {saved && <p role="status">Contribution review saved.</p>}
        {task.error && (
          <p role="alert">
            {task.error}{' '}
            <button type="button" onClick={load}>
              Reload review
            </button>
          </p>
        )}
      </form>
    </details>
  );
}
