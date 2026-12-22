export type User = { id: string; name: string; email: string; coins: number; ai: { available: boolean; used: number; limit: number } };
export type SiteConfig = { google_client_id: string; password_reset: boolean; support_email: string; max_request_mb: number };
export type Plan = { id: number; title: string; start_date: string; exam_date: string; daily_hours: number; days_left: number; status: "active" | "completed"; topics: string[]; warning?: string };
export type Session = { kind: "learn" | "review" | "final"; topic: string; subtopic: string; stage?: string; hours: number; activity: string; priority: "High" | "Medium"; focus: string[] };
export type Day = { day: number; date: string; sessions: Session[] };
export type PlanDetail = Plan & { days: Day[] };
export type Today = { date: string; day: Day; concepts: boolean; practice: boolean; quizzes: number; quizzes_needed: number; complete: boolean; streak: number; missed_days: number; days_done: number; total_days: number };
export type Letter = "A" | "B" | "C" | "D";
export type Question = { id: string; topic: string; subtopic: string; difficulty: string; question: string; options: Record<Letter, string>; selected: Letter | null; correct_answer?: Letter; explanation?: string };
export type Quiz = { id: string; plan_id: number; kind: "daily" | "revision"; topic: string; subtopic: string; questions: Question[]; result: { score: number; correct: number; total: number; coins_earned: number } | null };
export type Mistake = { topic: string; subtopic: string; question: string; selected_text: string; correct_text: string; explanation: string; date: string };
export type Revision = { due: number; topics: { topic: string; count: number }[]; upcoming: { date: string; count: number }[]; mastered: number; history: { id: string; date: string; score: number; correct: number; total: number }[]; mistakes: Mistake[] };
export type HeatDay = { date: string; steps: number; complete: boolean; recovered: boolean };
export type Progress = {
  accuracy: number | null;
  questions: number;
  streak: number;
  coins: number;
  topics: { topic: string; total: number; correct: number; accuracy: number }[];
  not_started: string[];
  heatmap: HeatDay[];
  badges: { name: string; goal: string; earned: boolean }[];
  recent: { id: string; kind: string; topic: string; score: number; correct: number; total: number; date: string }[];
  recovery: { cost: number; available: boolean };
};
export type Advice = { insight: string; feedback: { topic: string; diagnosis: string; next_steps: string[] }[]; source: "ai" | "rules" };
export type Message = { id: number | string; role: "user" | "assistant"; content: string; attachments: string[] };
export type Mode = "academic" | "coach";
export type Thread = { id: string; mode: Mode; title: string; updated_at: string };

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { "X-Timezone": Intl.DateTimeFormat().resolvedOptions().timeZone || "" };
  const isForm = body instanceof FormData;
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  let response: Response;
  try {
    response = await fetch(`/api${path}`, { method, headers, body: isForm ? body : body === undefined ? undefined : JSON.stringify(body) });
  } catch {
    throw new ApiError("You seem to be offline. Check your connection and try again.", 0);
  }
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(typeof data?.detail === "string" ? data.detail : "The server is not responding. Please try again in a minute.", response.status);
  return data as T;
}

