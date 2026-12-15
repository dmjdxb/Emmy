import { useStore } from '@nanostores/react'
import { atom } from 'nanostores'
import { useCallback, useEffect, useState } from 'react'

import { Button } from '@/components/ui/button'
import {
  controlPersistentSwarm,
  getPersistentSwarmStatus,
  type PersistentSwarmCampaignNode,
  type PersistentSwarmUiStatus
} from '@/hermes'
import { AlertCircle, CheckCircle2, Loader2, Sparkles } from '@/lib/icons'
import { notify, notifyError } from '@/store/notifications'
import { setPreviewTarget } from '@/store/preview'

export const $persistentSwarmSnapshot = atom<PersistentSwarmUiStatus | null>(null)

let lastNotifiedKey = ''

export async function refreshPersistentSwarmSnapshot(campaignId = ''): Promise<PersistentSwarmUiStatus | null> {
  try {
    const snap = await getPersistentSwarmStatus(campaignId)
    $persistentSwarmSnapshot.set(snap)

    const ac = snap.active_campaign
    if (ac && ac.total_nodes > 0) {
      const proved = ac.verdict_counts?.PROVED_OR_CERTIFIED ?? 0
      const key = `${ac.campaign_id}:${ac.state}:${proved}:${ac.campaign_verdict}`
      if (lastNotifiedKey && lastNotifiedKey !== key) {
        if (ac.state === 'COMPLETED') {
          notify({
            kind: 'success',
            title: `Persistent Swarm Complete (${ac.campaign_id})`,
            message: `${proved}/${ac.total_nodes} nodes verified (${ac.campaign_verdict}).`
          })
        } else if (ac.state === 'PAUSED_LOW_HOST_DISK') {
          notify({
            kind: 'warning',
            title: 'Persistent Swarm Auto-Paused (Disk Guard)',
            message: 'Host free SSD dropped below safety floor to protect active builds.'
          })
        }
      }
      lastNotifiedKey = key
    }
    return snap
  } catch {
    return null
  }
}

function verdictBadgeClass(verdict: string): string {
  if (verdict === 'PROVED_OR_CERTIFIED') {
    return 'border-emerald-500/40 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400'
  }
  if (verdict === 'CONDITIONAL_FRONTIER_REDUCTION' || verdict === 'DUAL_IMPOSSIBILITY_PROVED') {
    return 'border-amber-500/40 bg-amber-500/10 text-amber-600 dark:text-amber-400'
  }
  if (verdict === 'REFUTED_WITH_WITNESS') {
    return 'border-destructive/40 bg-destructive/10 text-destructive'
  }
  return 'border-border/60 bg-muted/40 text-muted-foreground'
}

