# Báo cáo & Phiếu phát hành v2 · Lab Day 28 (Buổi 13)

- **MSHV:** 2A202603670
- **Họ và tên:** Hoàng Hải Long
- **Lớp (L3/L4):** L3

## 1. Dự đoán

Điền 5 dự đoán **trước khi** chạy `python run.py all` (kiểm tra bằng `python run.py check CP0`):

| # | Câu hỏi | Dự đoán |
|---|---|---|
| 1 | Bộ nhận thức `det-v2` có độ trễ trung bình ~27 ms (nhỏ hơn ngân sách 33,3 ms ở 30 Hz). Khi phát lại theo thời gian thực trên cảnh đông người, tỷ lệ rớt khung có bằng 0 % không? | Không. Trung bình 27 ms nhưng cảnh đông người làm độ trễ dao động, một số khung vượt 33,3 ms → tỷ lệ rớt khung > 0 %. |
| 2 | Planner `EgoMLP` chỉ đọc lịch sử tốc độ 1,5 s qua của chính robot (không nhìn vật cản) sẽ xếp hạng cao hay thấp trên sai số L2 vòng hở? Và chuyện gì xảy ra khi cho tự cầm lái vòng kín? | Vòng hở xếp hạng cao (L2 thấp) vì tốc độ tương lai gần giống tốc độ vừa qua. Vòng kín tụt hạng: không nhìn vật cản nên không phanh kịp → va chạm. |
| 3 | Nếu giữ nguyên chuyển động đã ghi của xe bám đuôi trong log (phát lại không phản ứng), planner an toàn phanh sớm trước người đi bộ sẽ gặp hiện tượng gì? | Va chạm đuôi giả: robot phanh sớm nhưng xe phía sau trong log không phản ứng nên đâm vào → planner an toàn bị phạt oan. |
| 4 | Chạy thử 30 lượt đêm mưa không xảy ra va chạm nào (`0/30`): có đủ bằng chứng kết luận xác suất va chạm dưới 1 % ở mức tin cậy 95 % không? | Không. Quy tắc 3/N: cận trên ≈ 3/30 = 10 % ≫ 1 %. Cần khoảng 300 lượt không lỗi mới kết luận được < 1 %. |
| 5 | Khi huấn luyện bù dữ liệu vòng kín bằng thuật toán DAgger (`PercMLP_plus`), sai số L2 vòng hở so với nhật ký người lái sẽ giảm (tốt hơn) hay tăng (kém hơn) so với `PercMLP`? | Tăng (kém hơn). DAgger học cách sửa sai ở trạng thái lệch khỏi log nên khớp log kém hơn, nhưng lái vòng kín tốt hơn. |

## 2. Phát lại nhật ký và kiểm toán lát cắt (CP1 · Chặng 1 của Phiếu phát hành)

- Trường còn thiếu trong thẻ kê khai lỗi (`incomplete_manifest`): `model_sha256` — hậu quả nếu thiếu trường này: không biết chính xác phiên bản mô hình nào đã sinh ra kết quả, nên không thể phát lại và kiểm toán lại nhật ký.
- Độ trễ trung bình của `det-v2` = 26,44 ms, nhưng tỷ lệ rớt khung thời gian thực `v2_frame_drop_rate` = 0,1167 (11,7 %), trong khi `det-v1` là 0,0 (trung bình 18,50 ms).
- Lát cắt bị suy giảm trên `det-v2`: `day_occluded` (mức thay đổi Recall = -0,079); các lát cắt khác không giảm quá ngưỡng (`day_clear` -0,006, `night_clear` +0,075, `night_rain` +0,427).

## 3. Vòng hở so với Vòng kín (CP2 · Chặng 2)

