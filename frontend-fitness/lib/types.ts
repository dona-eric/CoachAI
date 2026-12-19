// Types des réponses de l'API FastAPI (voir /api/v1/docs côté backend).
// Les dates arrivent en chaînes ISO ; les identifiants Mongo dans `_id`.

export type Level = 'debutant' | 'intermediaire' | 'avance';
export type Goal = 'perte-de-poids' | 'prise-de-masse' | 'endurance' | 'sante';
export type MealType = 'matin' | 'midi' | 'soir' | 'collation';

// ─── Compte et profil ────────────────────────────────────────────────────────

export interface AccountUser {
  id: string;
  name: string;
  email: string;
  image?: string | null;
  emailVerified?: string | null;
  createdAt?: string | null;
}

export interface UserProfile {
  _id: string;
  userId: string;
  name: string;
  email: string;
  age?: number;
  height?: number; // cm
  weight?: number; // kg
  level: Level;
  goal: Goal;
  equipment: string[]; // 'bodyweight' | 'maison' | 'salle'
  activePlanId?: string;
  streak: number;
  weeklyStreak?: number;
  lastSessionDate?: string;
  onboardingDone: boolean;
  updatedAt?: string;
}

export type ProfileUpdate = Partial<
  Pick<UserProfile, 'name' | 'age' | 'height' | 'weight' | 'level' | 'goal' | 'equipment' | 'activePlanId' | 'onboardingDone'>
>;

export interface WeightLog {
  _id: string;
  date: string;
  weight: number;
}

export interface PersonalRecord {
  _id: string;
  exerciseSlug: string;
  exerciseName: string;
  emoji: string;
  value: string; // ex. "32 répétitions", "45 kg"
  numericValue: number;
  date: string;
}

export interface TrophyProgress {
  id: number;
  name: string;
  description: string;
  image: string;
  trophy_type: string;
  order: number;
  unlocked: boolean;
  progress: number; // 0-100
  target: number;
  current: number;
}

// ─── Exercices (catalogue Wger) ──────────────────────────────────────────────

export interface ExerciseVideo {
  id?: number;
  uuid?: string;
  exerciseId: number;
  url: string;
  isMain?: boolean;
  durationSeconds?: number;
  width?: number;
  height?: number;
}

export interface ExerciseImage {
  id: number;
  uuid: string;
  image: string;
  isMain: boolean;
  licenseAuthor?: string;
  licenseTitle?: string;
}

export interface ExerciseTranslation {
  id: number;
  name: string;
  description: string;
  language: number;
}

export interface Exercise {
  id: string; // "wger-<id>"
  slug: string;
  name: string;
  emoji: string;
  category: 'force' | 'cardio' | 'mobilite' | 'core';
  categoryName?: string;
  equipment: 'bodyweight' | 'maison' | 'salle';
  level: Level;
  muscles: string[];
  primaryMuscles?: string[];
  secondaryMuscles?: string[];
  equipmentNames?: string[];
  duration: string;
  description: string;
  steps: string[];
  errors: string[];
  variants: string[];
  kcalPerMin: number;
  source?: 'wger';
  sourceId?: number;
  imageUrl?: string | null;
  images?: ExerciseImage[];
  videoUrls?: string[];
  videos?: ExerciseVideo[];
  aliases?: string[];
  comments?: string[];
  translations?: ExerciseTranslation[];
}

// ─── Plans d'entraînement ────────────────────────────────────────────────────

export interface TrainingPlanExercise {
  exerciseId: string;
  exerciseName: string;
  emoji: string;
  sets: number;
  reps: string;
  rest: number;
  muscles: string[];
  equipment: string[];
  imageUrl?: string | null;
  videoUrls?: string[];
  sourceId?: number;
  sourceUuid?: string;
  videoIds?: number[];
}

export interface TrainingPlanDay {
  day: number;
  label: string;
  isRest: boolean;
  focus?: string;
  exercises: TrainingPlanExercise[];
}

export interface UserTrainingPlan {
  _id: string;
  id: string;
  userId: string;
  name: string;
  description: string;
  level: Level;
  equipment: string[];
  goal: Goal;
  duration: number;
  sessionsPerWeek: number;
  weeklyPlan: TrainingPlanDay[];
  source: 'wger';
  status: 'active' | 'archived';
  createdAt: string;
  updatedAt: string;
}

