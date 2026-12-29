// Fields used by the dashboard from verify.py and app.py.
interface Coordinates {
  ema: number;
  breakout: number;
  er_min: number;
  stop_atr: number;
  trail_atr: number;
}

export interface Setting extends Coordinates {
  use_noise: boolean;
}

export interface Params extends Setting {
  er_period: number;
  atr_period: number;
  breakeven_r: number;
  noise_lookback: number;
  noise_width: number;
  window_start: string;
  window_end: string;
  spread: number;
  slippage: number;
  use_er: boolean;
  use_ema: boolean;
}

interface Stats {
  trades: number;
  net_r: number;
  pf: number | null;
  max_dd: number;
  win_rate?: number | null;
  avg_win?: number | null;
  avg_loss?: number | null;
}

type Period = 'sel' | 'val' | 'dev' | 'oos';

export interface Run {
  periods: Record<Period | 'post', Stats>;
  yearly: Record<string, number>;
  equity: [string, number][];
}

interface Fill {
  entry_t: string;
  exit_t: string;
  side: 'Long' | 'Short';
  entry: number;
  exit: number;
  r: number;
  reason: string;
}

export interface Trade extends Fill {
  stop_pts: number;
}

type Series = (number | null)[];

export interface Session {
  labels: string[];
  open: Series;
  high: Series;
  low: Series;
  close: Series;
  upper: Series;
  lower: Series;
  ema: Series;
  trades: Array<Fill & { stop: number }>;
}

interface Sources {
  histdata_last_bar?: string;
  histdata_gap_sessions?: string[];
  dukascopy_sessions?: string[];
  dukascopy_short_sessions?: string[];
  pending_dukascopy?: string[];
  tick_sessions?: string[];
}

type Axes = Record<keyof Coordinates, number[]>;
export type GridPeriod = 'sel' | 'val' | 'oos' | 'y2025';

interface Summary {
  profitable_sel: number;
  profitable_val: number;
  weakest_sel: number;
  weakest_val: number;
}

interface Search {
  n: number;
  grid: Axes;
  selection: {
    picked: Setting;
    picked_is_frozen: boolean;
    frozen_rank: number;
    picked_val_r: number;
    picked_oos_r: number;
  };
  walk_forward: Array<{ year: number; picked: Setting; is_frozen: boolean; net_r: number; frozen_r: number }>;
  pbo_sel: { pbo: number };
  pbo_dev: { pbo: number };
  dsr: Array<{ trials: number; p: number }>;
  losing_val: number;
  frozen_sharpe_annual: number;
  best_sharpe_annual: number;
}

interface RandomStats {
  n: number;
  n_ge: number;
  median: number;
  p5: number;
  p95: number;
}

interface Interval { lo: number; hi: number }
interface Fragility { without_top5: number; loss_streak: number; dd_days: number }

export interface Results {
  meta: {
    generated: string;
    runtime_s: number;
    first_bar: string;
    last_bar: string;
    excluded_days: Record<string, number>;
    params: Params;
    sources?: Sources;
    spread_samples: Record<string, { profile_5min: number[] }>;
  };
  checks: Array<{ claim: string; claimed: string; ours: string; status: string }>;
  base: Run & {
    trades: Trade[];
    exits: Partial<Record<'trail' | 'stop' | 'time', number>>;
    r_hist: number[];
    extra: Fragility & {
      top5_count: number;
      loss_streak_from: string;
      loss_streak_to: string;
      dd_from: string;
      dd_to: string;
    };
  };
  notrail: Run;
  robustness: Record<string, Array<{ label: string; ours: Stats; oos: Stats; claimed: Partial<Stats> | null }>>;
  neighborhood: {
    axes: Axes;
    grid: Array<Coordinates & Record<GridPeriod, number>>;
    summary: Summary & { profitable_oos: number; profitable_2025: number };
  };
  random: RandomStats & { runs: number[]; strategy: number };
  bootstrap: Interval & { weeks: number; samples: number };
  search: Search | null;
  claims: {
    periods: Record<Period, Stats> & { post?: Stats };
    neighborhood: Summary;
    random: RandomStats;
    bootstrap: Interval;
    youtuber_futures: Fragility;
    search: { walk_forward: Record<string, number>; pbo: number; dsr_lo: number; dsr_hi: number; losing_val: number };
  };
}