- Hạng 1 vòng hở (L2 thấp nhất): `EgoMLP` (`ADE` = 0,0328 m) · Hạng 1 vòng kín: `PercMLP_plus` (`score` = 0,970).
- Hệ số tương quan hạng Spearman `spearman_goodness_corr` = -0,6. Giải thích cơ chế shortcut của `EgoMLP` và lệch phân phối trạng thái (*covariate shift*) của `PercMLP` (đối chiếu `results/fig_cp2_open_vs_closed.png`): `EgoMLP` chỉ nội suy lịch sử tốc độ của chính nó nên L2 vòng hở rất thấp, nhưng không nhìn vật cản nên vòng kín va chạm 98,3 % (score 0,012). `PercMLP` học từ log êm (trần phanh -0,68 m/s² trong `lib/sim.py`), khi tự lái rơi vào trạng thái lệch khỏi log nên phanh không đủ, va chạm 75 % (score 0,207), còn L2 vòng hở của nó là 0,808 m, tệ nhất.

## 4. Kịch bản và Tác nhân phản ứng (CP3 · Chặng 4–5)

- Số va chạm đuôi giả được loại bỏ khi chuyển từ `replay` sang `reactive`: 60 lượt (replay 60/60 va chạm đuôi, reactive 0; planner `SafeRule`).
- Độ bao phủ miền vận hành của 90 đoạn log tự nhiên: 9 / 20 ô (`coverage_ratio` = 0,45).
- Tỷ lệ ô va chạm trên lưới cắt ngang 30 biến thể: `PercMLP` = 1,0 (100 %) so với `PercMLP_plus` = 0,0 (`results/fig_cp3_cutin_grid.png`).

## 5. Thống kê Wilson, Oracle Substitution và Cổng phát hành (CP4–CP5 · Chặng 3, 6 và 7)

- Khoảng tin cậy Wilson 95 % trên 60 kịch bản ghép cặp: `v1` = [0,739; 0,919] (thành công 0,85), `v2_monolith` = [0,047; 0,201] (0,10), `v2_staged_patch` = [0,911; 0,997] (0,983); khoảng **Scene-Cluster Bootstrap 95 %** của `v2_staged_patch` = [0,95; 1,00]; số cặp bất đồng (`discordant_pairs`) = 10 (`v1_only` = 1, `v2_only` = 9, `net_gain_rate` = +0,133).
- Cận trên xác suất va chạm khi 0/30 lượt lỗi (`rule_of_three_upper_bound`) = 0,0950 (≈ 9,5 %).
- Kết quả **Oracle Substitution** trên dữ liệu MSHV của em: nút thắt số 1 là khối `planner` (mức tăng thành công +0,85; `delay` +0,133, `perception` +0,017).
- Tham số **lá chắn an toàn (`tune_safety_shield`)** bọc `PercMLP`: `shield_ttc_s` = 1,1 s, `shield_brake` = 1,6 m/s² → tỷ lệ va chạm trên 36 kịch bản kiểm tra tách riêng (*held-out*) giảm xuống 0,0 (điểm vòng kín = 0,994).
- **Quyết định cuối cùng của Cổng phát hành 6 quy tắc (`results/release_sheet.json`):**
  - `v2_monolith`: quyết định = `ROLLBACK`, các quy tắc bị chặn = R2, R3, R4, R5, R6.
  - `v2_dagger_only`: quyết định = `HOLD`, các quy tắc bị chặn = R2, R3.
  - `v2_staged_patch`: quyết định = `PROMOTE`, các quy tắc bị chặn = không có (đạt cả R1–R6).
  - Phương án được chọn triển khai `selected_candidate` = `v2_staged_patch` (`action` = `PROMOTE`).