// ─── Séances et statistiques ─────────────────────────────────────────────────

export interface SetResult {
  setNumber: number;
  repsCompleted?: number;
  durationSeconds?: number;
  weightUsed?: number;
  restSeconds?: number;
  completed: boolean;
  skipped?: boolean;
  difficulty?: number;
  notes?: string;
}

export interface ExerciseResult {
  exerciseId: string;
  exerciseName: string;
  setsCompleted: number;
  repsCompleted?: number;
  durationSeconds?: number;
  weightUsed?: number;
  plannedSets?: number;
  plannedReps?: string;
  sets?: SetResult[];
  completed?: boolean;
}

export interface WorkoutSession {
  _id: string;
  date: string; // YYYY-MM-DD
  planId?: string | null;
  planName?: string | null;
  duration: number; // minutes
  calories: number;
  exercisesDone: number;
  totalSets: number;
  mood: 1 | 2 | 3 | 4 | 5;
  notes?: string;
  exerciseResults?: ExerciseResult[];
  createdAt: string;
}

export type WorkoutCreate = Omit<WorkoutSession, '_id' | 'createdAt'>;

export interface WorkoutCreated {
  id: string;
  streak: number;
  weeklyStreak: number;
}

export interface ProgressStat {
  id: string;
  name: string;
  sessions: number;
  totalSets: number;
  latestSets: number;
  deltaSets: number;
  muscles: string[];
}

export interface MuscleProgress {
  name: string;
  plannedExercises: number;
}

export interface WorkoutStats {
  totalSessions: number;
  totalCalories: number;
  avgDuration: number;
  weekCalories: number;
  weekSessions: number;
  streak: number;
  weeklyStreak: number;
  recentSessions: WorkoutSession[];
  weightHistory: WeightLog[];
  weightDelta: number;
  muscleProgress: MuscleProgress[];
  exerciseProgress: ProgressStat[];
  nextSession: TrainingPlanDay | null;
  waterToday: number;
}

export interface ExerciseProgressPoint {
  date: string;
  volume: number;
  sets: number;
  reps: number;
  bestWeight: number;
}

export interface ExerciseProgress {
  exerciseId: string;
  exerciseName: string;
  sessions: number;
  totalVolume: number;
  bestWeight: number;
  bestReps: number;
  volumeDelta: number;
  points: ExerciseProgressPoint[];
}

export interface ExerciseVolumeStat {
  id: string;
  name: string;
  sessions: number;
  totalSets: number;
  totalReps: number;
  totalVolume: number;
  bestWeight: number;
  latestVolume: number;
  previousVolume: number;
}

export interface PerformanceData {
  totalSessions: number;
  totalCalories: number;
  avgDuration: number;
  weightDelta: number;
  recentCalories: { date: string; calories: number }[];
  exerciseProgress: ExerciseVolumeStat[];
  personalRecords: PersonalRecord[];
  weightHistory: { date: string; value: number }[];
  muscleProgress: MuscleProgress[];
}

// ─── Nutrition ───────────────────────────────────────────────────────────────

export interface Food {
  id: string;
  uuid?: string;
  name: string;
  commonName?: string;
  brand?: string;
  sourceName?: string;
  sourceUrl?: string;
  code?: string;
  emoji: string;
  calories: number;
  protein: number;
  carbs: number;
  fat: number;
  sugar?: number;
  saturatedFat?: number;
  fiber?: number;
  sodium?: number;
  isVegan?: boolean | null;
  isVegetarian?: boolean | null;
  nutriscore?: string | null;
  weightUnits?: { id: number; uuid: string; gram: number; name: string }[];
  source?: 'wger';
}

export interface MealEntry {
  _id: string;
  date: string;
  meal: MealType;
  ingredientId?: string | null;
  ingredientUuid?: string | null;
  sourceName?: string;
  brand?: string | null;
  weightUnit?: string | null;
  foodName: string;
  emoji: string;
  quantity: number; // grammes
  calories: number;
  protein: number;
  carbs: number;
  fat: number;
  createdAt: string;
}

export type MealCreate = Omit<MealEntry, '_id' | 'date' | 'createdAt'> & { date?: string };

export interface NutritionDay {
  meals: MealEntry[];
  water: number; // ml
}
