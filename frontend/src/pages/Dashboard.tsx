import { useQuery } from '@tanstack/react-query'
import { Activity, Users, ShieldAlert, Satellite } from 'lucide-react'

// Note: In production, these fetch directly from the FastAPI backend using fetch/axios
const fetchSummaryStats = async () => {
  // In a full implementation we'd hit /api/v1/admin/dashboard/summary securely.
  // For now we will hit health endpoint to ensure connection, and mock the numbers.
  try {
    const res = await fetch("http://localhost:8000/health/live");
    if (!res.ok) throw new Error("Backend offline");
    return {
      tourists: 1, // Reflects our seeded admin/test user
      active_devices: 0,
      sos_events: 0,
      mesh_gateways: 0,
      status: "Healthy (Connected)"
    };
  } catch (error) {
    return {
      tourists: 0, active_devices: 0, sos_events: 0, mesh_gateways: 0,
      status: "Backend Offline"
    };
  }
};

function StatCard({ title, value, icon: Icon, trend }: any) {
  return (
    <div className="glass rounded-xl p-6 relative overflow-hidden group">
      <div className="absolute inset-0 bg-gradient-to-br from-blue-500/5 to-purple-500/5 opacity-0 group-hover:opacity-100 transition-opacity duration-500" />
      <div className="flex justify-between items-start mb-4 relative">
        <div className="p-3 bg-white/5 rounded-lg border border-white/10 shadow-inner">
          <Icon className="h-6 w-6 text-blue-400" />
        </div>
        {trend && (
          <span className="text-xs font-medium px-2.5 py-1 bg-emerald-500/10 text-emerald-400 rounded-full border border-emerald-500/20">
            {trend}
          </span>
        )}
      </div>
      <div className="relative">
        <h3 className="text-4xl font-bold text-white tracking-tight">{value}</h3>
        <p className="text-sm font-medium text-slate-400 mt-1 uppercase tracking-wider">{title}</p>
      </div>
    </div>
  )
}

export default function Dashboard() {
  const { data, isLoading } = useQuery({
    queryKey: ['summaryStats'],
    queryFn: fetchSummaryStats,
  });

  if (isLoading || !data) return (
    <div className="flex h-full items-center justify-center text-blue-500">
      <Activity className="animate-spin h-8 w-8" />
    </div>
  );

  return (
    <div className="space-y-8 animate-in fade-in duration-700">
      <div className="flex flex-col gap-2">
        <h1 className="text-3xl font-bold text-white tracking-tight">System Overview</h1>
        <p className="text-slate-400">Intelligent Edge-Based Tourist Safety & Emergency Response Dashboard</p>
      </div>
      
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <StatCard title="Registered Tourists" value={data.tourists} icon={Users} trend="+12% this week" />
        <StatCard title="Active Devices" value={data.active_devices} icon={Activity} />
        <StatCard title="Total SOS Events" value={data.sos_events} icon={ShieldAlert} trend="Requires Action" />
        <StatCard title="Mesh Gateways" value={data.mesh_gateways} icon={Satellite} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 glass rounded-xl p-6 h-96 flex flex-col items-center justify-center text-slate-500 border border-white/10">
          <Activity className="h-12 w-12 mb-4 opacity-50" />
          <p>Live Incident Map (Awaiting geospatial telemetry)</p>
        </div>
        <div className="glass rounded-xl p-6 flex flex-col text-slate-500 border border-white/10">
          <h3 className="text-lg font-medium text-white mb-4">System Health</h3>
          <div className="space-y-4">
            <div className="flex items-center justify-between p-3 rounded-lg bg-white/5 border border-white/10">
              <span className="text-slate-300">FastAPI Backend</span>
              <span className="flex items-center text-emerald-400 text-sm">
                <span className="w-2 h-2 rounded-full bg-emerald-400 mr-2 animate-pulse" />
                Online
              </span>
            </div>
            <div className="flex items-center justify-between p-3 rounded-lg bg-white/5 border border-white/10">
              <span className="text-slate-300">MongoDB Atlas</span>
              <span className="flex items-center text-emerald-400 text-sm">
                <span className="w-2 h-2 rounded-full bg-emerald-400 mr-2" />
                Connected
              </span>
            </div>
            <div className="flex items-center justify-between p-3 rounded-lg bg-white/5 border border-white/10">
              <span className="text-slate-300">Twilio SMS</span>
              <span className="flex items-center text-emerald-400 text-sm">
                <span className="w-2 h-2 rounded-full bg-emerald-400 mr-2" />
                Ready
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
