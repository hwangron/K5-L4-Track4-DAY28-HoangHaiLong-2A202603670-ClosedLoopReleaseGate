# Phản tư và khai báo sử dụng AI · Lab Day 28 (Buổi 13)

## 1. Khai báo sử dụng công cụ AI

- Công cụ đã dùng (ghi `Không sử dụng` nếu tự làm hoàn toàn): Claude Code (Anthropic) với nhiều agent con do một agent điều phối giao việc qua thư mục `handoff/`: `lab-coder` (viết code `starter/*`), `lab-reviewer` (rà soát), `lab-runner` (chạy test, `run.py all`, `evaluate.py`, commit) và `lab-reporter` (điền báo cáo này).
- Mục đích sử dụng: cài đặt các hàm trong `starter/` và sửa 4 lỗi cài sẵn B1–B4, rà soát mã, chạy kiểm thử và điền `REPORT.md`/`REFLECTION.md` từ số đo trong `results/`. Em nhờ AI điền mục 1 (5 dự đoán) trong `REPORT.md`, có nhờ AI giải thích.

## 2. Kiểm chứng độc lập

- Nêu ít nhất một kết quả hoặc quy tắc cổng bạn đã tự kiểm chứng bằng số đo / kiểm thử đơn vị (nếu AI từng gợi ý sai, nêu rõ chỗ sai và cách phát hiện): em kiểm chứng bằng `pytest tests -q` (26 passed) và `evaluate.py` (public 70,0/70,0, gồm B1 `drop_rate` = 0,250, B3 `p_max(30)` = 0,0950, B4 `drop` = +0,320); trên dữ liệu của em, `v2_staged_patch` là phương án duy nhất đạt cả 6 quy tắc. AI từng gợi ý sai: ở CP3, code AI viết trong `compare_agent_modes` dùng `is True` nên bỏ sót giá trị `np.bool_`; reviewer phát hiện khi rà soát (`06-lab-reviewer-result.md`), đã sửa thành `bool(...)` và thử lại với `np.True_` (`11-lab-coder-result.md`), sau đó kiểm chứng bằng pytest/evaluate nêu trên. Ngoài ra, bản thử độ bền ban đầu của `safe_policy_action` có một cấu hình bất khả thi về vật lý (quãng dừng 1,6 m > khoảng hở 1,4 m), đã được phát hiện và chỉnh kịch bản thử (`15`, `16`).
