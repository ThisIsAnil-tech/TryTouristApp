import { useQuery } from '@tanstack/react-query';
import {
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { getDashboard } from '../api/dashboard';

type DashboardData = {
  counts: {
    users: number;
    active_devices: number;
    sos_active: number;
    experiment_records: number;
  };
  experiment_summary: { experiment_no: number; latest_status: string }[];
  recent_sos: {
    event_id_public: string;
    trigger_source: string;
    risk_score: number;
    status: string;
  }[];
  system: Record<string, boolean>;
};

export default function Dashboard() {
  const { data, isLoading, error } = useQuery<DashboardData>({
    queryKey: ['dashboard'],
    queryFn: getDashboard,
    refetchInterval: 15000,
  });

  if (isLoading) return <div>Loading dashboard...</div>;
  if (error) return <div className="error">{String(error)}</div>;
  if (!data) return <div className="muted">Dashboard data is unavailable.</div>;

  const counts = data.counts;
  const chart = data.experiment_summary.map((experiment) => ({
    name: `E${experiment.experiment_no}`,
    completed: experiment.latest_status === 'completed' ? 1 : 0,
  }));
  const systemsReady = data.system.mongodb && data.system.redis;

  return (
    <>
      <div className="topbar">
        <div>
          <h1>Smart Tourist Safety</h1>
          <div className="muted">
            Location safety monitoring, risk scoring, and multi-channel emergency response. Operational and research figures below are read from MongoDB.
          </div>
        </div>
        <div>
          <span className={`status-dot ${systemsReady ? 'ok' : ''}`} />
          {systemsReady ? 'Systems ready' : 'Degraded'}
        </div>
      </div>

      <div className="grid grid-4">
        <div className="card">Users<div className="metric">{counts.users}</div></div>
        <div className="card">Active devices<div className="metric">{counts.active_devices}</div></div>
        <div className="card">Active SOS<div className="metric">{counts.sos_active}</div></div>
        <div className="card">Experiment records<div className="metric">{counts.experiment_records}</div></div>
      </div>

      <br />
      <div className="grid grid-2">
        <div className="card">
          <h3>Experiment completion</h3>
          <div className="chart">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chart}>
                <XAxis dataKey="name" />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Line dataKey="completed" stroke="#22c55e" strokeWidth={3} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div className="card">
          <h3>Service status</h3>
          {Object.entries(data.system).map(([name, ready]) => (
            <p key={name}>
              <span className={`status-dot ${ready ? 'ok' : ''}`} />
              {name}: {String(ready)}
            </p>
          ))}
        </div>
      </div>

      <br />
      <div className="card">
        <h3>Recent SOS</h3>
        <table className="table">
          <thead>
            <tr><th>Event</th><th>Trigger</th><th>Risk</th><th>Status</th></tr>
          </thead>
          <tbody>
            {data.recent_sos.map((event) => (
              <tr key={event.event_id_public}>
                <td>{event.event_id_public}</td>
                <td>{event.trigger_source}</td>
                <td>{Number(event.risk_score).toFixed(1)}</td>
                <td><span className="badge">{event.status}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}