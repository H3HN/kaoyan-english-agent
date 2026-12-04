import type { StudyRecord, Word } from '../types'

const BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? '/api'

export interface ToolCall {
  tool: string
  args?: Record<string, unknown>
  summary: string
  duration_ms: number
}

export interface Citation {
  id: string
  source: string
  year: number
  exam_type: string
  text: string
  grammar_tags: string[]
}

export interface VocabEntry {
  word: string
  matched: string | null
  in_syllabus: boolean
  level: string
  basic_meaning: string
  rare_meaning: string | null
  exam_frequency: number
  source: string
}

export interface VocabRow {
  word: string
  basic_meaning: string
  rare_meaning: string | null
  level: string
  exam_frequency: number
}

export interface VocabListResponse {
  items: VocabRow[]
  total: number
}

export interface SentenceWorkflow {
  sentence: {
    id: string
    passage_id: string
    year: number
    exam_type: string
    text_number: number
    paragraph: number
    sentence_index: number
    text: string
    grammar_tags: string[]
    source: string
  }
  vocabulary: VocabEntry[]
  vocabulary_all_count: number
  citations: Citation[]
  tool_trace: ToolCall[]
}

export interface OptionWorkflow {
  question: {
    id: string
    year: number
    exam_type: string
    text_number: number
    number: number
    question_type: string
    content: string
    options: Record<string, string>
    correct_answer: string
    analysis: Record<string, { trapType: string; explanation: string }>
    steps: string[]
    source_sentence_id: string
  }
  source_sentence: {
    id: string
    text: string
    source: string
    grammar_tags: string[]
  } | null
  citations: Citation[]
  is_correct: boolean | null
  selected_trap: string | null
  record: {
    id: string
    questionId: string
    questionType: string
    userAnswer: string
    correctAnswer: string
    isCorrect: boolean
    trapType: string
    time: string
  } | null
  tool_trace: ToolCall[]
}

export interface FullQuestion {
  id: string
  number: number
  questionType: string
  content: string
  options: Record<string, string>
  correctAnswer: string
  analysis?: Partial<Record<string, { trapType?: string | null; explanation?: string | null } | null>> | null
  steps?: string[] | null
  location: string
  sourceSentence: string
  sourceSentenceId?: string | null
  answerSource?: 'provided' | 'inferred' | 'manual' | 'unknown'
  answerSourceNote?: string
  reviewStatus?: string
  locationStatus?: string
  sourceQuote?: string
  sourceHighlights: string[]
  passage: string
  passageId: string
  year: number
  examType: string
  textNumber: number
}

export interface ImportExamPayload {
  year: number
  exam_type: string
  text_number: number
  passage: string
  question_type: string
  content: string
  options: Record<string, string>
  correct_answer: string
}

export interface AutoImportPayload {
  url?: string
  text?: string
  year: number
  exam_type: string
  text_number: number
  answer_key?: string
  answer_source_note?: string
}

export interface AutoImportResponse {
  ok: boolean
  passage_id: string
  question_ids: string[]
  analysis_source: 'deepseek' | 'fallback'
  answer_source: 'provided' | 'inferred'
  review_status?: string
  warnings?: string[]
  questions: FullQuestion[]
}

export interface ImportExamResponse {
  ok: boolean
  question_id: string
  passage_id: string
  analysis_source: 'deepseek' | 'fallback'
  question: FullQuestion
}


export interface PassageSummary {
  id: string
  year: number
  exam_type: string
  text_number: number
  char_count: number
  preview: string
  sentence_count: number
  question_count: number
  imported: boolean
}

export interface PassageSentence {
  id: string
  index: number
  paragraph: number
  text: string
  source: string
  word_count: number
  is_long: boolean
}

export interface BreakdownNode {
  role: string
  label: string
  children?: BreakdownNode[]
}

export interface SentenceBreakdown {
  id: string
  index: number
  source: string
  original: string
  wordCount: number
  isLong: boolean
  main: string
  mainNote: string
  clauseNote: string
  clauses: { text: string; label: string; note: string }[]
  modifiers: { text: string; label: string; note: string }[]
  translation: string
  translationLayers: string[]
  grammar: { name: string; note: string }[]
  examPoints: string[]
  tree: BreakdownNode[]
  segments: { text: string; tone: string; label?: string }[]
  llmUsed: boolean
}

export interface ChatSection {
  title: string
  body?: string
  items?: string[]
  code?: string
}

