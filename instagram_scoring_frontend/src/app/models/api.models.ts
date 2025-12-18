// Generated from OpenAPI specification

export interface UserEntityDTO {
  id: string;
  name?: string | null;
  biography?: string | null;
  json?: any;
  nbFollowers?: number | null;
  nbFollowings?: number | null;
  nbPublications?: number | null;
  instagramId?: number | null;
  facebookId?: number | null;
  category?: string | null;
  externalUrl?: string | null;
  profileUrl?: string | null;
  hasInfo?: boolean | null;
  hasFollowerProcess?: boolean | null;
  hasFollowingProcess?: boolean | null;
  enable?: boolean | null;
  maxIdFollower?: string | null;
  maxIdFollowing?: string | null;
  createdAt?: string | null;
  updatedAt?: string | null;
}

export interface PostEntityDTO {
  id: number;
  caption?: string | null;
  hashtags?: string[] | null;
  createdAt?: string | null;
  updatedAt?: string | null;
  shortcode?: string | null;
  mediaType?: string | null;
  mediaUrl?: string | null;
  thumbnailUrl?: string | null;
  likesCount?: number | null;
  commentsCount?: number | null;
  location?: Record<string, any> | null;
  mentions?: string[] | null;
  isVideo?: boolean | null;
  videoDuration?: string | null;
  children?: any;
  hasDetailedInfo?: boolean | null;
  posted_at?: string | null;
  instagramId?: number | null;
  json?: Record<string, any> | null;
  userId?: string | null;
  igPostId?: string | null;
}

export interface UserDataInput {
  user_id?: string | null;
  user_data?: UserEntityDTO | null;
  posts?: PostEntityDTO[] | null;
  fetch_posts?: boolean;
  metadata?: Record<string, any> | null;
}

export interface ScoreCalculationRequest {
  user_input: UserDataInput;
  scorer_names?: string[] | null;
  use_cache?: boolean | null;
  include_metadata?: boolean;
}

export interface BatchScoreRequest {
  users_input: UserDataInput[];
  scorer_names?: string[] | null;
  batch_size?: number | null;
}

export interface BatchScoreFromDBRequest {
  limit?: number;
  offset?: number;
  scorer_names?: string[] | null;
  batch_size?: number | null;
  fetch_posts?: boolean;
  filter_criteria?: Record<string, any> | null;
}

export interface BatchSynthesisRequest {
  users_input: UserDataInput[];
  target_city?: string;
}

export interface IndividualSynthesisRequest {
  user_input: UserDataInput;
}

export type ScorerCategory = 'profile' | 'content' | 'demographie' | 'composite';

export interface ScorerMetadata {
  class_name: string;
  module: string;
  category: ScorerCategory;
  description: string;
  required_user_fields: string[];
  requires_posts: boolean;
  output_range: [number, number];
  dependencies: string[];
}

export interface ScorerInfo {
  name: string;
  enabled: boolean;
  version: string;
  metadata?: ScorerMetadata | null;
  performance?: Record<string, any> | null;
}

export interface ScorerListResponse {
  total_scorers: number;
  scorers: ScorerInfo[];
  categories: Record<string, number>;
}

export interface MetricStats {
  count: number;
  mean: number;
  median: number;
  min: number;
  max: number;
  p95: number;
}

export interface PipelineMetrics {
  execution_metrics: Record<string, MetricStats>;
  error_metrics: Record<string, number>;
  configuration: Record<string, any>;
}

export type HealthStatus = 'healthy' | 'warning' | 'error';

export interface HealthCheckDetail {
  status: string;
  details?: Record<string, any> | null;
}

export interface HealthCheckResponse {
  status: HealthStatus;
  timestamp: string;
  checks: Record<string, HealthCheckDetail>;
  uptime_seconds: number;
}

export interface CacheOperation {
  operation: string;
  target?: string | null;
}

export interface CacheOperationResponse {
  success: boolean;
  operation: string;
  message: string;
  items_affected?: number | null;
}

