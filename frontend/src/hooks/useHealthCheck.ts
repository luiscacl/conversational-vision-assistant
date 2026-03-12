import { useEffect, useRef, useState } from 'react'
import type { HealthCheckResult, HealthComponent } from '../types'

const DEFAULT_API_BASE =
  import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

const POLL_INTERVAL_IDLE_MS = 30_000
const POLL_INTERVAL_ACTIVE_MS = 10_000

function normalizeComponent(name: string, raw: Record<string, unknown>): HealthComponent {
  return {
    name,
    status: (raw.status as HealthComponent['status']) ?? 'down',
    latencyMs: typeof raw.latency_ms === 'number' ? raw.latency_ms : undefined,
    message: typeof raw.message === 'string' ? raw.message : typeof raw.error === 'string' ? raw.error : undefined,
    details: raw,
  }
}

function normalizeResponse(data: Record<string, unknown>): HealthCheckResult {
  const rawComponents = (data.components ?? {}) as Record<string, Record<string, unknown>>
  const components: Record<string, HealthComponent> = {}
  for (const [key, value] of Object.entries(rawComponents)) {
    components[key] = normalizeComponent(key, value)
  }
  return {
    status: typeof data.status === 'string' ? data.status : 'unknown',
    components,
    checkedAt: new Date().toISOString(),
  }
}

export function useHealthCheck(isActive = false) {
  const [healthData, setHealthData] = useState<HealthCheckResult | null>(null)
  const [lastCheckedAt, setLastCheckedAt] = useState<string | null>(null)
  const intervalRef = useRef<number | null>(null)

  useEffect(() => {
    let cancelled = false
    const intervalMs = isActive ? POLL_INTERVAL_ACTIVE_MS : POLL_INTERVAL_IDLE_MS

    async function poll() {
      try {
        const res = await fetch(`${DEFAULT_API_BASE}/health`)
        const data = (await res.json()) as Record<string, unknown>
        if (cancelled) return
        const result = normalizeResponse(data)
        setHealthData(result)
        setLastCheckedAt(result.checkedAt)
      } catch {
        if (cancelled) return
        setHealthData({
          status: 'unreachable',
          components: {
            api: { name: 'api', status: 'down', message: 'Backend unreachable' },
          },
          checkedAt: new Date().toISOString(),
        })
        setLastCheckedAt(new Date().toISOString())
      }
    }

    void poll()
    intervalRef.current = window.setInterval(() => void poll(), intervalMs)

    return () => {
      cancelled = true
      if (intervalRef.current !== null) {
        window.clearInterval(intervalRef.current)
      }
    }
  }, [isActive])

  return { healthData, lastCheckedAt }
}
