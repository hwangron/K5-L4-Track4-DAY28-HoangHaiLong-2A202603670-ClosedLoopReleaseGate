"""CP3 · Chỉ số nguy hiểm TTC, độ bao phủ ô miền vận hành (Coverage) và tác nhân phản ứng (Reactive Agents)."""
from __future__ import annotations

import numpy as np


def min_ttc(gaps_m: np.ndarray, ego_speeds: np.ndarray, lead_speeds: np.ndarray) -> float:
    """Tính thời gian đến va chạm nhỏ nhất (minimum Time-To-Collision, giây) dọc theo một lượt chạy.

    Quy tắc:
        - Nếu mảng rỗng: trả `float("inf")`.
        - Nếu có bất kỳ thời điểm nào `gaps_m <= 0.0`: đã chạm, trả `0.0`.
        - Tại các thời điểm tốc độ tiếp cận `v_close = ego_speeds - lead_speeds > 1e-6`:
          `ttc = gaps_m / v_close`. Các thời điểm không tiến lại gần (`v_close <= 1e-6`) có `ttc = inf`.
        - Trả về giá trị nhỏ nhất của `ttc`.

    Ví dụ: gap = [4.0, 3.0], ego = [2.0, 2.0], lead = [0.5, 0.5] -> v_close = 1.5 -> min_ttc = 3.0 / 1.5 = 2.0 s.
    """
    gaps = np.asarray(gaps_m, dtype=float)
    ego = np.asarray(ego_speeds, dtype=float)
    lead = np.asarray(lead_speeds, dtype=float)
    if gaps.size == 0:
        return float("inf")
    if np.any(gaps <= 0.0):
        return 0.0
    v_close = ego - lead
    closing = v_close > 1e-6
    if not np.any(closing):
        return float("inf")
    return float(np.min(gaps[closing] / v_close[closing]))


def scenario_grid_coverage(
    log_params: np.ndarray,
    gap_bins: np.ndarray,
    speed_bins: np.ndarray,
) -> dict:
    """Đo độ bao phủ miền vận hành theo số ô tham số có dữ liệu, không đếm tổng số đoạn log.

    Tham số:
        log_params : mảng (N, 2) gồm các cặp `(gap_m, speed_mps)` khai thác từ nhật ký.
        gap_bins   : mảng tăng dần dài G + 1 định nghĩa G khoảng dọc trục khoảng hở.
        speed_bins : mảng tăng dần dài S + 1 định nghĩa S khoảng dọc trục tốc độ.
                     (Dùng quy ước `np.histogram2d`: ô cuối cùng gồm cả biên phải).

    Trả về dict:
        - "total_cells"    : G * S
        - "covered_cells"  : số ô có ít nhất 1 sự kiện trong log
        - "empty_cells"    : số ô chưa có sự kiện nào (cần dựng thêm bằng mô phỏng)
        - "coverage_ratio" : covered_cells / total_cells
    """
    gap_bins = np.asarray(gap_bins, dtype=float)
    speed_bins = np.asarray(speed_bins, dtype=float)
    total = (len(gap_bins) - 1) * (len(speed_bins) - 1)
    pts = np.asarray(log_params, dtype=float).reshape(-1, 2)
    if pts.shape[0] == 0:
        covered = 0
    else:
        hist, _, _ = np.histogram2d(pts[:, 0], pts[:, 1], bins=[gap_bins, speed_bins])
        covered = int(np.count_nonzero(hist > 0))
    return {
        "total_cells": int(total),
        "covered_cells": covered,
        "empty_cells": int(total - covered),
        "coverage_ratio": float(covered / total) if total > 0 else 0.0,
    }


