import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import type { LucideIcon } from 'lucide-react'
import {
  BarChart3,
  Bot,
  BookMarked,
  BookOpenCheck,
  CalendarCheck,
  Layers,
  LayoutDashboard,
  LibraryBig,
  Menu,
  MessageSquareText,
  ScanText,
  Target,
  X,
} from 'lucide-react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import { useAppStore } from '../store/AppStore'
import { useAuth } from '../lib/auth'
import { GlobalDock } from './GlobalDock'
import { toneStyles, type Tone } from './Tag'

type NavTone = 'home' | 'feature' | 'default'

type NavItem = {
  to: string
  label: string
  icon: LucideIcon
  end?: boolean
  tone?: NavTone
  accent?: Tone
}

type NavGroup = {
  title: string
  items: NavItem[]
}

const navGroups: NavGroup[] = [
  {
    title: '今日学习',
    items: [
      { to: '/', label: '首页', icon: LayoutDashboard, end: true, tone: 'home' },
      { to: '/agent', label: 'Agent 任务台', icon: Bot, tone: 'feature', accent: 'violet' },
      { to: '/plan', label: '学习计划', icon: CalendarCheck, tone: 'feature', accent: 'blue' },
    ],
  },
  {
    title: '核心训练',
    items: [
      { to: '/sentence', label: '长难句拆解', icon: ScanText, tone: 'feature', accent: 'blue' },
      { to: '/options', label: '阅读真题训练', icon: Target, tone: 'feature', accent: 'emerald' },
      { to: '/chat', label: 'AI 对话', icon: MessageSquareText, tone: 'feature', accent: 'violet' },
      { to: '/wordbook', label: '我的单词本', icon: BookMarked, tone: 'feature', accent: 'amber' },
    ],
  },
  {
    title: '复盘沉淀',
    items: [
      { to: '/report', label: '学习报告', icon: BarChart3 },
      { to: '/library', label: '资料库', icon: Layers },
      { to: '/knowledge', label: '领域知识库', icon: LibraryBig },
    ],
  },
]

const pageTitles: Record<string, string> = {
  '/': '研英智学 · 考研英语智能备考',
  '/sentence': '长难句拆解 · 研英智学',
  '/options': '阅读真题训练 · 研英智学',
  '/library': '资料库 · 研英智学',
  '/agent': 'Agent 任务台 · 研英智学',
  '/chat': 'AI 对话 · 研英智学',
  '/plan': '学习计划 · 研英智学',
  '/wordbook': '我的单词本 · 研英智学',
  '/report': '学习报告 · 研英智学',
  '/knowledge': '领域知识库 · 研英智学',
}

function ScrollToTop() {
  const { pathname } = useLocation()
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'instant' })
  }, [pathname])
  useEffect(() => {
    document.title = pageTitles[pathname] ?? '研英智学'
  }, [pathname])
  return null
}

