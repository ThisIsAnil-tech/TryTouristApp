import {useQuery,useMutation,useQueryClient} from '@tanstack/react-query';
import {getExperimentRuns, getExperiments} from '../api/experiments';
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

type ExperimentRun = {
	run_id: string;
	experiment_no: number;
	name: string;
	status: string;
	model_version?: string | null;
	dataset_version?: string | null;
	summary_metrics: Record<string, unknown>;
	baseline_metrics: Record<string, unknown>;
	notes?: string;
	started_at: string;
	completed_at?: string | null;
};

function metricsText(run: ExperimentRun) {
	if (Object.keys(run.summary_metrics ?? {}).length === 0) return 'No measured metrics';
	return JSON.stringify({measured:run.summary_metrics,baseline:run.baseline_metrics ?? {}},null,2);
}

export default function Experiments(){
	const q=useQuery<Experiment[]>({queryKey:['experiments'],queryFn:getExperiments});
	const runsQuery=useQuery<ExperimentRun[]>({queryKey:['experimentRuns'],queryFn:getExperimentRuns});
	const qc=useQueryClient();
	const run=useMutation<ExperimentRun,Error,number>({
		mutationFn:(n:number)=>api(`/experiments/admin/${n}/run`,{method:'POST'}),
		onSuccess:async()=>{
			await Promise.all([
				qc.invalidateQueries({queryKey:['experiments']}),
				qc.invalidateQueries({queryKey:['experimentRuns']}),
			]);
		},
	});
	return <>
		<div className="topbar"><div><h1>Research Experiments</h1><div className="muted">Run status and metrics are read from MongoDB. No results are generated without submitted data.</div></div></div>
		{q.isLoading&&<p>Loading experiments...</p>}
		{q.error&&<p className="error">{String(q.error)}</p>}
		{run.error&&<p className="error">{String(run.error)}</p>}
		{run.data&&<div className="card" role="status">
			<strong>Run {run.data.status}</strong>
			<div>{run.data.status==='not_ready'
				? 'This attempt is saved, but there is not enough matching real observation data to calculate metrics yet.'
				: `Run ${run.data.run_id} was saved to the research database.`}</div>
			{run.data.notes&&<div className="muted">{run.data.notes}</div>}
			{Object.keys(run.data.summary_metrics??{}).length>0&&<pre style={{whiteSpace:'pre-wrap'}}>{metricsText(run.data)}</pre>}
		</div>}
		{q.data&&<div className="card"><table className="table"><thead><tr><th># / Experiment</th><th>Measures</th><th>Compare with</th><th>Figure / table</th><th>MongoDB data</th><th>Latest run</th><th>Results</th><th></th></tr></thead>
			<tbody>{q.data.map((experiment)=><tr key={experiment.experiment_no}>
				<td><strong>{String(experiment.experiment_no).padStart(2,'0')}</strong><br/>{experiment.name}</td>
				<td>{experiment.measures}</td><td>{experiment.compare_with}</td><td>{experiment.figure}</td>
				<td>{experiment.record_count} records</td>
				<td>{experiment.latest_run?.status ?? 'Not run yet'}{experiment.latest_run?.started_at&&<><br/><small>{new Date(experiment.latest_run.started_at).toLocaleString()}</small></>}{experiment.latest_run?.notes&&<><br/><small>{experiment.latest_run.notes}</small></>}</td>
				<td>{experiment.latest_run?.summary_metrics&&Object.keys(experiment.latest_run.summary_metrics).length>0?<pre style={{whiteSpace:'pre-wrap'}}>{JSON.stringify({measured:experiment.latest_run.summary_metrics,baseline:experiment.latest_run.baseline_metrics},null,2)}</pre>:'No measured results'}</td>
				<td><button className="btn secondary" onClick={()=>run.mutate(experiment.experiment_no)} disabled={run.isPending}>{run.isPending?'Running...':'Run analysis'}</button></td>
			</tr>)}</tbody></table></div>}
		<div className="topbar"><div><h2>All experiment runs</h2><div className="muted">Persisted attempts from mobile and admin clients, newest first.</div></div></div>
		{runsQuery.isLoading&&<p>Loading run history...</p>}
		{runsQuery.error&&<p className="error">{String(runsQuery.error)}</p>}
		{runsQuery.data&&<div className="card"><table className="table"><thead><tr><th>Run ID</th><th>Experiment</th><th>Status</th><th>Started</th><th>Versions</th><th>Results</th></tr></thead>
			<tbody>{runsQuery.data.map((item)=><tr key={item.run_id}>
				<td>{item.run_id}</td>
				<td>{String(item.experiment_no).padStart(2,'0')} / {item.name}</td>
				<td><strong>{item.status}</strong>{item.notes&&<><br/><small>{item.notes}</small></>}</td>
				<td>{new Date(item.started_at).toLocaleString()}</td>
				<td>Model: {item.model_version||'—'}<br/>Dataset: {item.dataset_version||'—'}</td>
				<td><pre style={{whiteSpace:'pre-wrap'}}>{metricsText(item)}</pre></td>
			</tr>)}</tbody></table>
			{runsQuery.data.length===0&&<p className="muted">No experiment attempts have been stored yet.</p>}
		</div>}
	</>;
}