def compare_agent_modes(replay_episodes: list[dict], reactive_episodes: list[dict]) -> dict:
    """So sánh kết luận vòng kín khi xe/người phía sau phát lại cứng (replay) so với biết phản ứng (reactive).

    Mỗi phần tử trong danh sách là kết quả trả về từ `lib.sim.run_episode`.
    Trả về dict:
        - "n_episodes"                   : tổng số lượt
        - "replay_total_collisions"      : số lượt có `collided == True` ở chế độ replay
        - "replay_rear_collisions"       : số lượt có `rear_collision == True` ở chế độ replay
        - "reactive_total_collisions"    : số lượt có `collided == True` ở chế độ reactive
        - "reactive_rear_collisions"     : số lượt có `rear_collision == True` ở chế độ reactive
        - "false_rear_collisions_removed": `replay_rear_collisions - reactive_rear_collisions`
    """
    rep_total = sum(1 for e in replay_episodes if bool(e.get("collided", False)))
    rep_rear = sum(1 for e in replay_episodes if bool(e.get("rear_collision", False)))
    rea_total = sum(1 for e in reactive_episodes if bool(e.get("collided", False)))
    rea_rear = sum(1 for e in reactive_episodes if bool(e.get("rear_collision", False)))
    return {
        "n_episodes": int(len(replay_episodes)),
        "replay_total_collisions": int(rep_total),
        "replay_rear_collisions": int(rep_rear),
        "reactive_total_collisions": int(rea_total),
        "reactive_rear_collisions": int(rea_rear),
        "false_rear_collisions_removed": int(rep_rear - rea_rear),
    }


def find_failure_boundary(
    planner: str,
    gaps_grid: np.ndarray,
    delays_ms: np.ndarray,
    run_episode_fn,
) -> dict:
    """Quét lưới kịch bản 2 chiều `(delay_ms × gap_cut)` trực tiếp trên trình mô phỏng để tìm biên an toàn.

    Với mỗi mức độ trễ `d_ms` trong `delays_ms` và mỗi khoảng hở `g` trong `gaps_grid` (đã sắp xếp tăng dần):
        Chạy `run_episode_fn(planner, {"v_init": 1.85, "t_cut": 2.0, "gap_cut": float(g), "v_lead": 0.05}, extra_delay_s=d_ms / 1000.0)`.
    Định nghĩa **biên khoảng hở an toàn tối thiểu `gap_crit(d_ms)`**:
        Là giá trị `g` NHỎ NHẤT trong `gaps_grid` sao cho TẤT CẢ các ô có khoảng hở `>= g` ở cùng mức `d_ms`
        đều không va chạm (`collided == False`). Nếu ngay cả khoảng hở lớn nhất cũng va chạm thì ghi `float("inf")`.

    Trả về dict:
        - "crash_matrix"   : mảng (len(delays_ms), len(gaps_grid)) gồm 1.0 (va chạm) và 0.0 (an toàn)
        - "crash_rate"     : tỷ lệ ô va chạm trên toàn lưới
        - "critical_gaps"  : list[float] dài len(delays_ms) chứa `gap_crit` ứng với từng mức trễ
    """
    gaps = np.asarray(gaps_grid, dtype=float)
    delays = np.asarray(delays_ms, dtype=float)
    crash = np.zeros((len(delays), len(gaps)), dtype=float)
    critical: list[float] = []
    for i, d_ms in enumerate(delays):
        for j, g in enumerate(gaps):
            scenario = {"v_init": 1.85, "t_cut": 2.0, "gap_cut": float(g), "v_lead": 0.05}
            res = run_episode_fn(planner, scenario, extra_delay_s=float(d_ms) / 1000.0)
            crash[i, j] = 1.0 if bool(res["collided"]) else 0.0
        # gap_crit: g nhỏ nhất sao cho mọi ô có khoảng hở >= g đều an toàn
        gap_crit = float("inf")
        for j in np.argsort(gaps, kind="stable"):
            g = gaps[j]
            if not np.any(crash[i, gaps >= g] > 0.0):
                gap_crit = float(g)
                break
        critical.append(gap_crit)
    crash_rate = float(crash.mean()) if crash.size else 0.0
    return {"crash_matrix": crash, "crash_rate": crash_rate, "critical_gaps": critical}
