import { useEffect, useState } from 'react'
import {
  Bot,
  CheckCircle2,
  ChevronDown,
  Clock,
  ListChecks,
  Loader2,
  MinusCircle,
  Play,
  Quote,
  RefreshCw,
  Wrench,
  XCircle,
} from 'lucide-react'
import { EmptyState } from '../components/EmptyState'
import { PageHero } from '../components/PageHero'
import { StatCard } from '../components/StatCard'
import { Tag, type Tone } from '../components/Tag'
import { api, type AgentTask, type AgentTaskStep } from '../lib/api'

const stepLabels: Record<string, string> = {
  diagnose: '诊断学情',
  select: '选定今日材料',
  evidence: '词库与真题取证',
  compose: '组装任务',
  persist: '落库归档',
}

const statusFilters = [
  { value: '', label: '全部' },
  { value: 'succeeded', label: '成功' },
  { value: 'degraded', label: '降级' },
  { value: 'failed', label: '失败' },
]

function toneFor(value: string): Tone {
  if (value === 'succeeded' || value === 'ok') return 'emerald'
  if (value === 'degraded') return 'amber'
  if (value === 'failed') return 'red'
  return 'slate'
}

function labelFor(value: string) {
  if (value === 'succeeded') return '成功'
  if (value === 'degraded') return '降级'
  if (value === 'failed') return '失败'
  if (value === 'ok') return '完成'
  if (value === 'skipped') return '跳过'
  return value
}

function StepIcon({ status }: { status: AgentTaskStep['status'] }) {
  if (status === 'ok') {
    return <CheckCircle2 className="h-4 w-4 text-emerald-600" />
  }
  if (status === 'failed') {
    return <XCircle className="h-4 w-4 text-red-600" />
  }
  return <MinusCircle className="h-4 w-4 text-slate-400" />
}

