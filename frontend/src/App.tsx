import { Route, Routes } from 'react-router-dom'

import { StartupPage } from '@/pages/StartupPage'

export default function App() {
  return (
    <Routes>
      <Route path="*" element={<StartupPage />} />
    </Routes>
  )
}
