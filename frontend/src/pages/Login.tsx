import { useState } from 'react'
import { ShieldAlert, Activity } from 'lucide-react'

export default function Login({ onLogin }: { onLogin: (token: string) => void }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    
    try {
      const formData = new URLSearchParams()
      formData.append('username', email)
      formData.append('password', password)

      const res = await fetch('http://localhost:8000/api/v1/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: formData.toString()
      })
      
      if (!res.ok) throw new Error('Invalid credentials')
      const data = await res.json()
      onLogin(data.access_token)
    } catch (err: any) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-[#020817] flex items-center justify-center p-4">
      <div className="glass max-w-md w-full p-8 rounded-2xl border border-white/10 animate-in fade-in duration-700 slide-in-from-bottom-8">
        <div className="flex flex-col items-center mb-8">
          <div className="p-4 bg-blue-500/10 rounded-full mb-4">
            <ShieldAlert className="h-10 w-10 text-blue-500" />
          </div>
          <h1 className="text-2xl font-bold text-white tracking-wider">EDGE GUARD</h1>
          <p className="text-slate-400 text-sm">Secure Command Center</p>
        </div>
        
        <form onSubmit={handleLogin} className="space-y-4">
          {error && <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/20 text-red-400 text-sm text-center">{error}</div>}
          <div>
            <label className="block text-sm font-medium text-slate-400 mb-1">Email</label>
            <input 
              type="email" 
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full bg-white/5 border border-white/10 rounded-lg px-4 py-2.5 text-white focus:ring-2 focus:ring-blue-500 outline-none transition-all"
              required 
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-400 mb-1">Password</label>
            <input 
              type="password" 
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full bg-white/5 border border-white/10 rounded-lg px-4 py-2.5 text-white focus:ring-2 focus:ring-blue-500 outline-none transition-all"
              required 
            />
          </div>
          <button 
            type="submit" 
            disabled={loading}
            className="w-full bg-blue-600 hover:bg-blue-700 text-white font-medium py-3 rounded-lg transition-colors flex justify-center mt-6"
          >
            {loading ? <Activity className="animate-spin w-5 h-5" /> : 'Authenticate'}
          </button>
        </form>
      </div>
    </div>
  )
}