- Đường cong `latency_stress_curve` trong `results/cp5_release_gate.json` (thành công của `v1`, `v2` chưa vá và `v2` đã vá ở `0 / 100 / 200 ms`) em đo được là: `v1` = 0,85 / 0,85 / 0,85; `v2` chưa vá = 0,95 / 0,95 / 0,95; `v2` đã vá = 0,983 / 0,983 / 0,983 (`v2_unpatched_drop_0_to_200ms` = 0,0). Đường cong này phẳng hay có tụt, và vì sao (gợi ý: so với độ trễ nhận diện và việc bỏ sót vật cản)? Phẳng ở cả ba mức; trễ 200 ms vẫn nằm trong biên an toàn của planner trong mô phỏng này. Quy tắc `R6` đạt có đủ để kết luận hệ thống chịu được độ trễ lớn hơn không? Không: `R6` chỉ thử tới 200 ms và là cổng dự phòng.
- Bốn lỗi cài sẵn `B1`, `B2`, `B3`, `B4` đã sửa ở đâu và nếu để sót sẽ làm sai lệch phiếu phát hành thế nào? `B1` ở `starter/replay.py` (báo rớt khung 0 % thay vì 11,7 %, R2 đạt oan); `B2` ở `starter/open_vs_closed.py` (va chạm vẫn có điểm dương, xếp hạng vòng kín bị thổi phồng); `B3` ở `starter/diagnosis.py` (cận trên của 0/30 bị báo 0 thay vì 9,5 %); `B4` ở `starter/release_gate.py` (mức suy giảm theo độ trễ bị ngược dấu).

## 6. Đối chiếu dự đoán, giải thích và lộ trình khắc phục

- Đối chiếu 5 dự đoán ở mục 1 với kết quả sau khi chạy `python run.py all` (dự đoán nào đúng, nào lệch, và vì sao, dựa trên số đo từ dữ liệu `MSHV` của em): (1) Đúng: rớt khung 11,7 % > 0 dù trung bình 26,44 ms. (2) Đúng: `EgoMLP` hạng 1 vòng hở (0,0328 m) nhưng hạng 4/5 vòng kín, va chạm 98,3 %. (3) Đúng: `replay` 60/60 va chạm đuôi giả, `reactive` 0. (4) Đúng: cận trên 0,095 ≫ 1 % (cỡ 300 lượt là em tự suy từ quy tắc 3/N, không có trong `results/`). (5) Lệch một nửa: em dự đoán L2 vòng hở của `PercMLP_plus` kém hơn, nhưng đo được 0,542 m, tốt hơn `PercMLP` (0,808 m); phần vòng kín đúng (score 0,970 so với 0,207).
- Giải thích vì sao phát lại cứng (`replay`) có thể loại nhầm cả planner an toàn, và giới hạn lực phanh của `PercMLP` ảnh hưởng thế nào đến kết quả: ở `replay`, xe bám đuôi không phản ứng khi robot phanh sớm nên `SafeRule` bị đâm đuôi 60/60 lượt (ở `reactive` là 0), tức bị phạt oan. `PercMLP` bị trần phanh -0,68 m/s² nên không phanh kịp khi bị cắt ngang sát: va chạm 75 % ở CP2 và 100 % trên lưới CP3, tức không có khoảng cách an toàn nào trên lưới.
- Giải thích vì sao 90 đoạn log tự nhiên chỉ phủ chưa tới nửa miền vận hành, và ý nghĩa của số cặp bất đồng (`discordant_pairs`): log tự nhiên thiên về tình huống êm, hiếm cắt ngang sát nên chỉ phủ 9/20 ô (45 %); 11 ô trống chưa từng được kiểm tra (suy luận của em từ số đo phủ). Chỉ 10 cặp bất đồng (1 `v1_only`, 9 `v2_only`) cho biết hai bản khác nhau (+0,133); các cặp còn lại không phân biệt được.
- Lộ trình khắc phục đề xuất trước lần phát hành tiếp theo (cần thu thêm dữ liệu lát cắt nào, chạy thử song song ở chế độ bóng *shadow mode* ra sao, và khi nào mới cần lo về độ trễ truyền lệnh): thu thêm dữ liệu lát cắt `day_occluded` (Recall -0,079) và 11 ô còn trống, đặc biệt cắt ngang sát. Chạy `det-v2` ở shadow mode song song `det-v1`, chỉ ghi quyết định, để đo rớt khung thực tế so với ngưỡng 2 % (hiện 11,7 %). Độ trễ truyền lệnh để sau, vì đường cong độ trễ phẳng và nút thắt là `planner` (+0,85), không phải `delay` (+0,133).