export default function AgentTaskPage() {
  const [task, setTask] = useState<AgentTask | null>(null)
  const [history, setHistory] = useState<AgentTask[]>([])
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [expandedCitation, setExpandedCitation] = useState<string | null>(null)

  const load = async (status = statusFilter) => {
    setLoading(true)
    try {
      const data = await api.listAgentTasks(status, 10)
      setHistory(data.items)
      setTask((current) => current ?? data.items[0] ?? null)
      setError('')
    } catch (err) {
      setError(err instanceof Error ? err.message : '读取任务记录失败')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const changeFilter = (value: string) => {
    setStatusFilter(value)
    void load(value)
  }

  const run = async () => {
    setRunning(true)
    try {
      const created = await api.runAgentTask(true)
      setTask(created)
      setHistory((prev) =>
        [created, ...prev.filter((item) => item.task_id !== created.task_id)].slice(0, 10),
      )
      setError('')
      setExpandedCitation(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : '任务执行失败')
    } finally {
      setRunning(false)
    }
  }

  const okSteps = task ? task.steps.filter((step) => step.status === 'ok').length : 0

  return (
    <div className="space-y-6">
      <PageHero
        eyebrow="DOMAIN AGENT"
        title="Agent 任务台"
        subtitle="点右上角「跑一次学习任务」即可开始。一次任务完成「诊断学情 → 选定材料 → 词库与真题取证 → 组装结论 → 落库归档」，每一步都可回放。"
        actions={
          <button
            type="button"
            onClick={run}
            disabled={running}
            className="inline-flex items-center gap-2 rounded-lg bg-white px-4 py-2.5 text-sm font-semibold text-slate-900 transition-colors hover:bg-slate-100 disabled:opacity-60"
          >
            {running ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Play className="h-4 w-4" />
            )}
            {running ? '正在执行…' : '跑一次学习任务'}
          </button>
        }
      />

      {error ? (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm leading-relaxed text-red-700">
          {error}。可点击「重试」或运行「跑一次学习任务」重新生成；无 LLM Key 时系统会走确定性模板。
        </div>
      ) : null}

      {loading && !task ? (
        <div
          role="status"
          className="flex items-center justify-center rounded-xl border border-slate-200 bg-white p-8 text-sm text-slate-500"
        >
          <Loader2 className="mr-2 h-4 w-4 animate-spin" />
          正在读取任务记录…
        </div>
      ) : !task ? (
        <EmptyState
          icon={Bot}
          title="还没有执行过 Agent 任务"
          description="点击「跑一次学习任务」，系统会在 1 秒内完成诊断、选题、取证与落库。"
          action={
            <button
              type="button"
              onClick={run}
              disabled={running}
              className="inline-flex items-center gap-2 rounded-lg bg-slate-800 px-4 py-2.5 text-xs font-semibold text-white hover:bg-slate-900 disabled:opacity-60"
            >
              跑一次学习任务
              <Play className="h-3.5 w-3.5" />
            </button>
          }
        />
      ) : (
        <>
          {task.reason ? (
            <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm leading-relaxed text-amber-800">
              <span className="font-semibold">降级原因：</span>
              {task.reason}
            </div>
          ) : null}

          <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="任务状态"
              value={labelFor(task.status)}
              hint={`${task.task_type} · ${task.llm_used ? 'LLM 已润色' : '确定性生成'} · ${task.reused ? '复用今日任务' : '本次新建'}`}
              icon={Bot}
              accent={toneFor(task.status)}
            />
            <StatCard
              label="执行步骤"
              value={task.steps.length}
              hint={`${okSteps} 步完成`}
              icon={ListChecks}
              accent="blue"
            />
            <StatCard
              label="工具调用"
              value={okSteps}
              hint="报告、词库与真题工具"
              icon={Wrench}
              accent="cyan"
            />
            <StatCard
              label="引用条数"
              value={task.result.citations.length}
              hint="点击引用可展开原文"
              icon={Quote}
              accent="emerald"
            />
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-bold text-slate-900">任务执行轨迹</h2>
              <span className="text-[11px] text-slate-400">
                {task.created_at.replace('T', ' ')}
              </span>
            </div>
            <ol className="mt-4 space-y-3">
              {task.steps.map((step, index) => (
                <li key={`${step.step}-${index}`} className="flex gap-3">
                  <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-slate-200 bg-slate-50">
                    <StepIcon status={step.status} />
                  </span>
                  <div className="min-w-0 flex-1 rounded-lg border border-slate-100 bg-slate-50/60 px-3 py-2.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-xs font-semibold text-slate-900">
                        {stepLabels[step.step] ?? step.step}
                      </span>
                      <span className={`agent-step-status ${step.status}`}>
                        {labelFor(step.status)}
                      </span>
                      <span className="agent-step-tool rounded bg-white px-1.5 py-0.5 font-mono text-[10px] text-slate-500">
                        {step.tool}
                      </span>
                      <span className="inline-flex items-center gap-1 text-[10px] text-slate-400">
                        <Clock className="h-3 w-3" />
                        {step.duration_ms}ms
                      </span>
                    </div>
                    <p className="mt-1 break-words text-xs leading-relaxed text-slate-600">
                      {step.summary}
                    </p>
                  </div>
                </li>
              ))}
            </ol>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-bold text-slate-900">今日任务</h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">
              {task.result.intro}
            </p>
            <div className="mt-4 grid gap-3 md:grid-cols-2">
              {task.result.sections.map((section) => (
                <div
                  key={section.title}
                  className="rounded-lg border border-slate-100 bg-slate-50/60 p-4"
                >
                  <h3 className="text-xs font-bold text-slate-800">{section.title}</h3>
                  {section.body ? (
                    <p className="mt-1.5 break-words text-xs leading-relaxed text-slate-600">
                      {section.body}
                    </p>
                  ) : null}
                  {section.code ? (
                    <p className="mt-1.5 rounded bg-white px-2 py-1 font-mono text-[11px] text-slate-500">
                      {section.code}
                    </p>
                  ) : null}
                  {section.items?.length ? (
                    <ul className="mt-2 space-y-1">
                      {section.items.map((item, index) => (
                        <li
                          key={`${section.title}-${index}`}
                          className="break-words text-xs leading-relaxed text-slate-600"
                        >
                          {item}
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </div>
              ))}
            </div>
          </section>

          {task.result.citations.length ? (
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="text-sm font-bold text-slate-900">
                引用出处
                <span className="ml-2 text-[11px] font-normal text-slate-400">
                  点击任意条目展开原文
                </span>
              </h2>
              <ul className="mt-3 space-y-2">
                {task.result.citations.map((citation) => (
                  <li key={citation.id}>
                    <button
                      type="button"
                      onClick={() =>
                        setExpandedCitation(
                          expandedCitation === citation.id ? null : citation.id,
                        )
                      }
                      className="w-full rounded-lg border border-slate-100 bg-slate-50/60 px-3 py-2 text-left transition-colors hover:border-slate-200 hover:bg-slate-50"
                      aria-expanded={expandedCitation === citation.id}
                    >
                      <span className="flex items-center justify-between gap-2">
                        <span className="text-[11px] font-semibold text-slate-500">
                          {citation.source}
                        </span>
                        <ChevronDown
                          className={`h-3.5 w-3.5 shrink-0 text-slate-400 transition-transform ${
                            expandedCitation === citation.id ? 'rotate-180' : ''
                          }`}
                        />
                      </span>
                      {expandedCitation === citation.id ? (
                        <span className="mt-1.5 block break-words rounded-lg bg-white px-2 py-1.5 text-xs leading-relaxed text-slate-700">
                          {citation.text}
                        </span>
                      ) : (
                        <span className="mt-1 block truncate text-xs text-slate-500">
                          {citation.text}
                        </span>
                      )}
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-sm font-bold text-slate-900">最近任务</h2>
              <div className="flex flex-wrap items-center gap-2">
                {statusFilters.map((item) => (
                  <button
                    key={item.value}
                    type="button"
                    onClick={() => changeFilter(item.value)}
                    className={`rounded-lg border px-2.5 py-1.5 text-[11px] font-medium transition-colors ${
                      statusFilter === item.value
                        ? 'border-slate-800 bg-slate-900 text-white'
                        : 'border-slate-200 bg-white text-slate-500 hover:bg-slate-50'
                    }`}
                  >
                    {item.label}
                  </button>
                ))}
                <button
                  type="button"
                  onClick={() => load()}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1.5 text-[11px] font-medium text-slate-500 hover:bg-slate-50"
                >
                  <RefreshCw className="h-3 w-3" />
                  刷新
                </button>
              </div>
            </div>
            <div className="mt-3 space-y-2">
              {history.length === 0 ? (
                <p className="rounded-lg border border-dashed border-slate-200 px-3 py-6 text-center text-xs text-slate-400">
                  当前筛选下没有任务记录
                </p>
              ) : (
                history.map((item) => (
                  <button
                    key={item.task_id}
                    type="button"
                    onClick={() => {
                      setTask(item)
                      setExpandedCitation(null)
                    }}
                    className={`flex w-full flex-wrap items-center gap-3 rounded-lg border px-3 py-2.5 text-left transition-colors ${
                      item.task_id === task.task_id
                        ? 'border-slate-300 bg-slate-50'
                        : 'border-slate-100 hover:bg-slate-50'
                    }`}
                  >
                    <Tag tone={toneFor(item.status)}>{labelFor(item.status)}</Tag>
                    <span className="text-xs text-slate-600">
                      {item.created_at.replace('T', ' ')}
                    </span>
                    <span className="text-[11px] text-slate-400">
                      {item.steps.length} 步 · {item.result.citations.length} 条引用
                    </span>
                  </button>
                ))
              )}
            </div>
          </section>
        </>
      )}
    </div>
  )
}