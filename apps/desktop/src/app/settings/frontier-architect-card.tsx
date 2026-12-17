import { useEffect, useState } from 'react'

import { Button } from '@/components/ui/button'
import {
  configureFrontierArchitect,
  type FrontierArchitectUiStatus,
  getFrontierArchitectStatus,
  probeFrontierArchitect
} from '@/hermes'
import { KeyRound, Loader2, Sparkles } from '@/lib/icons'
import { notify, notifyError } from '@/store/notifications'

export function FrontierArchitectCard() {
  const [status, setStatus] = useState<FrontierArchitectUiStatus | null>(null)
  const [apiKeyInput, setApiKeyInput] = useState('')
  const [baseUrlInput, setBaseUrlInput] = useState('')
  const [manualModel, setManualModel] = useState('')
  const [campaignCap, setCampaignCap] = useState('5.00')
  const [dailyCap, setDailyCap] = useState('10.00')
  const [callsPerHour, setCallsPerHour] = useState('12')
  const [localLocked, setLocalLocked] = useState(false)
  const [busy, setBusy] = useState<'load' | 'save' | 'probe' | null>('load')
  const [expanded, setExpanded] = useState(false)

  useEffect(() => {
    let cancelled = false
    void (async () => {
      try {
        const res = await getFrontierArchitectStatus()
        if (!cancelled) {
          setStatus(res)
          setManualModel(res.manual_model_override || '')
          setBaseUrlInput(res.base_url || '')
          setCampaignCap(res.budget.policy.max_usd_per_campaign.toFixed(2))
          setDailyCap(res.budget.policy.max_usd_per_day.toFixed(2))
          setCallsPerHour(String(res.budget.policy.max_calls_per_hour))
          setLocalLocked(Boolean(res.budget.policy.local_only_locked))
        }
      } catch {
        // Keep page responsive even if gateway is still booting
      } finally {
        if (!cancelled) {
          setBusy(null)
        }
      }
    })()
    return () => {
      cancelled = true
    }
  }, [])

  const handleSave = async () => {
    setBusy('save')
    try {
      const payload: Parameters<typeof configureFrontierArchitect>[0] = {
        base_url: baseUrlInput.trim(),
        manual_model_override: manualModel.trim(),
        max_usd_per_campaign: Math.max(0, Number(campaignCap)),
        max_usd_per_day: Math.max(0, Number(dailyCap)),
        max_calls_per_hour: Math.max(0, Math.round(Number(callsPerHour))),
        local_only_locked: localLocked
      }
      if (apiKeyInput.trim()) {
        payload.api_key = apiKeyInput.trim()
      }
      const next = await configureFrontierArchitect(payload)
      setStatus(next)
      setApiKeyInput('')
      notify({
        kind: 'success',
        title: 'Frontier Architect saved',
        message: next.provider
          ? `Saved settings for ${next.provider.display_name} behind $${next.budget.policy.max_usd_per_campaign.toFixed(2)}/campaign firewall.`
          : 'Updated Frontier Architect budget rules.'
      })
    } catch (err) {
      notifyError(err, 'Failed to update Frontier Architect settings')
    } finally {
      setBusy(null)
    }
  }

  const handleClearKey = async () => {
    setBusy('save')
    try {
      const next = await configureFrontierArchitect({ api_key: '' })
      setStatus(next)
      setApiKeyInput('')
      notify({
        kind: 'success',
        title: 'Key removed',
        message: 'Persistent Swarm will run 100% locally ($0.00 cloud spend).'
      })
    } catch (err) {
      notifyError(err, 'Failed to remove Frontier Architect key')
    } finally {
      setBusy(null)
    }
  }

  const handleProbe = async () => {
    setBusy('probe')
    try {
      const saved = await configureFrontierArchitect({
        ...(apiKeyInput.trim() ? { api_key: apiKeyInput.trim() } : {}),
        base_url: baseUrlInput.trim(),
        manual_model_override: manualModel.trim(),
        max_usd_per_campaign: Math.max(0, Number(campaignCap)),
        max_usd_per_day: Math.max(0, Number(dailyCap)),
        max_calls_per_hour: Math.max(0, Math.round(Number(callsPerHour))),
        local_only_locked: localLocked
      })
      setStatus(saved)
      setApiKeyInput('')
      const next = await probeFrontierArchitect()
      setStatus(next)
      const rm = next.resolved_model
      notify({
        kind: 'success',
        title: 'Auto-detected highest reasoning model',
        message: rm
          ? `${rm.model_id} (${rm.negotiated_reasoning_mode} reasoning)`
          : 'Resolved Frontier Architect provider.'
      })
    } catch (err) {
      notifyError(err, 'Auto-frontier model probe failed')
    } finally {
      setBusy(null)
    }
  }

  const badgeLabel = localLocked
    ? 'Locked $0 Local-Only'
    : status?.key_is_set
      ? `${status.provider?.display_name ?? 'Connected'}${status.resolved_model ? ` · ${status.resolved_model.model_id} (${status.resolved_model.negotiated_reasoning_mode})` : ''}`
      : 'Optional · 100% Local ($0)'

  return (
    <div className="mt-3 rounded-lg border border-border/60 bg-card/50 p-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <button
          className="flex flex-1 items-center gap-2 text-left"
          onClick={() => setExpanded(v => !v)}
          type="button"
        >
          <Sparkles className="size-4 shrink-0 text-amber-500" />
          <div>
            <div className="text-xs font-semibold text-foreground">
              Frontier Architect for Persistent Swarm
            </div>
            <div className="text-[11px] text-muted-foreground">
              Qwen Crystal stays local. Swarm can consult an external provider for an authorized blueprint or stalled task.
              Saving is local. Testing contacts the provider and can use your budget.
            </div>
          </div>
        </button>
        <span className="rounded-full border border-border/60 bg-muted/50 px-2.5 py-0.5 font-mono text-[11px] text-foreground/85">
          {badgeLabel}
        </span>
      </div>

      {expanded && (
        <div className="mt-3.5 grid gap-3 border-t border-border/40 pt-3 text-xs">
          <div className="grid gap-1.5">
            <label className="flex items-center gap-1.5 font-medium text-foreground/90">
              <KeyRound className="size-3.5 text-muted-foreground" />
              <span>External provider API key for Swarm</span>
              {status?.key_redacted && (
                <span className="ml-auto font-mono text-[11px] text-emerald-600 dark:text-emerald-400">
                  Saved: {status.key_redacted}
                </span>
              )}
            </label>
            <input
              autoComplete="off"
              className="w-full rounded-md border border-border/70 bg-background px-2.5 py-1.5 font-mono text-xs text-foreground outline-none focus:border-foreground/50"
              onChange={e => setApiKeyInput(e.target.value)}
              placeholder="sk-proj-... | sk-ant-... | AIza... | sk-or-... | xai-..."
              type="password"
              value={apiKeyInput}
            />
          </div>

          <div className="grid gap-1.5">
            <label className="text-[11px] font-medium text-muted-foreground">
              Custom Base URL (optional — leave blank for automatic provider endpoint)
            </label>
            <input
              className="w-full rounded-md border border-border/70 bg-background px-2.5 py-1.5 font-mono text-xs text-foreground outline-none focus:border-foreground/50"
              onChange={e => setBaseUrlInput(e.target.value)}
              placeholder="https://api.openai.com/v1"
              type="text"
              value={baseUrlInput}
            />
          </div>

          <label className="grid gap-1.5 text-xs">
            External Swarm model ID (optional)
            <input
              className="rounded-md border border-border/70 bg-background px-2.5 py-1.5 font-mono"
              onChange={e => setManualModel(e.target.value)}
              placeholder="Leave blank for automatic selection"
              value={manualModel}
            />
          </label>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label className="text-[11px] text-muted-foreground">Max $ / Campaign</label>
              <input
                className="mt-1 w-full rounded-md border border-border/70 bg-background px-2 py-1 font-mono text-xs"
                min="0"
                onChange={e => setCampaignCap(e.target.value)}
                step="0.50"
                type="number"
                value={campaignCap}
              />
            </div>
            <div>
              <label className="text-[11px] text-muted-foreground">Max $ / 24h Day</label>
              <input
                className="mt-1 w-full rounded-md border border-border/70 bg-background px-2 py-1 font-mono text-xs"
                min="0"
                onChange={e => setDailyCap(e.target.value)}
                step="1.00"
                type="number"
                value={dailyCap}
              />
            </div>
            <div>
              <label className="text-[11px] text-muted-foreground">Max Calls / Hour</label>
              <input
                className="mt-1 w-full rounded-md border border-border/70 bg-background px-2 py-1 font-mono text-xs"
                min="1"
                onChange={e => setCallsPerHour(e.target.value)}
                step="1"
                type="number"
                value={callsPerHour}
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 rounded-md bg-muted/35 px-2.5 py-2 text-[11px]">
            <label className="flex cursor-pointer items-center gap-2">
              <input
                checked={localLocked}
                onChange={e => setLocalLocked(e.target.checked)}
                type="checkbox"
              />
              <span>Hard-lock to `$0.00` Local-Only (disable all cloud Architect calls)</span>
            </label>
            {status && (
              <span className="font-mono text-muted-foreground">
                24h Spend: ${status.budget.daily_spent_usd.toFixed(2)} / ${status.budget.policy.max_usd_per_day.toFixed(2)}
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2 pt-1">
            <Button disabled={busy !== null} onClick={() => void handleSave()} size="sm" type="button">
              {busy === 'save' && <Loader2 className="mr-1.5 size-3 animate-spin" />}
              Save Key &amp; Budget Guard
            </Button>
            <Button
              disabled={busy !== null || localLocked || Number(campaignCap) <= 0 || Number(dailyCap) <= 0 || Number(callsPerHour) <= 0 || (!status?.key_is_set && !apiKeyInput.trim())}
              onClick={() => void handleProbe()}
              size="sm"
              type="button"
              variant="outline"
            >
              {busy === 'probe' && <Loader2 className="mr-1.5 size-3 animate-spin" />}
              Test external Swarm connection (may incur charges)
            </Button>
            {status?.key_is_set && (
              <Button
                disabled={busy !== null}
                onClick={() => void handleClearKey()}
                size="sm"
                type="button"
                variant="ghost"
              >
                Remove Key
              </Button>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