function SidebarContent({
  onNavigate,
  connected,
}: {
  onNavigate?: () => void
  connected: boolean
}) {
  const { user, logout } = useAuth()
  return (
    <div className="flex h-full flex-col px-4 py-6">
      <Link
        to="/"
        onClick={onNavigate}
        className="flex items-center gap-3 rounded-lg px-1 py-1"
      >
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-slate-800 text-white shadow-sm">
          <BookOpenCheck className="h-5 w-5" strokeWidth={1.8} />
        </span>
        <span className="min-w-0">
          <span className="block text-[15px] font-bold tracking-tight text-slate-900">
            研英智学
          </span>
          <span className="mt-0.5 block text-[9px] font-medium uppercase tracking-[0.16em] text-slate-400">
            Academic Studio
          </span>
        </span>
      </Link>

      {!connected ? (
        <p className="mt-4 flex items-center gap-1.5 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-[10px] text-amber-700">
          <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-amber-500" />
          本地数据模式，正在连接服务
        </p>
      ) : null}

      <div className="mt-6 space-y-6">
        {navGroups.map((group) => (
          <div key={group.title}>
            <p className="px-3 text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-400">
              {group.title}
            </p>
            <nav className="mt-2 space-y-1.5" aria-label={group.title}>
              {group.items.map(({ to, label, icon: Icon, end, tone, accent }) => {
                const accentStyles = accent ? toneStyles[accent] : null
                return (
                  <NavLink
                    key={to}
                    to={to}
                    end={end}
                    onClick={onNavigate}
                    className={({ isActive }) => {
                      const base =
                        'group flex items-center gap-3 rounded-lg transition-colors'
                      if (tone === 'home') {
                        return `${base} px-3.5 py-3 text-[14px] font-bold shadow-sm ${
                          isActive
                            ? 'bg-slate-900 text-white'
                            : 'border border-slate-200 bg-white text-slate-900 hover:border-slate-300 hover:bg-slate-50'
                        }`
                      }
                      if (tone === 'feature' && accentStyles) {
                        return `${base} border px-3 py-2.5 text-[13px] font-semibold shadow-sm ${
                          isActive
                            ? `${accentStyles.bar} border-transparent text-white`
                            : 'border-slate-200 bg-white text-slate-700 hover:border-slate-300 hover:bg-slate-50'
                        }`
                      }
                      return `${base} px-3 py-2.5 text-[13px] ${
                        isActive
                          ? 'bg-slate-100 font-semibold text-slate-900'
                          : 'font-medium text-slate-500 hover:bg-slate-50 hover:text-slate-800'
                      }`
                    }}
                  >
                    {({ isActive }) => (
                      <>
                        <Icon
                          className={`shrink-0 ${
                            tone === 'home' ? 'h-5 w-5' : 'h-[18px] w-[18px]'
                          } ${
                            isActive
                              ? tone === 'home' || tone === 'feature'
                                ? 'text-white'
                                : 'text-slate-800'
                              : accentStyles
                                ? accentStyles.icon
                                : tone === 'home'
                                  ? 'text-slate-700'
                                  : 'text-slate-400 group-hover:text-slate-600'
                          }`}
                          strokeWidth={tone === 'home' ? 2 : 1.8}
                        />
                        <span className="min-w-0 flex-1 truncate">{label}</span>
                        {isActive ? (
                          <span
                            className={`h-1.5 w-1.5 shrink-0 rounded-full ${
                              tone === 'home' || tone === 'feature'
                                ? 'bg-white'
                                : 'bg-slate-800'
                            }`}
                          />
                        ) : null}
                      </>
                    )}
                  </NavLink>
                )
              })}
            </nav>
          </div>
        ))}
      </div>

      <div className="mt-auto pt-6">
        <div className="border-t border-slate-200 pt-4">
          <div className="flex items-center justify-between gap-2">
            <div className="min-w-0">
              <p className="truncate text-[11px] font-semibold text-slate-700">
                {user?.username ?? ''}
              </p>
              <p className="text-[10px] text-slate-400">已登录</p>
            </div>
            <button
              type="button"
              onClick={() => {
                void logout()
              }}
              className="shrink-0 rounded-md border border-slate-200 px-2 py-1 text-[10px] font-medium text-slate-500 transition-colors hover:border-slate-300 hover:text-slate-800"
            >
              退出
            </button>
          </div>
          <p className="mt-3 text-[11px] font-medium text-slate-500">
            研英智学 · 考研英语智能备考
          </p>
          <Link
            to="/admin/workbench"
            className="mt-2 inline-block text-[10px] text-slate-400 transition-colors hover:text-slate-600"
          >
            内容管理
          </Link>
        </div>
      </div>
    </div>
  )
}

export function Layout({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false)
  const { pathname } = useLocation()
  const { connected } = useAppStore()

  useEffect(() => {
    setOpen(false)
  }, [pathname])

  useEffect(() => {
    if (!open) return
    const previous = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = previous
    }
  }, [open])

  return (
    <div className="min-h-screen bg-slate-50">
      <ScrollToTop />

      <aside className="fixed inset-y-0 left-0 z-40 hidden w-[240px] border-r border-slate-200 bg-white lg:block">
        <SidebarContent connected={connected} />
      </aside>

      {open ? (
        <button
          type="button"
          aria-label="关闭导航"
          onClick={() => setOpen(false)}
          className="fixed inset-0 z-30 bg-slate-900/30 backdrop-blur-[2px] lg:hidden"
        />
      ) : null}

      <aside
        className={`fixed inset-y-0 left-0 z-40 w-[240px] border-r border-slate-200 bg-white transition-transform duration-200 lg:hidden ${
          open ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <button
          type="button"
          aria-label="关闭导航"
          onClick={() => setOpen(false)}
          className="absolute right-3 top-3 flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700"
        >
          <X className="h-4 w-4" />
        </button>
        <SidebarContent
          connected={connected}
          onNavigate={() => setOpen(false)}
        />
      </aside>

      <div className="lg:pl-[240px]">
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-slate-200 bg-white/90 px-4 backdrop-blur lg:hidden">
          <Link to="/" className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-800 text-white">
              <BookOpenCheck className="h-4 w-4" />
            </span>
            <span className="text-sm font-bold text-slate-900">研英智学</span>
          </Link>
          <button
            type="button"
            aria-label="打开导航"
            onClick={() => setOpen(true)}
            className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 text-slate-500 hover:bg-slate-50"
          >
            <Menu className="h-4 w-4" />
          </button>
        </header>

        <main className="mx-auto w-full max-w-[1240px] px-4 pt-6 pb-24 sm:px-6 lg:px-8 lg:pt-8">
          {children}
        </main>
      </div>

      <GlobalDock />
    </div>
  )
}
