import { useQuery } from '@tanstack/react-query'
import { FlaskConical, CheckCircle2, AlertTriangle, Clock } from 'lucide-react'

const fetchExperimentDashboard = async (expNo: number) => {
  const res = await fetch(`http://localhost:8000/api/v1/admin/dashboard/${expNo}`);
  if (!res.ok) throw new Error("Failed to fetch experiment data");
  return res.json();
};

export default function Experiments() {
  const { data, isLoading } = useQuery({
    queryKey: ['experiment1'],
    queryFn: () => fetchExperimentDashboard(1), // Fetch Exp 1: Audio Distress
  });

  return (
    <div className="space-y-8 animate-in fade-in duration-700">
      <div className="flex flex-col gap-2">
        <h1 className="text-3xl font-bold text-white tracking-tight">Research Experiments</h1>
        <p className="text-slate-400">Phase 3 Reproducible Evaluation Pipeline Results</p>
      </div>

      <div className="glass rounded-xl p-6 border border-white/10">
        <div className="flex items-center gap-4 mb-6">
          <div className="p-3 bg-blue-500/20 rounded-lg">
            <FlaskConical className="h-6 w-6 text-blue-400" />
          </div>
          <div>
            <h2 className="text-xl font-bold text-white">Experiment 1: Distress Sound Detection</h2>
            <p className="text-sm text-slate-400">Evaluates on-device audio classification vs Ground Truth</p>
          </div>
        </div>

        {isLoading ? (
          <div className="flex items-center text-blue-400">Loading metrics from MongoDB...</div>
        ) : !data || data.notes ? (
          <div className="text-amber-400 flex items-center">
            <AlertTriangle className="w-5 h-5 mr-2" />
            {data?.notes?.[0] || "No completed runs found. Execute the runner in the backend."}
          </div>
        ) : (
          <div className="space-y-6">
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <MetricCard title="Accuracy" value={(data.latest_run.metrics.accuracy * 100).toFixed(1) + "%"} />
              <MetricCard title="F1 Score" value={data.latest_run.metrics.f1?.toFixed(3)} />
              <MetricCard title="Precision" value={data.latest_run.metrics.precision?.toFixed(3)} />
              <MetricCard title="False Alarm Rate" value={(data.latest_run.metrics.false_alarm_rate * 100).toFixed(1) + "%"} />
            </div>
            
            <div className="p-4 bg-white/5 rounded-lg border border-white/10">
              <h3 className="text-sm font-medium text-slate-300 mb-2 flex items-center">
                <CheckCircle2 className="w-4 h-4 mr-2 text-emerald-400" /> 
                Run Configuration (Strict Reproducibility)
              </h3>
              <ul className="text-sm text-slate-400 space-y-1">
                <li>Run ID: <span className="text-white">{data.latest_run.run_id}</span></li>
                <li>Dataset Version: <span className="text-white">{data.latest_run.dataset_version}</span></li>
                <li>Models Evaluated: <span className="text-white">{data.latest_run.model_versions?.join(', ')}</span></li>
              </ul>
            </div>
            
            <button className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white font-medium rounded-lg transition-colors">
              Export Run Artifacts (CSV)
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

function MetricCard({ title, value }: { title: string, value: string }) {
  return (
    <div className="p-4 bg-white/5 rounded-lg border border-white/5">
      <p className="text-sm font-medium text-slate-400 mb-1">{title}</p>
      <p className="text-2xl font-bold text-white">{value}</p>
    </div>
  );
}