export function PersistentSwarmObservatory({ onCloseOverlay }: { onCloseOverlay?: () => void }) {
  const snapshot = useStore($persistentSwarmSnapshot)
  const [selectedCampaignId, setSelectedCampaignId] = useState('')
  const [busyAction, setBusyAction] = useState<string | null>(null)
  const [goalDraft, setGoalDraft] = useState('')
  const [githubRepoDraft, setGithubRepoDraft] = useState('')

  const load = useCallback(async (cid = selectedCampaignId) => {
    await refreshPersistentSwarmSnapshot(cid)
  }, [selectedCampaignId])

  useEffect(() => {
    void load()
    const timer = window.setInterval(() => {
      const cur = $persistentSwarmSnapshot.get()
      if (cur?.any_running || document.visibilityState === 'visible') {
        void load()
      }
    }, 4500)
    return () => window.clearInterval(timer)
  }, [load])

  const active = snapshot?.active_campaign ?? null
  const arch = snapshot?.architect ?? null

  const runAction = async (
    action: 'start' | 'pause' | 'resume' | 'stop' | 'push',
    extra?: Record<string, unknown>
  ) => {
    setBusyAction(action)
    try {
      const next = await controlPersistentSwarm({
        action,
        campaign_id: active?.campaign_id || selectedCampaignId || undefined,
        ...extra
      })
      $persistentSwarmSnapshot.set(next)
      if (action === 'start') {
        setGoalDraft('')
      }
      notify({
        kind: 'success',
        title: `Persistent Swarm: ${action}`,
        message: next.active_campaign
          ? `${next.active_campaign.campaign_id} -> ${next.active_campaign.state}`
          : 'Updated campaign state.'
      })
    } catch (err) {
      notifyError(err, `Persistent Swarm ${action} failed`)
    } finally {
      setBusyAction(null)
    }
  }

  const openArtifactInRightRail = (campaignDir: string, relPath: string, label: string) => {
    const absPath = `${campaignDir.replace(/\/$/, '')}/${relPath.replace(/^\//, '')}`
    setPreviewTarget({
      kind: 'file',
      label,
      path: absPath,
      previewKind: 'text',
      source: absPath,
      url: `file://${absPath}`
    })
    onCloseOverlay?.()
  }

  const provedCount = active?.verdict_counts?.PROVED_OR_CERTIFIED ?? 0

  return (
    <section className="mb-5 rounded-lg border border-border/70 bg-card/60 p-4 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Sparkles className="size-4 text-amber-500" />
          <div>
            <h3 className="text-xs font-semibold text-foreground">
              Persistent Cross-Scale Discovery Swarm Observatory
            </h3>
            <p className="text-[11px] text-muted-foreground">
              Dormant until `/persistent-swarm` is invoked · Zero-context-loss SQLite WAL + Local Git Vault (`&lt;= 150 MiB` anti-bloat quota)
            </p>
          </div>
        </div>
        <span className="rounded-full border border-border/60 bg-muted/50 px-2.5 py-0.5 font-mono text-[11px]">
          {active ? `${active.state} · ${provedCount}/${active.total_nodes} Certified` : 'OFF (Dormant · $0.00)'}
        </span>
      </div>

      {arch && (
        <div className="mt-2.5 flex flex-wrap items-center gap-x-4 gap-y-1 rounded-md bg-muted/35 px-2.5 py-1.5 font-mono text-[11px] text-muted-foreground">
          <span>
            Architect: {arch.budget.policy.local_only_locked
              ? 'Locked Local ($0)'
              : arch.key_is_set
                ? `${arch.provider?.display_name ?? 'API'}${arch.resolved_model ? ` · ${arch.resolved_model.model_id} (${arch.resolved_model.negotiated_reasoning_mode})` : ''}`
                : 'Local 6-Guild Only ($0)'}
          </span>
          <span>
            24h Budget: ${arch.budget.daily_spent_usd.toFixed(2)} / ${arch.budget.policy.max_usd_per_day.toFixed(2)}
          </span>
          {active && (
            <span>
              Vault Disk: {(active.disk_mib ?? 0).toFixed(2)} / 150.0 MiB · WORM: {active.worm_chain_verified ? 'Verified' : 'Pending'}
            </span>
          )}
        </div>
      )}

      <div className="mt-3 flex flex-wrap items-center gap-2">
        <input
          className="min-w-56 flex-1 rounded-md border border-border/70 bg-background px-2.5 py-1.5 text-xs outline-none focus:border-foreground/50"
          onChange={e => setGoalDraft(e.target.value)}
          placeholder='Start new persistent campaign (e.g. "Prove viscous Burgers dissipation & compile Lean 4 bundle")'
          type="text"
          value={goalDraft}
        />
        <Button
          disabled={busyAction !== null || !goalDraft.trim()}
          onClick={() => void runAction('start', { goal: goalDraft.trim(), background: true })}
          size="sm"
          type="button"
        >
          {busyAction === 'start' && <Loader2 className="mr-1.5 size-3 animate-spin" />}
          Launch Campaign
        </Button>
      </div>

      {snapshot && snapshot.campaigns.length > 1 && (
        <div className="mt-2.5 flex items-center gap-2">
          <span className="text-[11px] text-muted-foreground">Campaign:</span>
          <select
            className="rounded border border-border/70 bg-background px-2 py-1 font-mono text-[11px]"
            onChange={e => {
              setSelectedCampaignId(e.target.value)
              void load(e.target.value)
            }}
            value={active?.campaign_id || ''}
          >
            {snapshot.campaigns.map(c => (
              <option key={c.campaign_id} value={c.campaign_id}>
                {c.campaign_id} ({c.state})
              </option>
            ))}
          </select>
        </div>
      )}

      {active && active.total_nodes > 0 && (
        <>
          <div className="mt-3 flex flex-wrap items-center gap-1.5">
            <Button
              disabled={busyAction !== null}
              onClick={() => void runAction('pause')}
              size="sm"
              type="button"
              variant="outline"
            >
              Pause (0 Loss)
            </Button>
            <Button
              disabled={busyAction !== null}
              onClick={() => void runAction('resume')}
              size="sm"
              type="button"
              variant="outline"
            >
              Resume
            </Button>
            <Button
              disabled={busyAction !== null}
              onClick={() => void runAction('stop')}
              size="sm"
              type="button"
              variant="outline"
            >
              Stop &amp; Save
            </Button>
            <Button
              onClick={() => openArtifactInRightRail(active.campaign_dir, 'BLUEPRINT.md', `${active.campaign_id} BLUEPRINT.md`)}
              size="sm"
              type="button"
              variant="ghost"
            >
              Open BLUEPRINT.md
            </Button>
          </div>

          <div className="mt-3 grid gap-1.5">
            <div className="text-[11px] font-medium text-muted-foreground">
              Theory &amp; Engineering Blueprint DAG ({active.total_verified_lean_lines} verified Lean 4 lines · {active.tombstones_remembered} counterexample tombstones)
            </div>
            {active.nodes.map((nd: PersistentSwarmCampaignNode) => (
              <div
                className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border/50 bg-background/70 px-2.5 py-1.5"
                key={nd.node_id}
              >
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-1.5">
                    {nd.verdict === 'PROVED_OR_CERTIFIED' ? (
                      <CheckCircle2 className="size-3.5 shrink-0 text-emerald-500" />
                    ) : nd.verdict === 'REFUTED_WITH_WITNESS' ? (
                      <AlertCircle className="size-3.5 shrink-0 text-destructive" />
                    ) : (
                      <span className="size-2 shrink-0 rounded-full bg-amber-500/80" />
                    )}
                    <span className="font-mono text-[11px] font-medium text-foreground">{nd.node_id}</span>
                    <span className="text-[11px] text-muted-foreground">({nd.kind})</span>
                  </div>
                  <div className="truncate pl-5 text-[11px] text-muted-foreground">
                    {nd.summary || nd.title}
                  </div>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className={`rounded border px-1.5 py-0.5 font-mono text-[10px] ${verdictBadgeClass(nd.verdict)}`}>
                    {nd.verdict}
                  </span>
                  {nd.artifact_relpath && (
                    <Button
                      className="h-6 px-2 text-[10px]"
                      onClick={() => openArtifactInRightRail(active.campaign_dir, nd.artifact_relpath, nd.artifact_relpath)}
                      size="sm"
                      type="button"
                      variant="ghost"
                    >
                      Preview
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>

          {active.recent_events && active.recent_events.length > 0 && (
            <div className="mt-3">
              <div className="mb-1 text-[11px] font-medium text-muted-foreground">
                Live 6-Guild Activity Stream (`swarm_telemetry.jsonl`)
              </div>
              <div className="max-h-36 overflow-y-auto rounded-md border border-border/50 bg-background/80 p-2 font-mono text-[10px] text-muted-foreground">
                {active.recent_events.slice(-12).map((ev, idx) => (
                  <div className="truncate py-0.5" key={idx}>
                    [{String(ev.utc ?? '')}] <span className="text-foreground">{String(ev.event ?? '')}</span>{' '}
                    {ev.node_id ? `(${String(ev.node_id)}) ` : ''}
                    {ev.summary ? `— ${String(ev.summary)}` : ''}
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-border/40 pt-2.5">
            <input
              className="min-w-48 flex-1 rounded-md border border-border/70 bg-background px-2 py-1 font-mono text-[11px]"
              onChange={e => setGithubRepoDraft(e.target.value)}
              placeholder="Private GitHub repo for milestone backup (e.g. owner/private-campaign)"
              type="text"
              value={githubRepoDraft}
            />
            <Button
              disabled={busyAction !== null || !githubRepoDraft.trim()}
              onClick={() => void runAction('push', { remote_repo: githubRepoDraft.trim() })}
              size="sm"
              type="button"
              variant="outline"
            >
              Push Verified Milestone (Private Only)
            </Button>
          </div>
        </>
      )}
    </section>
  )
}
