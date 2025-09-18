import { createRoot } from 'react-dom/client'
import { Provider } from 'react-redux'
import { store, persistor } from './store/store.ts'
import { PersistGate } from 'redux-persist/integration/react'
import { Route, BrowserRouter as Router, Routes } from 'react-router-dom'
import Landing from './pages/LandingPage.tsx'
import Login from './pages/LoginPage.tsx'
import RepoBoardSetupPage from './pages/SelectRepoBoardPage.tsx'
import LinkingSetupPage from './pages/LinkingSetupPage.tsx'
import Dashboard from './pages/DashboardPage.tsx'
import './index.css'


createRoot(document.getElementById('root')!).render(
  <Provider store={store}>
    <PersistGate loading={null} persistor={persistor}>
      <Router>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/login" element={<Login />} />
          <Route path="/select" element={<RepoBoardSetupPage />} />
          <Route path="/linking" element={<LinkingSetupPage />} />
          <Route path="/dashboard" element={<Dashboard />} />
        </Routes>
      </Router>
    </PersistGate>
  </Provider>,
)
