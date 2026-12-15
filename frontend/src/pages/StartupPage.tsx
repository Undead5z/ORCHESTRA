import { Activity, CircleCheck, CircleX } from 'lucide-react'
import { useEffect, useState } from 'react'

import { getHealth, type HealthResponse } from '@/services/api'

type ConnectionState =
  | { kind: 'checking' }
  | { kind: 'connected'; health: HealthResponse }
  | { kind: 'unavailable' }

export function StartupPage() {
  const [connection, setConnection] = useState<ConnectionState>({ kind: 'checking' })

  useEffect(() => {
    const controller = new AbortController()
    getHealth(controller.signal)
      .then((health) => setConnection({ kind: 'connected', health }))
      .catch(() => setConnection({ kind: 'unavailable' }))
    return () => controller.abort()
  }, [])

  const online = connection.kind === 'connected'
  const version = online ? connection.health.version : '0.1.0'

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-950 p-6 text-slate-100">
      <section className="w-full max-w-xl rounded-xl border border-slate-700 bg-slate-900 p-8 shadow-2xl">
        <div className="mb-8 flex items-center gap-3">
          <Activity aria-hidden="true" className="h-8 w-8 text-cyan-400" />
          <div>
            <h1 className="text-3xl font-semibold tracking-wide">ORCHESTRA</h1>
            <p className="text-slate-400">Multi-Agent Digital Workforce</p>
          </div>
        </div>

        <div className="rounded-lg border border-slate-700 bg-slate-950/60 p-4">
          <p className="text-sm font-medium text-slate-300">Backend connectivity</p>
          <div className="mt-2 flex items-center gap-2">
            {connection.kind === 'checking' && <span className="text-amber-300">Checking backend…</span>}
            {online && <CircleCheck aria-hidden="true" className="h-5 w-5 text-emerald-400" />}
            {connection.kind === 'unavailable' && <CircleX aria-hidden="true" className="h-5 w-5 text-rose-400" />}
            {online && <span className="text-emerald-300">Connected to {connection.health.service}</span>}
            {connection.kind === 'unavailable' && <span className="text-rose-300">Backend unavailable</span>}
          </div>
        </div>

        <div className="mt-6 flex items-center justify-between text-sm text-slate-400">
          <span>Application version {version}</span>
          <span className={online ? "text-emerald-300" : "text-amber-300"}>
            {online ? "Foundation operational" : "Backend connection required"}
          </span>
        </div>
      </section>
    </main>
  )
}