export interface ChatWorkflow {
  intro: string
  answer?: string
  fallback_reason?: string
  sections: ChatSection[]
  tool_trace: ToolCall[]
  citations: Citation[]
  llm_used?: boolean
}

export interface MetaInfo {
  vocab_count: number
  sentence_count: number
  question_count: number
  passage_count: number
  trap_count: number
  wordbook_count: number
  record_count: number
  database: string
  knowledge_version: string
}

export interface AppState {
  words: Word[]
  records: StudyRecord[]
}

export interface ReportTypeStat {
  total: number
  correct: number
  accuracy: number
}

export interface ReportWeakType {
  type: string
  total: number
  correct: number
  accuracy: number
}

export interface ReportDailyCount {
  date: string
  count: number
}

export interface ReportRecentRecord {
  question_id: string
  question_type: string
  user_answer: string
  correct_answer: string
  is_correct: boolean
  created_at: string
}

export interface ReportResponse {
  total: number
  correct: number
  accuracy: number
  by_type: Record<string, ReportTypeStat>
  weak_types: ReportWeakType[]
  trap_distribution: Record<string, number>
  due_words: Word[]
  suggestions: string[]
  daily_counts: ReportDailyCount[]
  recent_records: ReportRecentRecord[]
}

export interface PlanItem {
  id: number
  plan_date: string
  task_type: string
  title: string
  detail: string
  target_count: number
  done_count: number
  status: 'pending' | 'done' | 'skipped'
  link: string
}

export interface PlanDay {
  date: string
  weekday: string
  is_today: boolean
  items: PlanItem[]
  done_count: number
  total_count: number
}

export interface PlanSummary {
  total: number
  done: number
  pending: number
  ratio: number
}

export interface PlanResponse {
  items: PlanItem[]
  days: PlanDay[]
  summary: PlanSummary
}

export interface PlanSettings {
  exam_type: string
  exam_date: string
  daily_minutes: number
  target_score: number
}

export interface InsightsResponse {
  greeting: string
  due_word_count: number
  weakest_type: ReportWeakType | null
  streak_days: number
  idle_days: number | null
  exam_countdown: number | null
  plan_ready: boolean
  today_tasks: PlanItem[]
  today_progress: PlanSummary
  suggestions: string[]
}

export interface RareWord {
  word: string
  basic_meaning: string
  rare_meaning: string
  level: string
  exam_frequency: number
}

export interface KnowledgeResponse {
  traps: {
    name: string
    definition: string
    signals: string
    example: string
    tone: string
  }[]
  rare_words: RareWord[]
  meta: MetaInfo
}

export interface AgentTaskStep {
  step: string
  tool: string
  args: Record<string, unknown>
  summary: string
  duration_ms: number
  status: 'ok' | 'failed' | 'skipped'
  citations: Citation[]
}

export interface AgentTaskSection {
  title: string
  body?: string
  items?: string[]
  code?: string
}

export interface AgentTaskTargets {
  passage_id: string
  passage_label: string
  sentence_id: string
  sentence_preview: string
  question_id: string
  question_number: number
  question_type: string
  words: { spelling: string; meaning: string; source: string }[]
}

export interface AgentTask {
  task_id: string
  task_type: string
  status: 'succeeded' | 'degraded' | 'failed'
  input: Record<string, unknown>
  steps: AgentTaskStep[]
  result: {
    intro: string
    sections: AgentTaskSection[]
    citations: Citation[]
    targets: AgentTaskTargets
  }
  llm_used: boolean
  reason: string
  created_at: string
  finished_at: string
  reused?: boolean
}

export interface AgentCompareMetrics {
  term_hits: number
  structure_score: number
  citation_count: number
  json_valid: boolean
}

export interface AgentCompareResponse {
  status: 'ok' | 'skipped' | 'failed'
  kind: 'sentence' | 'option'
  id: string
  reason?: string
  generic: {
    raw: string
    parsed: Record<string, unknown> | null
    metrics: AgentCompareMetrics
  } | null
  domain: {
    raw: string
    parsed: Record<string, unknown> | null
    metrics: AgentCompareMetrics
  } | null
  delta: Record<string, number> | null
}