/** Phone photos are often 5 to 10 MB. Redraw big ones at a size that is still easy to read. */
async function shrinkPhoto(file: File): Promise<File> {
  if (!file.type.startsWith("image/") || file.size < 1_000_000) return file;
  try {
    const picture = await createImageBitmap(file);
    const scale = Math.min(1, 2000 / Math.max(picture.width, picture.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(picture.width * scale);
    canvas.height = Math.round(picture.height * scale);
    const pen = canvas.getContext("2d")!;
    pen.fillStyle = "#fff"; // JPEG has no transparency
    pen.fillRect(0, 0, canvas.width, canvas.height);
    pen.drawImage(picture, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise<Blob | null>((done) => canvas.toBlob(done, "image/jpeg", 0.85));
    return blob && blob.size < file.size ? new File([blob], file.name, { type: "image/jpeg" }) : file;
  } catch {
    return file;
  }
}

/** Shrinks photos, then checks the size here because the host cuts off big uploads without a readable reason. */
async function upload<T>(path: string, form: FormData): Promise<T> {
  const ready = new FormData();
  let bytes = 0;
  for (const [name, value] of form.entries()) {
    const item = value instanceof File ? await shrinkPhoto(value) : value;
    if (item instanceof File) bytes += item.size;
    ready.append(name, item);
  }
  if (bytes > 1_000_000) {
    const { max_request_mb } = await api.config();
    if (bytes > max_request_mb * 1024 * 1024) throw new ApiError(`These files are ${(bytes / 1024 / 1024).toFixed(1)} MB together. The limit is ${max_request_mb} MB. Remove one, or paste the topics as text.`, 413);
  }
  return call<T>("POST", path, ready);
}

const get = <T,>(path: string) => call<T>("GET", path);
const post = <T,>(path: string, body?: unknown) => call<T>("POST", path, body);

export const api = {
  config: () => get<SiteConfig>("/auth/config"),
  me: () => get<User>("/auth/me"),
  signup: (name: string, email: string, password: string) => post<User>("/auth/signup", { name, email, password }),
  login: (email: string, password: string) => post<User>("/auth/login", { email, password }),
  google: (credential: string) => post<User>("/auth/google", { credential }),
  logout: () => post<void>("/auth/logout"),
  logoutEverywhere: () => post<void>("/auth/logout-everywhere"),
  forgot: (email: string) => post<{ message: string }>("/auth/forgot", { email }),
  reset: (token: string, password: string) => post<User>("/auth/reset", { token, password }),
  deleteAccount: (confirm: string) => call<void>("DELETE", "/auth/me", { confirm }),

  plans: () => get<Plan[]>("/plans"),
  plan: (id: number) => get<PlanDetail>(`/plans/${id}`),
  createPlan: (form: FormData) => upload<Plan>("/plans", form),
  deletePlan: (id: number) => call<void>("DELETE", `/plans/${id}`),
  reschedule: (id: number) => post<PlanDetail>(`/plans/${id}/reschedule`),
  today: (id: number) => get<Today>(`/plans/${id}/today`),
  tick: (id: number, task: "concepts" | "practice", done: boolean) => call<Today>("PUT", `/plans/${id}/today`, { task, done }),
  progress: (id: number) => get<Progress>(`/plans/${id}/progress`),
  advice: (id: number) => get<Advice>(`/plans/${id}/advice`),
  recoverStreak: (id: number) => post<Progress>(`/plans/${id}/recover-streak`),
  revision: (id: number) => get<Revision>(`/plans/${id}/revision`),

  startQuiz: (id: number, kind: "daily" | "revision", topic = "") => post<Quiz>(`/plans/${id}/quizzes`, { kind, topic }),
  answer: (quiz: string, question_id: string, selected: Letter) => post<Quiz>(`/quizzes/${quiz}/answers`, { question_id, selected }),

  threads: () => get<Thread[]>("/chat/threads"),
  thread: (id: string) => get<Thread & { messages: Message[] }>(`/chat/threads/${id}`),
  deleteThread: (id: string) => call<void>("DELETE", `/chat/threads/${id}`),
  send: (form: FormData) => upload<{ thread: Thread; messages: Message[] }>("/chat/messages", form),
};

export const errorText = (error: unknown) => (error instanceof Error ? error.message : "Something went wrong. Please try again.");

/** Dates arrive as YYYY-MM-DD. Read them as calendar days, not UTC midnights. */
export const day = (iso: string) => new Date(`${iso}T12:00:00`);
export const formatDay = (iso: string, options: Intl.DateTimeFormatOptions = { day: "numeric", month: "short" }) => day(iso).toLocaleDateString(undefined, options);
export const plural = (count: number, word: string) => `${count} ${word}${count === 1 ? "" : "s"}`;
