import { useEffect, useState, type FormEvent } from 'react'
import {
  ArrowRight,
  BookMarked,
  BookOpenCheck,
  Bot,
  CalendarCheck,
  ChevronRight,
  LibraryBig,
  MessageSquareText,
  ScanText,
  Settings2,
  Sparkles,
  Target,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { FeatureCard } from '../components/FeatureCard'
import { PageHero } from '../components/PageHero'
import { SectionHeader } from '../components/SectionHeader'
import { StatCard } from '../components/StatCard'
import { Tag } from '../components/Tag'
import {
  api,
  type InsightsResponse,
  type MetaInfo,
  type PlanSettings,
} from '../lib/api'
import { formatRelative } from '../lib/format'
import { useAppStore } from '../store/AppStore'

const features = [
  {
    to: '/agent',
    title: 'Agent 任务台',
    description:
      '每天一份可直接执行的学习清单：复习到期词、精读长难句、演练薄弱真题。',
    icon: Bot,
    accent: 'violet' as const,
  },
  {
    to: '/sentence',
    title: '长难句拆解',
    description:
      '按五步法拆到主干、从句与修饰，英文原句保留完整语境，不做碎片化翻译。',
    icon: ScanText,
    accent: 'blue' as const,
  },
  {
    to: '/options',
    title: '阅读真题训练',
    description:
      '左栏题干与定位句，右栏 A / B / C / D 逐项标注陷阱类型，最后回到解题路径。',
    icon: Target,
    accent: 'emerald' as const,
  },
  {
    to: '/chat',
    title: 'AI 对话',
    description:
      '把 Agent 当作随叫随到的辅导老师，围绕句子、选项与复习计划连续追问。',
    icon: MessageSquareText,
    accent: 'violet' as const,
  },
  {
    to: '/wordbook',
    title: '我的单词本',
    description:
      '阅读中沉淀生词，按艾宾浩斯间隔安排复习，掌握度与下次复习时间一目了然。',
    icon: BookMarked,
    accent: 'amber' as const,
  },
]

const emptyGoal = {
  exam_type: '',
  exam_date: '',
  daily_minutes: 60,
  target_score: 70,
}

export default function DashboardPage() {
  const { words, records, dueWords, connected } = useAppStore()
  const [meta, setMeta] = useState<MetaInfo | null>(null)
  const [metaFailed, setMetaFailed] = useState(false)
  const [insights, setInsights] = useState<InsightsResponse | null>(null)
  const [settings, setSettings] = useState<PlanSettings | null>(null)
  const [goalForm, setGoalForm] = useState(emptyGoal)
  const [savingGoal, setSavingGoal] = useState(false)
  const [savedGoal, setSavedGoal] = useState(false)

  useEffect(() => {
    let alive = true
    api
      .getMeta()
      .then((data) => {
        if (alive) setMeta(data)
      })
      .catch(() => {
        if (alive) setMetaFailed(true)
      })
    return () => {
      alive = false
    }
  }, [])

  useEffect(() => {
    let alive = true
    api
      .getInsights()
      .then((data) => {
        if (alive) setInsights(data)
      })
      .catch(() => {
        // Today's center is an enhancement; the dashboard still renders.
      })
    return () => {
      alive = false
    }
  }, [])

  useEffect(() => {
    let alive = true
    api
      .getPlanSettings()
      .then((data) => {
        if (!alive) return
        setSettings(data)
        setGoalForm({
          exam_type: data.exam_type,
          exam_date: data.exam_date,
          daily_minutes: data.daily_minutes,
          target_score: data.target_score,
        })
      })
      .catch(() => {
        // Goal card simply stays hidden until settings are available.
      })
    return () => {
      alive = false
    }
  }, [])

  const saveGoal = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setSavingGoal(true)
    try {
      const updated = await api.updatePlanSettings(goalForm)
      setSettings(updated)
      setGoalForm({
        exam_type: updated.exam_type,
        exam_date: updated.exam_date,
        daily_minutes: updated.daily_minutes,
        target_score: updated.target_score,
      })
      setInsights(await api.getInsights())
      setSavedGoal(true)
      window.setTimeout(() => setSavedGoal(false), 2000)
    } catch {
      // Keep the form values so the user can retry.
    } finally {
      setSavingGoal(false)
    }
  }

  const metaLoading = !meta && !metaFailed
  const averageFamiliarity =
    words.length > 0
      ? words.reduce((sum, word) => sum + word.familiarity, 0) / words.length
      : 0
  const recentRecords = records.slice(0, 5)
  const showGoalCard = Boolean(insights && insights.exam_countdown === null)

  return (
    <div className="space-y-6">
      <PageHero
        eyebrow="KAOYAN ENGLISH STUDIO"
        title="今天，从一份清晰的学习清单开始"
        subtitle="不用想先学什么：Agent 会结合你的练习记录，安排今天的词汇、长难句与真题。"
        actions={
          <>
            <Link
              to="/agent"
              className="inline-flex items-center gap-2 rounded-lg bg-white px-4 py-2.5 text-sm font-semibold text-slate-900 transition-colors hover:bg-slate-100"
            >
              进入今日学习任务
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              to="/options"
              className="inline-flex items-center gap-2 rounded-lg border border-white/15 bg-white/5 px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-white/10"
            >
              去刷真题
            </Link>
          </>
        }
      />

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard
          label="真题篇章"
          value={meta ? meta.passage_count : '—'}
          loading={metaLoading}
          hint={
            meta
              ? `${meta.question_count} 道题目 · ${meta.sentence_count} 个句子 · 点击浏览`
              : metaFailed
                ? '服务连接中，请稍后重试'
                : '正在读取题库'
          }
          icon={BookOpenCheck}
          accent="blue"
          to="/library?tab=exams"
        />
        <StatCard
          label="大纲词汇"
          value={meta ? meta.vocab_count.toLocaleString('zh-CN') : '—'}
          loading={metaLoading}
          hint={
            meta
              ? '历年考研大纲核心词汇 · 点击检索'
              : metaFailed
                ? '服务连接中，请稍后重试'
                : '正在读取词库'
          }
          icon={LibraryBig}
          accent="cyan"
          to="/library?tab=vocab"
        />
        <StatCard
          label="我的单词本"
          value={words.length}
          hint={`平均掌握度 ${Math.round(averageFamiliarity * 100)}% · 点击复习`}
          icon={BookMarked}
          accent="amber"
          to="/wordbook"
        />
        <StatCard
          label="已练习"
          value={records.length}
          hint={connected ? '答题轨迹实时同步 · 点击看报告' : '答题记录自动沉淀'}
          icon={Target}
          accent="violet"
          to="/report"
        />
      </div>

      {!insights ? (
        <div className="animate-pulse space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="h-4 w-48 rounded bg-slate-200/80" />
          <div className="h-3 w-72 rounded bg-slate-200/60" />
          <div className="grid gap-3 pt-2 sm:grid-cols-3">
            {[0, 1, 2].map((item) => (
              <div key={item} className="h-14 rounded-lg bg-slate-200/60" />
            ))}
          </div>
        </div>
      ) : (
      <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        <div className="flex flex-col gap-3 p-5 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0">
            <p className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Sparkles className="h-4 w-4 shrink-0 text-slate-400" strokeWidth={1.8} />
              {insights
                ? `${insights.greeting}，今天从这里开始`
                : '今日学习中心'}
            </p>
            <p className="mt-1.5 text-[11px] leading-relaxed text-slate-500">
              {insights
                ? `连续练习 ${insights.streak_days} 天 · 到期单词 ${insights.due_word_count} 个${
                    insights.weakest_type
                      ? ` · 最薄弱：${insights.weakest_type.type} ${Math.round(
                          insights.weakest_type.accuracy * 100,
                        )}%`
                      : ' · 各题型均达标'
                  }${
                    insights.exam_countdown !== null && insights.exam_countdown > 0
                      ? ` · 距考试 ${insights.exam_countdown} 天`
                      : ''
                  }`
                : `今天有 ${dueWords.length} 个单词到期`}
            </p>
          </div>
          <Link
            to="/agent"
            className="inline-flex shrink-0 items-center gap-1.5 rounded-lg bg-slate-800 px-3.5 py-2 text-xs font-semibold text-white transition-colors hover:bg-slate-900"
          >
            <Bot className="h-3.5 w-3.5" />
            一键生成 / 查看今日 Agent 任务
          </Link>
        </div>

        <div className="grid gap-3 border-t border-slate-100 px-5 py-4 sm:grid-cols-3">
          <Link
            to="/wordbook?mode=review"
            className="flex items-center gap-2.5 rounded-lg border border-amber-100 bg-amber-50/60 px-3 py-2.5 transition-colors hover:bg-amber-50"
          >
            <BookMarked className="h-4 w-4 shrink-0 text-amber-600" />
            <span className="min-w-0">
              <span className="block text-[11px] font-semibold text-slate-800">
                复习到期词
              </span>
              <span className="block text-[10px] text-slate-500">
                {dueWords.length} 个等待回忆
              </span>
            </span>
          </Link>
          <Link
            to="/agent"
            className="flex items-center gap-2.5 rounded-lg border border-violet-100 bg-violet-50/60 px-3 py-2.5 transition-colors hover:bg-violet-50"
          >
            <Bot className="h-4 w-4 shrink-0 text-violet-600" />
            <span className="min-w-0">
              <span className="block text-[11px] font-semibold text-slate-800">
                今日 Agent 任务
              </span>
              <span className="block text-[10px] text-slate-500">
                {insights?.plan_ready ? '今天的学习清单已生成' : '点击生成今日清单'}
              </span>
            </span>
          </Link>
          <Link
            to="/report"
            className="flex items-center gap-2.5 rounded-lg border border-blue-100 bg-blue-50/60 px-3 py-2.5 transition-colors hover:bg-blue-50"
          >
            <CalendarCheck className="h-4 w-4 shrink-0 text-blue-600" />
            <span className="min-w-0">
              <span className="block text-[11px] font-semibold text-slate-800">
                查看学习报告
              </span>
              <span className="block text-[10px] text-slate-500">
                正确率与薄弱题型
              </span>
            </span>
          </Link>
        </div>

        {insights?.today_tasks.length ? (
          <div className="border-t border-slate-100 px-5 py-3">
            <div className="flex flex-wrap gap-2">
              {insights.today_tasks.map((task) => (
                <Link
                  key={task.id}
                  to={task.link || '/options'}
                  className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-[11px] font-medium text-slate-600 transition-colors hover:border-slate-300 hover:bg-white hover:text-slate-900"
                >
                  {task.title}
                </Link>
              ))}
            </div>
          </div>
        ) : null}

        {insights?.suggestions.length ? (
          <div className="border-t border-slate-100 px-5 py-3">
            <ul className="space-y-1.5">
              {insights.suggestions.slice(0, 2).map((text) => (
                <li
                  key={text}
                  className="flex items-start gap-2 text-[11px] leading-relaxed text-slate-500"
                >
                  <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-slate-300" />
                  {text}
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </section>
      )}

      {showGoalCard ? (
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center gap-2">
            <Settings2 className="h-4 w-4 text-slate-500" />
            <h2 className="text-sm font-bold text-slate-900">设置我的备考目标</h2>
          </div>
          <p className="mt-1 text-[11px] text-slate-500">
            设置后首页会显示考试倒计时，Agent 也会按你的报考科目优先选题。
          </p>
          <form
            onSubmit={saveGoal}
            className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-5"
          >
            <label className="block">
              <span className="text-[10px] font-medium text-slate-400">报考科目</span>
              <select
                value={goalForm.exam_type}
                onChange={(event) =>
                  setGoalForm((prev) => ({ ...prev, exam_type: event.target.value }))
                }
                className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-700 outline-none focus:border-slate-400"
              >
                <option value="">不限</option>
                <option value="英语一">英语一</option>
                <option value="英语二">英语二</option>
              </select>
            </label>
            <label className="block">
              <span className="text-[10px] font-medium text-slate-400">考试日期</span>
              <input
                type="date"
                value={goalForm.exam_date}
                onChange={(event) =>
                  setGoalForm((prev) => ({ ...prev, exam_date: event.target.value }))
                }
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-xs text-slate-700 outline-none focus:border-slate-400"
              />
            </label>
            <label className="block">
              <span className="text-[10px] font-medium text-slate-400">
                每日时长（分钟）
              </span>
              <input
                type="number"
                min={10}
                max={480}
                step={5}
                value={goalForm.daily_minutes}
                onChange={(event) =>
                  setGoalForm((prev) => ({
                    ...prev,
                    daily_minutes: Number(event.target.value),
                  }))
                }
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-xs text-slate-700 outline-none focus:border-slate-400"
              />
            </label>
            <label className="block">
              <span className="text-[10px] font-medium text-slate-400">目标分数</span>
              <input
                type="number"
                min={0}
                max={100}
                step={5}
                value={goalForm.target_score}
                onChange={(event) =>
                  setGoalForm((prev) => ({
                    ...prev,
                    target_score: Number(event.target.value),
                  }))
                }
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-xs text-slate-700 outline-none focus:border-slate-400"
              />
            </label>
            <button
              type="submit"
              disabled={savingGoal}
              className="self-end rounded-lg bg-slate-800 px-4 py-2.5 text-xs font-semibold text-white transition-colors hover:bg-slate-900 disabled:opacity-60"
            >
              {savedGoal ? '已保存' : savingGoal ? '保存中…' : '保存目标'}
            </button>
          </form>
        </section>
      ) : null}

      <section>
        <SectionHeader
          title="核心功能"
          action={
            <Tag tone={connected ? 'emerald' : 'amber'} dot>
              {connected ? '实时同步中' : '本地模式'}
            </Tag>
          }
        />
        <div className="grid gap-4 sm:grid-cols-2">
          {features.map((feature) => (
            <FeatureCard
              key={feature.to}
              {...feature}
              meta={
                feature.to === '/agent'
                  ? '每日一份 · 直接可执行'
                  : feature.to === '/sentence'
                    ? '五步结构拆解 · 还原长难句'
                    : feature.to === '/options'
                      ? meta
                        ? `${meta.question_count} 题 · ${meta.trap_count} 类陷阱`
                        : '等待题库数据'
                      : feature.to === '/chat'
                        ? '查真题与词库 · 随时追问'
                        : `${words.length} 个词 · ${dueWords.length} 待复习`
              }
            />
          ))}
        </div>
      </section>

      <section>
        <SectionHeader
          title="最近练习"
          action={
            <Link
              to="/report"
              className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 transition-colors hover:text-slate-800"
            >
              全部记录
              <ChevronRight className="h-3.5 w-3.5" />
            </Link>
          }
        />
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="hidden grid-cols-[1fr_100px_120px] border-b border-slate-100 bg-slate-50/70 px-5 py-3 text-[11px] font-medium text-slate-400 sm:grid">
            <span>题型</span>
            <span>结果</span>
            <span className="text-right">时间</span>
          </div>
          {recentRecords.length > 0 ? (
            recentRecords.map((record) => (
              <div
                key={record.id}
                className="flex items-center justify-between gap-3 border-b border-slate-100 px-5 py-3.5 last:border-b-0 sm:grid sm:grid-cols-[1fr_100px_120px]"
              >
                <div className="flex min-w-0 items-center gap-2">
                  <Tag tone="violet">{record.questionType}</Tag>
                  <span className="truncate text-xs text-slate-500">
                    选 {record.userAnswer} · 答案 {record.correctAnswer}
                  </span>
                </div>
                <div>
                  <Tag tone={record.isCorrect ? 'emerald' : 'red'} dot>
                    {record.isCorrect ? '正确' : '错误'}
                  </Tag>
                </div>
                <span className="hidden text-right text-[11px] text-slate-400 sm:block">
                  {formatRelative(record.time)}
                </span>
              </div>
            ))
          ) : (
            <div className="px-5 py-10 text-center text-xs text-slate-400">
              还没有练习记录，去「阅读真题训练」开始第一题。
            </div>
          )}
        </div>
      </section>
    </div>
  )
}
