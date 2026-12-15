"""CP5 · Cổng phát hành tự động 6 quy tắc, kiểm định suy giảm độ trễ và thiết kế lá chắn an toàn."""
from __future__ import annotations

import numpy as np


def stress_degradation_drop(success_0ms: float, success_200ms: float) -> float:
    """Tính mức suy giảm tỷ lệ thành công khi tăng thêm 200 ms độ trễ toàn chuỗi.

    Giá trị DƯƠNG nghĩa là hệ thống bị tụt hiệu năng dưới áp lực độ trễ (ví dụ 0.90 -> 0.58 => drop = +0.32).
    """
    return float(success_0ms) - float(success_200ms)


def evaluate_release_gate(evidence: dict, thresholds: dict) -> dict:
    """Chấm một gói ứng viên qua cổng phát hành 6 quy tắc đã chốt trước khi đo.

    Các trường trong `evidence`:
        - `manifest_valid`          (bool)
        - `replay_within_tol`       (bool)
        - `frame_drop_rate`         (float)
        - `min_slice_delta`         (float, ví dụ -0.07 nghĩa là có lát cắt tụt 7 điểm %)
        - `closed_loop_wilson_low`  (float, cận dưới 95 % Wilson của tỷ lệ thành công vòng kín)
        - `reactive_grid_crash_rate`(float, tỷ lệ ô va chạm trên lưới kịch bản với tác nhân phản ứng)
        - `stress_200ms_success`    (float, tỷ lệ thành công vòng kín khi cộng thêm 200 ms độ trễ)

    Sáu quy tắc cần kiểm tra (theo đúng tên khoá):
        - `R1_replay_reproducible`: `manifest_valid and replay_within_tol`
        - `R2_realtime_latency`   : `frame_drop_rate <= thresholds["max_frame_drop_rate"]`
        - `R3_slice_non_regression`: `min_slice_delta >= -thresholds["max_slice_regression"]`
        - `R4_closed_loop_wilson` : `closed_loop_wilson_low >= thresholds["min_wilson_low"]`
        - `R5_scenario_grid_safety`: `reactive_grid_crash_rate <= thresholds["max_grid_crash_rate"]`
        - `R6_latency_robustness` : `stress_200ms_success >= thresholds["min_stress_200ms_success"]`

    Quy tắc ra quyết định `decision`:
        1. `"ROLLBACK"` (chặn khẩn cấp) nếu suy giảm nghiêm trọng:
           `min_slice_delta < thresholds["rollback_slice_delta"]` HOẶC
           `reactive_grid_crash_rate > thresholds["rollback_crash_rate"]`.
        2. `"PROMOTE"` nếu không rơi vào ROLLBACK và **cả 6 quy tắc đều True**.
        3. `"HOLD"` trong các trường hợp còn lại (giữ lại để bổ sung dữ liệu / chạy bóng).

    Trả về `{"passed_all": bool, "rules": dict[str, bool], "failed_rules": list[str], "decision": str}`.
    """
    rules = {
        "R1_replay_reproducible": bool(evidence["manifest_valid"]) and bool(evidence["replay_within_tol"]),
        "R2_realtime_latency": float(evidence["frame_drop_rate"]) <= float(thresholds["max_frame_drop_rate"]),
        "R3_slice_non_regression": float(evidence["min_slice_delta"]) >= -float(thresholds["max_slice_regression"]),
        "R4_closed_loop_wilson": float(evidence["closed_loop_wilson_low"]) >= float(thresholds["min_wilson_low"]),
        "R5_scenario_grid_safety": float(evidence["reactive_grid_crash_rate"]) <= float(thresholds["max_grid_crash_rate"]),
        "R6_latency_robustness": float(evidence["stress_200ms_success"]) >= float(thresholds["min_stress_200ms_success"]),
    }
    failed_rules = [name for name, ok in rules.items() if not ok]
    passed_all = not failed_rules
    severe = (
        float(evidence["min_slice_delta"]) < float(thresholds["rollback_slice_delta"])
        or float(evidence["reactive_grid_crash_rate"]) > float(thresholds["rollback_crash_rate"])
    )
    if severe:
        decision = "ROLLBACK"
    elif passed_all:
        decision = "PROMOTE"
    else:
        decision = "HOLD"
    return {"passed_all": passed_all, "rules": rules, "failed_rules": failed_rules, "decision": decision}


