import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  BookMarked,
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
  ScanText,
  Sparkles,
  Target,
  Wrench,
  XCircle,
} from 'lucide-react'
import { EmptyState } from '../components/EmptyState'
import { PageHero } from '../components/PageHero'
import { StatCard } from '../components/StatCard'
import { Tag, type Tone } from '../components/Tag'
import {
  api,
  type AgentCompareMetrics,
  type AgentCompareResponse,
  type AgentTask,
  type AgentTaskStep,
} from '../lib/api'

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

const STREAM_STEP_NAMES = ['diagnose', 'select', 'evidence', 'compose', 'persist']

const metricMeta: { key: keyof AgentCompareMetrics; label: string }[] = [
  { key: 'term_hits', label: '领域术语命中' },
  { key: 'structure_score', label: '结构完整度' },
  { key: 'citation_count', label: '引用条数' },
]

function toneFor(value: string): Tone {
  if (value === 'succeeded' || value === 'ok') return 'emerald'
  if (value === 'degraded') return 'amber'
  if (value === 'failed') return 'red'
  return 'slate'
}

function labelFor(value: string) {
  if (value === 'succeeded') return '准备就绪'
  if (value === 'degraded') return '部分降级'
  if (value === 'failed') return '未完成'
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

function todayKey() {
  const now = new Date()
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(
    now.getDate(),
  ).padStart(2, '0')}`
}

function CompareColumn({
  title,
  data,
  highlight = false,
}: {
  title: string
  data: { raw: string; metrics: AgentCompareMetrics }
  highlight?: boolean
}) {
  return (
    <div
      className={`rounded-xl border p-4 ${
        highlight ? 'border-emerald-200 bg-emerald-50/40' : 'border-slate-200 bg-white'
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-xs font-bold text-slate-800">{title}</h3>
        <span
          className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${
            data.metrics.json_valid
              ? 'bg-emerald-100 text-emerald-700'
              : 'bg-slate-100 text-slate-500'
          }`}
        >
          {data.metrics.json_valid ? 'JSON 有效' : 'JSON 无效'}
        </span>
      </div>
      <pre className="mt-3 max-h-56 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-white/80 p-3 text-[11px] leading-relaxed text-slate-600">
        {data.raw || '（本次没有输出）'}
      </pre>
    </div>
  )
}

function MetricComparison({
  generic,
  domain,
  delta,
}: {
  generic: AgentCompareMetrics
  domain: AgentCompareMetrics
  delta: Record<string, number> | null
}) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-bold text-slate-900">四项确定性指标</h3>
        <span className="text-[10px] text-slate-400">由后端代码统计，非模型自评</span>
      </div>
      <div className="mt-4 space-y-4">
        {metricMeta.map(({ key, label }) => {
          const genericValue = Number(generic[key])
          const domainValue = Number(domain[key])
          const max = Math.max(genericValue, domainValue, 1)
          const diff = delta?.[key] ?? domainValue - genericValue
          return (
            <div key={key}>
              <div className="flex items-center justify-between text-[11px]">
                <span className="font-medium text-slate-600">{label}</span>
                <span className="tabular-nums text-slate-500">
                  通用 {genericValue} → 领域 {domainValue}
                  <span
                    className={`ml-2 font-semibold ${
                      diff > 0 ? 'text-emerald-600' : diff < 0 ? 'text-red-500' : 'text-slate-400'
                    }`}
                  >
                    {diff > 0 ? `+${diff}` : diff}
                  </span>
                </span>
              </div>
              <div className="mt-1.5 grid grid-cols-2 gap-2">
                <div className="h-1.5 overflow-hidden rounded-full bg-slate-100">
                  <div
                    className="h-full rounded-full bg-slate-400"
                    style={{ width: `${Math.max(3, (genericValue / max) * 100)}%` }}
                  />
                </div>
                <div className="h-1.5 overflow-hidden rounded-full bg-emerald-100">
                  <div
                    className="h-full rounded-full bg-emerald-500"
                    style={{ width: `${Math.max(3, (domainValue / max) * 100)}%` }}
                  />
                </div>
              </div>
            </div>
          )
        })}
        <div className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-[11px]">
          <span className="font-medium text-slate-600">JSON 可解析</span>
          <span className="text-slate-500">
            通用 {generic.json_valid ? '是' : '否'} → 领域 {domain.json_valid ? '是' : '否'}
          </span>
        </div>
      </div>
    </div>
  )
}

export default function AgentTaskPage() {
  const [tab, setTab] = useState<'daily' | 'compare'>('daily')
  const [task, setTask] = useState<AgentTask | null>(null)
  const [history, setHistory] = useState<AgentTask[]>([])
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState(false)
  const [streamSteps, setStreamSteps] = useState<AgentTaskStep[]>([])
  const [error, setError] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [expandedCitation, setExpandedCitation] = useState<string | null>(null)
  const [showTrace, setShowTrace] = useState(false)

  const [compareKind, setCompareKind] = useState<'sentence' | 'option'>('sentence')
  const [compareId, setCompareId] = useState('')
  const [compare, setCompare] = useState<AgentCompareResponse | null>(null)
  const [comparing, setComparing] = useState(false)
  const [compareError, setCompareError] = useState('')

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

  const run = async (force: boolean) => {
    setRunning(true)
    setError('')
    setStreamSteps([])
    setShowTrace(true)
    setExpandedCitation(null)
    try {
      const created = await api.runAgentTaskStream(force, (step) => {
        setStreamSteps((prev) => [...prev, step])
      })
      setTask(created)
      setHistory((prev) =>
        [created, ...prev.filter((item) => item.task_id !== created.task_id)].slice(0, 10),
      )
    } catch {
      try {
        const created = await api.runAgentTask(force)
        setTask(created)
        setHistory((prev) =>
          [created, ...prev.filter((item) => item.task_id !== created.task_id)].slice(0, 10),
        )
      } catch (fallbackError) {
        setError(
          fallbackError instanceof Error ? fallbackError.message : '任务执行失败',
        )
      }
    } finally {
      setRunning(false)
    }
  }

  const targets = task?.result.targets
  const okSteps = task ? task.steps.filter((step) => step.status === 'ok').length : 0
  const totalMs = task
    ? task.steps.reduce((sum, step) => sum + step.duration_ms, 0)
    : 0
  const hasTodayTask = Boolean(task && task.created_at.slice(0, 10) === todayKey())
  const traceSteps = running && streamSteps.length ? streamSteps : task?.steps ?? []

  useEffect(() => {
    if (!targets) return
    setCompareId(compareKind === 'sentence' ? targets.sentence_id : targets.question_id)
  }, [targets, compareKind])

  const runCompare = async () => {
    const id = compareId.trim()
    if (!id) return
    setComparing(true)
    setCompareError('')
    try {
      setCompare(await api.compareAgentModes(compareKind, id))
    } catch (err) {
      setCompareError(
        err instanceof Error ? err.message : '领域对比暂时不可用，请稍后重试',
      )
    } finally {
      setComparing(false)
    }
  }

  return (
    <div className="space-y-6">
      <PageHero
        eyebrow="TODAY'S PLAN"
        title="今日学习任务"
        subtitle="每天一份可直接执行的学习清单：先复习到期词，再精读长难句，最后演练薄弱真题。"
        actions={
          <button
            type="button"
            onClick={() => run(hasTodayTask)}
            disabled={running}
            className="inline-flex items-center gap-2 rounded-lg bg-white px-4 py-2.5 text-sm font-semibold text-slate-900 transition-colors hover:bg-slate-100 disabled:opacity-60"
          >
            {running ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Play className="h-4 w-4" />
            )}
            {running
              ? '正在准备…'
              : hasTodayTask
                ? '换一组材料重生成'
                : '生成今日学习任务'}
          </button>
        }
      />

      <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1 shadow-sm">
        {(
          [
            { id: 'daily', label: '每日学习任务' },
            { id: 'compare', label: '领域增强对比' },
          ] as const
        ).map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setTab(item.id)}
            aria-pressed={tab === item.id}
            className={`rounded-md px-3.5 py-2 text-xs font-medium transition-colors ${
              tab === item.id
                ? 'bg-slate-900 text-white'
                : 'text-slate-500 hover:text-slate-800'
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {tab === 'daily' ? (
        <>
          {error ? (
            <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm leading-relaxed text-red-700">
              {error}。请稍后重试，或点击上方按钮重新生成任务。
            </div>
          ) : null}

          {loading && !task ? (
            <div className="animate-pulse space-y-4">
              <div className="grid gap-4 md:grid-cols-3">
                {[0, 1, 2].map((item) => (
                  <div key={item} className="h-40 rounded-xl bg-slate-200/70" />
                ))}
              </div>
              <div className="h-48 rounded-xl bg-slate-200/70" />
              <div className="h-32 rounded-xl bg-slate-200/70" />
            </div>
          ) : !task ? (
            <EmptyState
              icon={Bot}
              title="还没有今日学习任务"
              description="点击上方按钮，系统会结合你的学习记录，生成一份可直接执行的学习清单。"
              action={
                <button
                  type="button"
                  onClick={() => run(false)}
                  disabled={running}
                  className="inline-flex items-center gap-2 rounded-lg bg-slate-800 px-4 py-2.5 text-xs font-semibold text-white hover:bg-slate-900 disabled:opacity-60"
                >
                  生成今日学习任务
                  <Play className="h-3.5 w-3.5" />
                </button>
              }
            />
          ) : (
            <>
              {task.reason ? (
                <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm leading-relaxed text-amber-800">
                  本次任务做了降级处理：{task.reason}。你仍可以按下面的清单继续学习。
                </div>
              ) : null}

              {targets ? (
                <section aria-label="今日学习行动清单">
                  <div className="flex flex-wrap items-end justify-between gap-2">
                    <div>
                      <h2 className="text-base font-bold text-slate-900">
                        今日学习行动清单
                      </h2>
                      <p className="mt-1 text-xs text-slate-500">
                        {targets.passage_label} · 按顺序完成，效果最好
                      </p>
                    </div>
                    <span className="text-[11px] text-slate-400">点击卡片直接进入</span>
                  </div>
                  <div className="mt-3 grid gap-4 md:grid-cols-3">
                    <Link
                      to="/wordbook?mode=review"
                      className="group rounded-xl border border-amber-200 bg-amber-50/60 p-5 shadow-sm transition-all hover:-translate-y-0.5 hover:shadow-md"
                    >
                      <div className="flex items-center justify-between">
                        <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-100 text-amber-700">
                          <BookMarked className="h-5 w-5" />
                        </span>
                        <ArrowRight className="h-4 w-4 text-amber-400 transition-transform group-hover:translate-x-0.5" />
                      </div>
                      <p className="mt-4 text-sm font-bold text-slate-900">复习到期词</p>
                      <p className="mt-1 text-xs text-slate-600">
                        {targets.words.length} 个词等待回忆
                      </p>
                      <p className="mt-2 text-[11px] text-amber-700">
                        {targets.words
                          .slice(0, 3)
                          .map((word) => word.spelling)
                          .join(' · ') || '今天没有到期词'}
                      </p>
                    </Link>
                    <Link
                      to={`/sentence?sentenceId=${encodeURIComponent(targets.sentence_id)}`}
                      className="group rounded-xl border border-blue-200 bg-blue-50/60 p-5 shadow-sm transition-all hover:-translate-y-0.5 hover:shadow-md"
                    >
                      <div className="flex items-center justify-between">
                        <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-100 text-blue-700">
                          <ScanText className="h-5 w-5" />
                        </span>
                        <ArrowRight className="h-4 w-4 text-blue-400 transition-transform group-hover:translate-x-0.5" />
                      </div>
                      <p className="mt-4 text-sm font-bold text-slate-900">精读长难句</p>
                      <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-slate-600">
                        {targets.sentence_preview}
                      </p>
                      <p className="mt-2 text-[11px] text-blue-700">五步结构拆解</p>
                    </Link>
                    <Link
                      to={`/options?questionId=${encodeURIComponent(targets.question_id)}`}
                      className="group rounded-xl border border-emerald-200 bg-emerald-50/60 p-5 shadow-sm transition-all hover:-translate-y-0.5 hover:shadow-md"
                    >
                      <div className="flex items-center justify-between">
                        <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-100 text-emerald-700">
                          <Target className="h-5 w-5" />
                        </span>
                        <ArrowRight className="h-4 w-4 text-emerald-400 transition-transform group-hover:translate-x-0.5" />
                      </div>
                      <p className="mt-4 text-sm font-bold text-slate-900">演练薄弱真题</p>
                      <p className="mt-1 text-xs text-slate-600">
                        第 {targets.question_number} 题 · {targets.question_type}
                      </p>
                      <p className="mt-2 text-[11px] text-emerald-700">
                        {targets.passage_label}
                      </p>
                    </Link>
                  </div>
                </section>
              ) : null}

              <section className="grid gap-4 sm:grid-cols-3">
                <StatCard
                  label="今日状态"
                  value={labelFor(task.status)}
                  hint={task.llm_used ? 'AI 润色增强' : '智能规则引擎生成'}
                  icon={Bot}
                  accent={toneFor(task.status)}
                />
                <StatCard
                  label="学习内容"
                  value={`${targets?.words.length ?? 0} 词 · 1 句 · 1 题`}
                  hint={targets?.passage_label ?? '今日学习清单'}
                  icon={ListChecks}
                  accent="blue"
                />
                <StatCard
                  label="证据出处"
                  value={task.result.citations.length}
                  hint="每条结论都能展开原文"
                  icon={Quote}
                  accent="emerald"
                />
              </section>

              <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h2 className="text-sm font-bold text-slate-900">今日任务详情</h2>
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
                      点击任意条目展开真题原文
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

              <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
                <button
                  type="button"
                  onClick={() => setShowTrace((value) => !value)}
                  aria-expanded={showTrace}
                  className="flex w-full flex-wrap items-center justify-between gap-3 px-5 py-4 text-left transition-colors hover:bg-slate-50"
                >
                  <div className="flex items-center gap-3">
                    <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-100 text-slate-600">
                      <Wrench className="h-4 w-4" />
                    </span>
                    <div>
                      <p className="text-sm font-bold text-slate-900">AI 取证与执行过程</p>
                      <p className="mt-0.5 text-[11px] text-slate-400">
                        {running
                          ? `正在执行 ${streamSteps.length} / ${STREAM_STEP_NAMES.length} 步…`
                          : `已完成 ${okSteps} 步 · 调用 ${okSteps} 项工具 · 耗时 ${totalMs}ms`}
                      </p>
                    </div>
                  </div>
                  <span className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-500">
                    {showTrace ? '收起详情' : '展开取证详情'}
                    <ChevronDown
                      className={`h-3.5 w-3.5 transition-transform ${showTrace ? 'rotate-180' : ''}`}
                    />
                  </span>
                </button>
                {showTrace ? (
                  <ol className="space-y-3 border-t border-slate-100 px-5 py-4">
                    {traceSteps.map((step, index) => (
                      <li key={`${step.step}-${index}`} className="flex gap-3">
                        <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-slate-200 bg-slate-50">
                          {running && index === streamSteps.length - 1 ? (
                            <Loader2 className="h-4 w-4 animate-spin text-blue-500" />
                          ) : (
                            <StepIcon status={step.status} />
                          )}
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
                    {running && streamSteps.length === 0 ? (
                      <li className="flex items-center gap-3 text-xs text-slate-500">
                        <Loader2 className="h-4 w-4 animate-spin text-blue-500" />
                        正在启动今日任务…
                      </li>
                    ) : null}
                  </ol>
                ) : null}
              </section>

              <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h2 className="text-sm font-bold text-slate-900">历史学习任务</h2>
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
                          setShowTrace(false)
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
                          {item.result.targets?.passage_label ??
                            `${item.steps.length} 步`}{' '}
                          · {item.result.citations.length} 条引用
                        </span>
                      </button>
                    ))
                  )}
                </div>
              </section>
            </>
          )}
        </>
      ) : (
        <section className="space-y-4">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-violet-500" />
              <h2 className="text-sm font-bold text-slate-900">领域增强对比</h2>
            </div>
            <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
              同一份材料，分别用通用提示词与考研领域提示词生成，四项指标由后端代码统计。
            </p>
            <div className="mt-4 flex flex-wrap items-end gap-3">
              <label className="block">
                <span className="text-[10px] font-medium text-slate-400">材料类型</span>
                <select
                  value={compareKind}
                  onChange={(event) =>
                    setCompareKind(event.target.value as 'sentence' | 'option')
                  }
                  className="mt-1 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-700 outline-none focus:border-slate-400"
                >
                  <option value="sentence">长难句</option>
                  <option value="option">真题选项</option>
                </select>
              </label>
              <label className="block min-w-[240px] flex-1">
                <span className="text-[10px] font-medium text-slate-400">
                  材料 ID（当前任务已自动填入）
                </span>
                <input
                  value={compareId}
                  onChange={(event) => setCompareId(event.target.value)}
                  placeholder="也可粘贴题库中的 sentence / question id"
                  className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-xs text-slate-700 outline-none focus:border-slate-400"
                />
              </label>
              <button
                type="button"
                onClick={runCompare}
                disabled={comparing || !compareId.trim()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-slate-800 px-4 py-2.5 text-xs font-semibold text-white transition-colors hover:bg-slate-900 disabled:opacity-50"
              >
                {comparing ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Sparkles className="h-3.5 w-3.5" />
                )}
                {comparing ? '对比中…' : '开始对比'}
              </button>
            </div>
          </div>

          {compareError ? (
            <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              {compareError}
            </div>
          ) : null}

          {compare?.status === 'skipped' ? (
            <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-4 text-sm leading-relaxed text-amber-800">
              <p className="font-semibold">当前环境暂不生成对比数据</p>
              <p className="mt-1 text-xs">{compare.reason ?? '未配置模型 Key，系统不会伪造指标。'}</p>
            </div>
          ) : null}

          {compare?.status === 'failed' ? (
            <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              {compare.reason ?? '对比生成失败，请稍后重试。'}
            </div>
          ) : null}

          {compare?.status === 'ok' && compare.generic && compare.domain ? (
            <>
              <div className="grid gap-4 lg:grid-cols-2">
                <CompareColumn title="通用回答" data={compare.generic} />
                <CompareColumn title="考研领域回答" data={compare.domain} highlight />
              </div>
              <MetricComparison
                generic={compare.generic.metrics}
                domain={compare.domain.metrics}
                delta={compare.delta}
              />
            </>
          ) : null}
        </section>
      )}
    </div>
  )
}