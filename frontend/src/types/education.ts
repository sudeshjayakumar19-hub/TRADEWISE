import type { MarketCode } from "@/config/markets";
import type { IndicatorKey } from "@/types/market";

export type CourseLevel = "BEGINNER" | "INTERMEDIATE" | "ADVANCED";
export type LessonStatus = "NOT_STARTED" | "IN_PROGRESS" | "COMPLETED";
export type AssessmentType = "MODULE_QUIZ" | "FINAL_ASSESSMENT";
export type QuestionType = "MULTIPLE_CHOICE" | "SCENARIO";

export interface QuizOption {
  key: string;
  label: string;
}

export interface KnowledgeCheckPublic {
  prompt: string;
  options: QuizOption[];
}

export interface KnowledgeCheckFeedback {
  is_correct: boolean;
  selected_key: string;
  correct_key: string;
  explanation: string;
}

export interface VisualGuide {
  type: string;
  title: string;
  items: Array<{ label: string; detail: string }>;
}

export interface LessonChartConfig {
  symbol: string;
  market: MarketCode;
  instrument_id: string | null;
  indicators: IndicatorKey[];
  focus_caption: string;
}

export interface LessonSummary {
  id: string;
  slug: string;
  title: string;
  order_index: number;
  estimated_minutes: number;
  has_interactive_chart: boolean;
  status: LessonStatus;
}

export interface ModuleSummary {
  id: string;
  slug: string;
  title: string;
  description: string;
  order_index: number;
  market_scope: string;
  pass_percentage: number;
  lesson_count: number;
  completed_lessons: number;
  module_quiz_question_count: number;
  final_assessment_question_count: number;
  module_quiz_best_score: number | null;
  final_assessment_best_score: number | null;
  lessons: LessonSummary[];
}

export interface CourseSummary {
  id: string;
  slug: string;
  title: string;
  level: CourseLevel;
  level_order: number;
  summary: string;
  estimated_hours: number;
  module_count: number;
  lesson_count: number;
  completed_lessons: number;
  in_progress_lessons: number;
  completion_percent: number;
  level_status: LessonStatus;
}

export interface CourseDetail extends CourseSummary {
  modules: ModuleSummary[];
}

export interface LessonDetail {
  id: string;
  slug: string;
  title: string;
  order_index: number;
  estimated_minutes: number;
  course_slug: string;
  course_title: string;
  course_level: CourseLevel;
  module_slug: string;
  module_title: string;
  introduction: string;
  definition: string;
  explanation: string;
  practical_example: string;
  realistic_scenario: string;
  visual_guide: VisualGuide | null;
  key_takeaways: string[];
  knowledge_check: KnowledgeCheckPublic;
  chart_config: LessonChartConfig | null;
  status: LessonStatus;
  prev_lesson_slug: string | null;
  next_lesson_slug: string | null;
}

export interface LessonProgressUpdate {
  lesson_id: string;
  lesson_slug: string;
  status: LessonStatus;
  started_at: string;
  completed_at: string | null;
  last_accessed_at: string;
  current_streak_days: number;
  longest_streak_days: number;
}

export interface QuizQuestionPublic {
  id: string;
  order_index: number;
  question_type: QuestionType;
  scenario_context: string | null;
  prompt: string;
  options: QuizOption[];
}

export interface QuizAttemptSummary {
  id: string;
  module_id: string;
  module_slug: string;
  module_title: string;
  assessment_type: AssessmentType;
  total_questions: number;
  correct_answers: number;
  score_percent: number;
  passed: boolean;
  submitted_at: string;
}

export interface ModuleQuiz {
  module_id: string;
  module_slug: string;
  module_title: string;
  course_slug: string;
  assessment_type: AssessmentType;
  pass_percentage: number;
  questions: QuizQuestionPublic[];
  recent_attempts: QuizAttemptSummary[];
}

export interface GradedQuestionFeedback {
  question_id: string;
  prompt: string;
  selected_key: string;
  correct_key: string;
  is_correct: boolean;
  explanation: string;
}

export interface QuizSubmissionResult {
  attempt: QuizAttemptSummary;
  pass_percentage: number;
  current_streak_days: number;
  feedback: GradedQuestionFeedback[];
}

export interface LevelProgressSummary {
  course_slug: string;
  title: string;
  level: CourseLevel;
  total_lessons: number;
  completed_lessons: number;
  in_progress_lessons: number;
  completion_percent: number;
  status: LessonStatus;
}

export interface LearningProgressDashboard {
  total_lessons: number;
  completed_lessons: number;
  in_progress_lessons: number;
  overall_completion_percent: number;
  current_streak_days: number;
  longest_streak_days: number;
  last_activity_date: string | null;
  total_quiz_attempts: number;
  passed_assessments_count: number;
  levels: LevelProgressSummary[];
  recent_attempts: QuizAttemptSummary[];
}

export interface GlossaryEntry {
  id: string;
  slug: string;
  term: string;
  category: string;
  simple_definition: string;
  detailed_explanation: string;
  practical_example: string;
  related_terms: string[];
}

export interface GlossaryListResponse {
  total: number;
  categories: string[];
  entries: GlossaryEntry[];
}