def choose_release_plan(candidate_reports: dict[str, dict]) -> dict:
    """Chọn phương án phát hành từ bảng kết quả cổng của các ứng viên.

    Mỗi mục `candidate_reports[name]` có dạng:
        `{"gate": <kết quả từ evaluate_release_gate>, "closed_loop_wilson_low": float}`.

    Quy tắc:
        - Nhóm đạt cổng (`promoted`): các ứng viên có `gate["decision"] == "PROMOTE"`.
        - Nếu có ít nhất 1 ứng viên đạt cổng: chọn ứng viên có `closed_loop_wilson_low` cao nhất
          (nếu bằng nhau trong 1e-12 thì ưu tiên theo thứ tự chữ cái tên ứng viên), đặt `action = "PROMOTE"`.
        - Nếu KHÔNG có ứng viên nào đạt cổng: giữ nguyên bản đang chạy `selected_candidate = "keep_v1"`,
          đặt `action = "HOLD_ALL"`.

    Trả về dict:
        `{"selected_candidate": str, "action": str, "promoted_candidates": list[str], "blocked_candidates": list[str]}`.
    """
    names = sorted(candidate_reports)
    promoted = [n for n in names if candidate_reports[n]["gate"]["decision"] == "PROMOTE"]
    blocked = [n for n in names if n not in promoted]
    if not promoted:
        return {
            "selected_candidate": "keep_v1",
            "action": "HOLD_ALL",
            "promoted_candidates": [],
            "blocked_candidates": blocked,
        }
    best = promoted[0]
    best_w = float(candidate_reports[best]["closed_loop_wilson_low"])
    for n in promoted[1:]:  # đã sắp theo chữ cái; chỉ thay khi vượt rõ rệt (> 1e-12)
        w = float(candidate_reports[n]["closed_loop_wilson_low"])
        if w > best_w + 1e-12:
            best, best_w = n, w
    return {
        "selected_candidate": best,
        "action": "PROMOTE",
        "promoted_candidates": promoted,
        "blocked_candidates": blocked,
    }


def tune_safety_shield(tuning_scenarios: list[dict], run_episode_fn) -> dict:
    """Tinh chỉnh tham số lá chắn an toàn vòng kín `(shield_ttc_s, shield_brake)` bọc quanh `PercMLP` trên tập tuning.

    Mục tiêu thực chiến: `PercMLP` bị trần phanh yếu nên va chạm ở các ca cắt ngang sát.
    Thay vì bỏ hẳn `PercMLP`, hãy chọn cặp `(shield_ttc_s, shield_brake)` trên tập `tuning_scenarios`
    sao cho khi chạy `run_episode_fn("PercMLP", sc, follower_mode="reactive", shield_ttc_s=ttc, shield_brake=brk)`:
        1. Tỷ lệ va chạm (`collision_rate`) thấp nhất (lý tưởng = `0.0`).
        2. Trong các cặp đạt `collision_rate` nhỏ nhất, tối đa hoá điểm trung bình (`mean_score`, trong đó
           mỗi lượt không va chạm tính `progress * (0.8 ** near_misses) * (0.9 ** hard_brakes)` và va chạm = `0.0`)
           để tránh đặt `shield_ttc_s` quá lớn làm robot phanh gắt liên tục!

    Gợi ý không gian tìm kiếm: `shield_ttc_s` trong `[0.8, 1.1, 1.4, 1.8, 2.4]`, `shield_brake` trong `[1.6, 2.0, 2.3]`.
    Quy tắc hoà: nếu hai cặp có cùng `collision_rate` và cùng `mean_score` (chênh không quá `1e-9`), giữ cặp xuất hiện
    TRƯỚC khi duyệt lưới (vòng ngoài `shield_ttc_s` tăng dần, vòng trong `shield_brake` tăng dần).

    Sự thật về mô phỏng (đọc từ `lib/sim.py`, `run_episode`), để bạn không phải đoán:
        - Lá chắn chỉ chạy khi bộ nhận thức đang thấy vật cản; TTC cảm nhận = `obs_gap / (v_ego - obs_v_lead)`.
          Khi TTC cảm nhận `< shield_ttc_s`, lệnh gia tốc bị ép `min(lệnh, -shield_brake)` (m/s²).
        - Lệnh còn đi qua hàng đợi độ trễ (mặc định cơ sở 0,10 s) trước khi robot thực thi.
        - Một lượt bị tính 1 lần `hard_brake` mỗi khi gia tốc thực thi xuống dưới `-1.95` m/s² (chuỗi bước liên tục
          chỉ tính 1 lần); do đó `shield_brake` = 1.6 không bao giờ gây `hard_brake`, còn 2.0 và 2.3 thì có.
        - Một lượt bị tính 1 lần `near_miss` khi tốc độ áp sát `> 0` và `khoảng hở thật / tốc độ áp sát < 0.75` s.
        - Tham số `shield_brake` mặc định của `run_episode` là `2.2`, không nằm trong lưới `[1.6, 2.0, 2.3]`.
        - Mỗi lượt chạy dài 220 bước (11,0 s, dt = 0,05 s); đích `x_goal = 12.5` m; `success` cần `progress >= 0.78`.
    Trả về dict:
        `{"shield_ttc_s": float, "shield_brake": float, "tuning_collision_rate": float, "tuning_mean_score": float}`.
    """
    ttc_grid = [0.8, 1.1, 1.4, 1.8, 2.4]
    brake_grid = [1.6, 2.0, 2.3]
    best = None  # (collision_rate, mean_score, ttc, brake)
    n = len(tuning_scenarios)
    for ttc in ttc_grid:
        for brk in brake_grid:
            collisions = 0
            total = 0.0
            for sc in tuning_scenarios:
                ep = run_episode_fn("PercMLP", sc, follower_mode="reactive", shield_ttc_s=ttc, shield_brake=brk)
                if ep["collided"]:
                    collisions += 1
                else:
                    total += float(ep["progress"]) * (0.8 ** int(ep["near_misses"])) * (0.9 ** int(ep["hard_brakes"]))
            crash = collisions / n if n else 0.0
            score = total / n if n else 0.0
            if best is None:
                better = True
            elif crash < best[0] - 1e-12:
                better = True
            elif abs(crash - best[0]) <= 1e-12 and score > best[1] + 1e-9:
                better = True
            else:
                better = False
            if better:
                best = (crash, score, ttc, brk)
    return {
        "shield_ttc_s": float(best[2]),
        "shield_brake": float(best[3]),
        "tuning_collision_rate": float(best[0]),
        "tuning_mean_score": float(best[1]),
    }


