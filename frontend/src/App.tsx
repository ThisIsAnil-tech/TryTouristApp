import { Routes, Route } from 'react-router-dom'
import Dashboard from './pages/Dashboard'
import { Activity, ShieldAlert, Users, RadioTower, Settings, FlaskConical } from 'lucide-react'
import { cn } from './lib/utils'
import { useState } from 'react'

function Sidebar({ isOpen }: { isOpen: boolean }) {
  const navItems = [
    { icon: Activity, label: 'Overview', path: '/' },
    { icon: Users, label: 'Tourists & Devices', path: '/tourists' },
    { icon: ShieldAlert, label: 'SOS Events', path: '/sos-events' },
    { icon: RadioTower, label: 'Mesh & Comms', path: '/communications' },
    { icon: FlaskConical, label: 'Experiments', path: '/experiments' },
    { icon: Settings, label: 'Settings', path: '/settings' },
  ];

  return (
    <aside className={cn(
      "fixed inset-y-0 left-0 z-50 w-64 glass transition-transform duration-300 ease-in-out border-r border-white/10",
      !isOpen && "-translate-x-full md:translate-x-0"
    )}>
      <div className="flex h-16 shrink-0 items-center px-6 border-b border-white/10">
        <ShieldAlert className="h-6 w-6 text-blue-500 mr-2" />
        <span className="text-lg font-bold text-white tracking-wider">EDGE GUARD</span>
      </div>
      <nav className="flex flex-1 flex-col p-4 gap-2">
        {navItems.map((item) => (
          <a
            key={item.label}
            href={item.path}
            className="flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium text-slate-300 hover:bg-white/5 hover:text-white transition-colors"
          >
            <item.icon className="h-5 w-5" />
            {item.label}
          </a>
        ))}
      </nav>
    </aside>
  );
}

function App() {
  const [sidebarOpen, setSidebarOpen] = useState(false);

  return (
    <div className="min-h-screen bg-[#020817] flex">
      <Sidebar isOpen={sidebarOpen} />
      <div className="flex-1 flex flex-col md:pl-64 min-h-screen">
        <header className="h-16 border-b border-white/10 glass sticky top-0 z-40 flex items-center justify-between px-6">
          <button 
            className="md:hidden text-white" 
            onClick={() => setSidebarOpen(!sidebarOpen)}
          >
            <Activity className="h-6 w-6" />
          </button>
          <div className="ml-auto flex items-center space-x-4">
            <div className="text-sm text-slate-300">Admin Session</div>
            <div className="h-8 w-8 rounded-full bg-blue-600 flex items-center justify-center text-white font-bold shadow-lg shadow-blue-500/20">
              AD
            </div>
          </div>
        </header>
        <main className="flex-1 p-6 lg:p-8">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="*" element={<Dashboard />} />
          </Routes>
        </main>
      </div>
    </div>
  )
}

export default App