async function request<T>(
  path: string,
  init?: RequestInit,
  timeoutMs = 30000,
): Promise<T> {
  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), timeoutMs)
  try {
    const response = await fetch(`${BASE}${path}`, {
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        ...(init?.headers ?? {}),
      },
      ...init,
      signal: init?.signal ?? controller.signal,
    })
    if (!response.ok) {
      const body = await response.json().catch(() => null)
      const detail = body?.detail
      const message = typeof detail === 'string'
        ? detail
        : Array.isArray(detail)
          ? detail.map((item: { msg?: string }) => item.msg ?? '字段无效').join('；')
          : [detail?.message, ...(detail?.issues ?? [])].filter(Boolean).join('；')
      throw new Error(message || `API ${response.status}：请求失败`)
    }
    return (await response.json()) as T
  } catch (error) {
    if (error instanceof Error && error.name === 'AbortError') {
      throw new Error('请求超时，请稍后重试')
    }
    if (error instanceof TypeError) {
      throw new Error('无法连接到服务器，请检查网络或稍后重试')
    }
    throw error
  } finally {
    window.clearTimeout(timer)
  }
}

export interface AuthUser {
  id: number
  username: string
  created_at: string
}

export const api = {
  me: () => request<{ user: AuthUser }>('/auth/me'),
  login: (username: string, password: string) =>
    request<{ user: AuthUser }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  register: (username: string, password: string) =>
    request<{ user: AuthUser }>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  logout: () => request<{ ok: boolean }>('/auth/logout', { method: 'POST' }),
  getHealth: () => request<{ status: string } & MetaInfo>('/health'),
  getMeta: () => request<MetaInfo>('/meta'),
  getState: () => request<AppState>('/state'),
  getKnowledge: () => request<KnowledgeResponse>('/knowledge'),
  getQuestionsFull: (params?: {
    year?: number
    examType?: string
    textNumber?: number
    includePassage?: boolean
  }) => {
    const search = new URLSearchParams()
    if (params?.year) search.set('year', String(params.year))
    if (params?.examType) search.set('exam_type', params.examType)
    if (params?.textNumber) search.set('text_number', String(params.textNumber))
    if (params?.includePassage === false) search.set('include_passage', 'false')
    const qs = search.toString()
    return request<{ items: FullQuestion[] }>(`/questions/full${qs ? `?${qs}` : ''}`)
  },
  getPassages: () => request<{ items: PassageSummary[] }>('/passages'),
  browseVocab: (params: {
    q?: string
    level?: string
    sort?: 'freq' | 'alpha'
    offset?: number
    limit?: number
  }) => {
    const search = new URLSearchParams()
    if (params.q) search.set('q', params.q)
    if (params.level) search.set('level', params.level)
    if (params.sort) search.set('sort', params.sort)
    search.set('offset', String(params.offset ?? 0))
    search.set('limit', String(params.limit ?? 50))
    return request<VocabListResponse>(`/vocab?${search.toString()}`)
  },
  getPassageSentences: (passageId: string) =>
    request<{ passage: Omit<PassageSummary, 'char_count' | 'preview' | 'sentence_count' | 'question_count' | 'imported'>; items: PassageSentence[] }>(
      `/passages/${encodeURIComponent(passageId)}/sentences`,
    ),
  getSentenceBreakdown: (sentenceId: string) =>
    request<SentenceBreakdown>(
      `/sentences/${encodeURIComponent(sentenceId)}/breakdown`,
    ),
  customSentenceBreakdown: (text: string) =>
    request<SentenceBreakdown>(
      '/sentences/custom/breakdown',
      {
        method: 'POST',
        body: JSON.stringify({ text }),
      },
      60000,
    ),
  importExam: (payload: ImportExamPayload) =>
    request<ImportExamResponse>('/exams/import', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  autoImportExam: (payload: AutoImportPayload) =>
    request<AutoImportResponse>('/exams/auto-import', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  runSentence: (sentenceId: string) =>
    request<SentenceWorkflow>(
      '/workflow/sentence',
      {
        method: 'POST',
        body: JSON.stringify({ sentence_id: sentenceId }),
      },
      60000,
    ),

  runOptions: (questionId: string, userAnswer?: string | null) =>
    request<OptionWorkflow>(
      '/workflow/options',
      {
        method: 'POST',
        body: JSON.stringify({
          question_id: questionId,
          user_answer: userAnswer ?? null,
        }),
      },
      60000,
    ),

  chat: (
    message: string,
    contextId: string,
    history?: { role: string; content: string }[],
  ) =>
    request<ChatWorkflow>(
      '/workflow/chat',
      {
        method: 'POST',
        body: JSON.stringify({
          message,
          context_id: contextId,
          history: history ?? [],
        }),
      },
      60000,
    ),

  addWord: (payload: {
    spelling: string
    meaning: string
    source?: string
    context?: string
  }) =>
    request<{ ok: boolean; word: Word }>('/wordbook', {
      method: 'POST',
      body: JSON.stringify({
        spelling: payload.spelling,
        meaning: payload.meaning,
        source: payload.source ?? '',
        context: payload.context ?? '',
      }),
    }),

  deleteWord: (spelling: string) =>
    request<{ ok: boolean }>(`/wordbook/${encodeURIComponent(spelling)}`, {
      method: 'DELETE',
    }),

  reviewWord: (spelling: string, remembered: boolean) =>
    request<{ ok: boolean; word: Word }>('/wordbook/review', {
      method: 'POST',
      body: JSON.stringify({ spelling, remembered }),
    }),

  addRecord: (payload: {
    questionId: string
    questionType: string
    userAnswer: string
    correctAnswer: string
  }) =>
    request<{ ok: boolean }>('/records', {
      method: 'POST',
      body: JSON.stringify({
        question_id: payload.questionId,
        question_type: payload.questionType,
        user_answer: payload.userAnswer,
        correct_answer: payload.correctAnswer,
      }),
    }),

  getReport: () => request<ReportResponse>('/report'),

  getInsights: () => request<InsightsResponse>('/insights'),

  getPlan: (weekOffset = 0) =>
    request<PlanResponse>(`/plan?week_offset=${weekOffset}`),

  generatePlan: (force = false) =>
    request<PlanResponse & { created_dates: number }>(
      `/plan/generate?force=${force}`,
      { method: 'POST' },
    ),

  completePlanItem: (id: number, done = true) =>
    request<{ id: number; status: string; done_count: number }>(
      `/plan/items/${id}/done`,
      { method: 'POST', body: JSON.stringify({ done }) },
    ),

  getPlanSettings: () => request<PlanSettings>('/plan/settings'),

  updatePlanSettings: (payload: PlanSettings) =>
    request<PlanSettings>('/plan/settings', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  runAgentTask: (force = false) =>
    request<AgentTask>('/agent/tasks', {
      method: 'POST',
      body: JSON.stringify({ task_type: 'daily_study', force }),
    }),

  runAgentTaskStream: async (
    force: boolean,
    onStep: (step: AgentTaskStep) => void,
  ): Promise<AgentTask> => {
    const controller = new AbortController()
    const timer = window.setTimeout(() => controller.abort(), 60000)
    try {
      const response = await fetch(`${BASE}/agent/tasks/stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ task_type: 'daily_study', force }),
        signal: controller.signal,
      })
      if (!response.ok || !response.body) {
        throw new Error(`流式任务启动失败（${response.status}）`)
      }
      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      let finalTask: AgentTask | null = null
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const blocks = buffer.split('\n\n')
        buffer = blocks.pop() ?? ''
        for (const block of blocks) {
          const lines = block.split('\n')
          const eventLine = lines.find((line) => line.startsWith('event:'))
          const dataLine = lines.find((line) => line.startsWith('data:'))
          if (!eventLine || !dataLine) continue
          const event = eventLine.slice(6).trim()
          const payload = JSON.parse(dataLine.slice(5).trim())
          if (event === 'step') onStep(payload as AgentTaskStep)
          if (event === 'done') finalTask = payload as AgentTask
        }
      }
      if (!finalTask) throw new Error('流式任务未返回完整结果')
      return finalTask
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') {
        throw new Error('流式任务超时，请重试')
      }
      if (error instanceof TypeError) {
        throw new Error('无法连接到服务器，请检查网络或稍后重试')
      }
      throw error
    } finally {
      window.clearTimeout(timer)
    }
  },

  listAgentTasks: (status = '', limit = 10) => {
    const search = new URLSearchParams()
    if (status) search.set('status', status)
    search.set('limit', String(limit))
    return request<{ items: AgentTask[] }>(`/agent/tasks?${search.toString()}`)
  },

  getAgentTask: (taskId: string) =>
    request<AgentTask>(`/agent/tasks/${encodeURIComponent(taskId)}`),

  compareAgentModes: (kind: 'sentence' | 'option', id: string) =>
    request<AgentCompareResponse>(
      '/agent/compare',
      {
        method: 'POST',
        body: JSON.stringify({ kind, id }),
      },
      60000,
    ),
}