export interface ConfigUpdateRequest {
  config_name: string;
  config_data: Record<string, any>;
  reload_scorers?: boolean;
}

export interface ConfigUpdateResponse {
  success: boolean;
  config_name: string;
  message: string;
  reloaded_scorers?: string[] | null;
}

export interface TaskStatusResponse {
  task_id: string;
  status: 'PENDING' | 'STARTED' | 'SUCCESS' | 'FAILURE' | 'RETRY' | 'REVOKED' | 'TIMEOUT';
  result?: any;
  error?: string;
  progress?: number;
  current?: number;
  total?: number;
}

export interface ScoreResult {
  user_id: string;
  scores: Record<string, number>;
  metadata?: Record<string, any>;
  timestamp?: string;
}

export interface SynthesisResult {
  user_id: string;
  target_city: string;
  priority: string;
  receptivity_score: number;
  synthesis: string;
  scores: Record<string, number>;
  metadata?: Record<string, any>;
}


// ==================== RÉPONSES API ====================

/**
 * Réponse standard pour tâche async
 */
export interface AsyncTaskResponse {
  task_id: string;
  status: string;
  check_url: string;
}

/**
 * Détails d'un utilisateur en échec
 */
export interface FailedUser {
  user_id: string;
  error: string;
  error_code: string;
}

/**
 * Configuration du batch (succès partiel)
 */
export interface BatchConfig {
  total_users: number;
  user_ids?: string[];
  scorer_names?: string[] | null;
  target_city?: string;
  failed_users?: FailedUser[];  // ✅ Liste des échecs
}

/**
 * Réponse batch avec succès partiel
 */
export interface BatchScoreResponse extends AsyncTaskResponse {
  batch_config?: BatchConfig;  // ✅ Optionnel car absent en cas de 100% succès
  user_id?: string;
  username?: string;
  scorer_names?: string[] | null;
  target_city?: string;
}

/**
 * Détail d'erreur structurée
 */
export interface ApiErrorDetail {
  error_code?: string;
  message?: string;
  user_id?: string;
  suggestion?: string;
  failed_users?: FailedUser[];
  total_attempted?: number;
  total_failed?: number;
}


export interface ScheduleConfig {
  schedule_id: string;
  name: string;
  description?: string;
  task_type: 'batch-synthesis' | 'batch-from-db' | 'massive-batch';
  target_city: string;
  limit?: number;
  offset?: number;
  batch_size?: number;
  max_users?: number;
  wave_size?: number;
  user_ids?: string[];
  schedule_type: 'once' | 'daily' | 'weekly' | 'monthly';
  schedule_time: string; // Format: "HH:MM"
  schedule_days?: number[]; // 0=Lun, 6=Dim
  schedule_date?: string; // Format: "YYYY-MM-DD"
  enabled: boolean;
  created_at: string;
  updated_at: string;
  last_run?: string;
  next_run?: string;
}

export interface ScheduleCreateRequest {
  name: string;
  description?: string;
  task_type: 'batch-synthesis' | 'batch-from-db';
  target_city: string;
  limit?: number;
  offset?: number;
  batch_size?: number;
  user_ids?: string[];
  schedule_type: 'once' | 'daily' | 'weekly' | 'monthly';
  schedule_time: string;
  schedule_days?: number[];
  schedule_date?: string;
}

export interface ScheduleUpdateRequest {
  name?: string;
  description?: string;
  target_city?: string;
  limit?: number;
  offset?: number;
  batch_size?: number;
  user_ids?: string[];
  schedule_type?: 'once' | 'daily' | 'weekly' | 'monthly';
  schedule_time?: string;
  schedule_days?: number[];
  schedule_date?: string;
  enabled?: boolean;
}

export interface ExecutionHistory {
  execution_id: string;
  schedule_id: string;
  schedule_name: string;
  task_id: string;
  status: string;
  started_at: string;
  completed_at?: string;
  result_summary?: any;
  error?: string;
}

