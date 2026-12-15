export type HealthResponse = {
  status: string
  service: string
  version: string
}

const apiUrl = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000'

export async function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const response = await fetch(`${apiUrl}/api/health`, { signal })
  if (!response.ok) {
    throw new Error(`Backend health check failed with status ${response.status}.`)
  }
  return (await response.json()) as HealthResponse
}