def safe_policy_action(obs: dict) -> float:
    """[THỬ THÁCH MỞ · CHẤM BẰNG GÓI RELEASE CUỐI BUỔI] Tự thiết kế hàm điều khiển vòng kín an toàn cho robot.

    Bối cảnh thực chiến (không cho sẵn công thức hay tham số cứng):
        Cuối buổi, giảng viên sẽ phát hành gói kịch bản ẩn (`t4d28-final-eval-pack.zip`) trên GitHub Releases
        chứa các tình huống thực tế khắc nghiệt ngoài phân phối mẫu: mặt đường ướt giảm hiệu lực phanh, độ trễ
        tín hiệu cao & dao động, nhiễu đo khoảng cách, rớt khung cảm biến, người đi bộ dừng đột ngột giữa đường,
        và hành lang dài yêu cầu giữ đúng tốc độ tiến độ (không được đi bò rùa để né va chạm!).

    Đầu vào `obs` (dict tại mỗi bước 0,05 s):
        - `v_ego`        : float, vận tốc hiện tại của robot (m/s)
        - `v_cruise`     : float, vận tốc hành trình mục tiêu (m/s)
        - `obs_gap`      : float | None, khoảng hở đo được tới vật cản phía trước (m), `None` nếu đường trống
        - `obs_v_lead`   : float | None, vận tốc ước lượng của vật cản phía trước (m/s)
        - `obs_age_s`    : float, tuổi của khung cảm biến gần nhất (s; > 0 nếu vừa bị rớt khung)
        - `est_delay_s`  : float, độ trễ hệ thống ước lượng (s)
        - `road_wet`     : bool, True nếu mặt đường đang ướt (hiệu lực phanh thực tế bị giảm)
        - `base_perc_cmd`: float, lệnh gia tốc mà `PercMLP` đề xuất

    Đầu ra:
        - `a_cmd` (float) trong đoạn `[-2.4, +1.0]` m/s² (giá trị ngoài đoạn bị cắt về đoạn này).

    Sự thật về mô phỏng (đọc từ `lib/sim.py`, `run_custom_policy_episode`; không phải lời giải):
        - Lệnh đi qua hàng đợi độ trễ `est_delay_s` rồi mới thực thi; lệnh phanh (âm) bị nhân với `brake_eff`
          của kịch bản (mặc định `1.0`; nhỏ hơn 1 nghĩa là phanh thực tế yếu đi, `road_wet` chỉ là cờ báo cho bạn).
        - `hard_brake` được tính 1 lần mỗi khi gia tốc THỰC THI (sau nhân `brake_eff`) xuống dưới `-1.95` m/s².
        - `near_miss` được tính 1 lần mỗi khi tốc độ áp sát `> 0` và `khoảng hở thật / tốc độ áp sát < 0.70` s.
        - Mỗi lượt dài 220 bước (11,0 s, dt = 0,05 s); `x_goal` mặc định 12.5 m; `success` cần `progress >= 0.80`.

    Tiêu chí chấm phân bậc liên tục trên gói Release cuối buổi:
        Không va chạm + hoàn thành tiến độ lộ trình + hạn chế suýt va (`near_miss`) và phanh giật (`hard_brake`).
    """
    p = _SAFE_POLICY_PARAMS
    v = max(_finite(obs.get("v_ego"), 0.0), 0.0)
    v_cruise = min(max(_finite(obs.get("v_cruise"), 1.65), 0.0), 4.0)
    delay = min(max(_finite(obs.get("est_delay_s"), p["delay_default"]), 0.0), p["delay_max"])
    age = min(max(_finite(obs.get("obs_age_s"), 0.0), 0.0), p["age_max"])
    wet = bool(obs.get("road_wet", False))

    # Đường trống: bám tốc độ hành trình, tăng tốc êm (không vượt v_cruise).
    a_free = float(np.clip(p["k_cruise"] * (v_cruise - v), -p["a_free_brake"], p["a_free_acc"]))

    gap_raw = obs.get("obs_gap")
    if gap_raw is None:
        return a_free
    gap = _finite(gap_raw, None)
    if gap is None:
        # Có tín hiệu vật cản nhưng giá trị hỏng (NaN/inf/kiểu lạ): thận trọng, không tăng tốc, giảm nhẹ.
        return float(min(a_free, -p["a_unknown"] if v > 0.3 else 0.0))

    v_lead = max(_finite(obs.get("obs_v_lead"), 0.0), 0.0)
    # Khung cũ: vật cản có thể đã dừng hẳn -> dần coi như đứng yên theo tuổi khung.
    v_lead *= max(0.0, 1.0 - age / p["lead_trust_s"])

    # Hiệu lực phanh giả định (đường ướt -> phanh thực yếu đi), dùng để quy đổi lệnh <-> gia tốc thực.
    eff = p["eff_wet"] if wet else p["eff_dry"]
    horizon = delay + age  # từ lúc đo tới lúc lệnh mới có hiệu lực
    v_close = v - v_lead
    # Khoảng hở ước lượng hiện tại / khi lệnh có hiệu lực (robot vẫn đang tiến theo đà).
    gap_now = gap - max(v_close, 0.0) * age
    gap_act = gap_now - max(v_close, 0.0) * delay
    if v_close <= 1e-3:
        # Robot không áp sát: chỉ cần không tăng tốc quá nhanh vượt tốc độ vật cản khi khoảng hở đã hẹp.
        if gap_act > p["d0"] + p["time_headway"] * v:
            return a_free
        return float(min(a_free, 0.0))

    d_margin = p["d0"] + p["time_headway"] * v_close + (p["wet_extra_m"] if wet else 0.0)
    room = gap_act - d_margin
    # Gia tốc phanh THỰC cần để đưa tốc độ áp sát về 0 trong khoảng còn lại.
    a_need = (v_close * v_close) / (2.0 * max(room, p["room_floor"]))
    if room <= 0.0:
        a_need = p["a_emergency"] * eff
    a_cmd_brake = -p["safety_factor"] * a_need / eff
    # Chưa cần phanh đáng kể -> vẫn cho phép đi tiếp; ngược lại không bao giờ tăng tốc khi đang phải phanh.
    if a_need < p["a_need_ignore"]:
        return float(a_free)
    # Trần phanh êm: tránh vượt ngưỡng phanh giật trừ khi khẩn cấp thật sự (không còn chỗ).
    floor = -min(2.4, p["hard_cap"] / eff)
    if room <= p["emergency_room"]:
        floor = -2.4
    return float(np.clip(min(a_free, max(a_cmd_brake, floor)), -2.4, 1.0))


def _finite(x, default):
    """Chuyển về float hữu hạn; None/NaN/inf/kiểu lạ -> `default`."""
    try:
        f = float(x)
    except (TypeError, ValueError):
        return default
    return f if np.isfinite(f) else default


# Tham số bộ điều khiển (suy từ vật lý, không phụ thuộc dữ liệu P1/P2/MSHV).
_SAFE_POLICY_PARAMS = {
    "delay_default": 0.10, "delay_max": 0.8, "age_max": 2.0,
    "k_cruise": 1.0, "a_free_acc": 1.0, "a_free_brake": 0.6,
    "a_unknown": 0.4, "lead_trust_s": 0.4,
    "eff_dry": 1.0, "eff_wet": 0.6,
    "d0": 0.40, "time_headway": 0.15, "wet_extra_m": 0.15,
    "hard_cap": 1.94, "emergency_room": -0.3, "room_floor": 0.05, "a_emergency": 4.0, "safety_factor": 1.2, "a_need_ignore": 0.1,
}
