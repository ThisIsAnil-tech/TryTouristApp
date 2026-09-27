import {useQuery,useMutation,useQueryClient} from '@tanstack/react-query';
import {getExperiments} from '../api/experiments';
import {api} from '../api/client';

type Experiment = {
	experiment_no: number;
	name: string;
	measures: string;
	compare_with: string;
	figure: string;
	record_count: number;
	latest_run: {
		run_id: string;
		status: string;
		summary_metrics: Record<string, number>;
		baseline_metrics: Record<string, number>;
		notes?: string;
		started_at: string;
	} | null;
};

export default function Experiments(){
	const q=useQuery<Experiment[]>({queryKey:['experiments'],queryFn:getExperiments});
	const qc=useQueryClient();
	const run=useMutation({mutationFn:(n:number)=>api(`/experiments/admin/${n}/run`,{method:'POST'}),onSuccess:()=>qc.invalidateQueries({queryKey:['experiments']})});
	return <>
		<div className="topbar"><div><h1>Research Experiments</h1><div className="muted">Run status and metrics are read from MongoDB. No results are generated without submitted data.</div></div></div>
		{q.isLoading&&<p>Loading experiments...</p>}
		{q.error&&<p className="error">{String(q.error)}</p>}
		{run.error&&<p className="error">{String(run.error)}</p>}
		{q.data&&<div className="card"><table className="table"><thead><tr><th># / Experiment</th><th>Measures</th><th>Compare with</th><th>Figure / table</th><th>MongoDB data</th><th>Latest run</th><th>Results</th><th></th></tr></thead>
			<tbody>{q.data.map((experiment)=><tr key={experiment.experiment_no}>
				<td><strong>{String(experiment.experiment_no).padStart(2,'0')}</strong><br/>{experiment.name}</td>
				<td>{experiment.measures}</td><td>{experiment.compare_with}</td><td>{experiment.figure}</td>
				<td>{experiment.record_count} records</td>
				<td>{experiment.latest_run?.status ?? 'Not run'}{experiment.latest_run?.started_at&&<><br/><small>{new Date(experiment.latest_run.started_at).toLocaleString()}</small></>}{experiment.latest_run?.notes&&<><br/><small>{experiment.latest_run.notes}</small></>}</td>
				<td>{experiment.latest_run?.summary_metrics&&Object.keys(experiment.latest_run.summary_metrics).length>0?<pre style={{whiteSpace:'pre-wrap'}}>{JSON.stringify({measured:experiment.latest_run.summary_metrics,baseline:experiment.latest_run.baseline_metrics},null,2)}</pre>:'No measured results'}</td>
				<td><button className="btn secondary" onClick={()=>run.mutate(experiment.experiment_no)} disabled={run.isPending}>Run</button></td>
			</tr>)}</tbody></table></div>}
	</>;
}
