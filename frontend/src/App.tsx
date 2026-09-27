import {Routes,Route,Navigate,NavLink,useNavigate} from 'react-router-dom';
import {LayoutDashboard,Users,TriangleAlert,RadioTower,FlaskConical,Settings,LogOut} from 'lucide-react';
import Login from './pages/Login';
import Dashboard from './pages/Dashboard';
import Tourists from './pages/Tourists';
import SOSEvents from './pages/SOSEvents';
import Communications from './pages/Communications';
import Experiments from './pages/Experiments';
import SettingsPage from './pages/Settings';

function Layout(){const nav=useNavigate(); const logout=()=>{sessionStorage.removeItem('access_token');nav('/login');}; return <div className="shell"><aside className="sidebar"><div className="brand"><div className="brand-mark">EG</div><div><b>EDGE GUARD</b><div className="muted">Command Center</div></div></div><nav className="nav"><NavLink to="/"> <LayoutDashboard size={18}/> Dashboard</NavLink><NavLink to="/tourists"><Users size={18}/> Tourists</NavLink><NavLink to="/sos"><TriangleAlert size={18}/> SOS Events</NavLink><NavLink to="/communications"><RadioTower size={18}/> Communications</NavLink><NavLink to="/experiments"><FlaskConical size={18}/> Experiments</NavLink><NavLink to="/settings"><Settings size={18}/> Settings</NavLink></nav><button className="btn danger" style={{marginTop:20,width:'100%'}} onClick={logout}><LogOut size={16}/> Logout</button></aside><main className="main"><Routes><Route index element={<Dashboard/>}/><Route path="/tourists" element={<Tourists/>}/><Route path="/sos" element={<SOSEvents/>}/><Route path="/communications" element={<Communications/>}/><Route path="/experiments" element={<Experiments/>}/><Route path="/settings" element={<SettingsPage/>}/></Routes></main></div>}
export default function App(){return <Routes><Route path="/login" element={<Login/>}/><Route path="/*" element={sessionStorage.getItem('access_token')?<Layout/>:<Navigate to="/login" replace/>}/></Routes>}
