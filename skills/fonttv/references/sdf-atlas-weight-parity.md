# SDF Atlas — Đo và hiệu chuẩn độ đậm nét chữ (Route C)

Áp dụng cho atlas SDF 8-bit / BC4 đóng gói sẵn trong cache engine (Evolution Engine, TMP SDF16, MSDF đơn kênh, BMFont signed-field). Lỗi kinh điển: dấu tiếng Việt đã hiện đủ, nhưng nét chữ mới đậm hơn hoặc mảnh hơn nét ASCII gốc.

## Bất biến

1. **Không đoán hàm truyền SDF.** `value = clip(edge + sd * grad)` của engine phải được hồi quy ngược từ chính glyph ASCII đã nướng sẵn; `edge` thường quanh 126–130, không phải 143 hay 128 mặc định. Lệch `+17` mức đẩy đường đồng mức `value = 128` ra ngoài ~0,5 px mỗi bên và làm nét dày thêm cả pixel.
2. **Độ đậm là đại lượng đo được.** Định nghĩa một thước đo duy nhất và dùng nó cho mọi font: ngưỡng cố định (128) trên SDF, lấy chiều dài trung bình mỗi đoạn nét ngang (`mean horizontal ink-run`) của glyph ASCII gốc so với glyph VN mới. Tỷ lệ `1.00` = parity. Đừng chứng minh bằng mắt hay bằng ``coverage``/``record_present``.
3. **MSE thấp mới được nhận hàm riêng.** Hồi quy `v = edge + grad*sd` trên vùng ramp (loại nền `v<25` và vùng bão hoà `v>=max-12`). Chỉ dùng `(edge, grad, max)` riêng cho từng font khi residual MSE < 250 và `grad ∈ [20,40]`, `edge ∈ [110,145]`. Residual cao nghĩa là **nguồn TTF sai**, không phải shader khác → dùng truyền chung rồi chỉnh `edge` theo đo độ dày.
4. **Chọn TTF nguồn bằng so khớp hình dạng, không bằng tên family.** Raster ASCII tham chiếu từ mọi TTF candidate, căn crop theo MSE nhỏ nhất, xếp hạng. Chỉ đổi khi cải thiện ≥ 20 % và MSE tuyệt đối thấp.
5. **Font khớp hình dạng nhưng thiểu repertoire thì loại.** Trước khi nhận TTF, kiểm `all(cp in cmap for cp in 134 ký tự VN)`. Một số fantasy font (Cinzel, Ailerons) khớp rất tốt nhưng thiếu 96/134 codepoint (Ơ, Ư, U+1EA0–U+1EF9); nhận nó sẽ tạo ransom-note fallback. Vẫn phải có fallback từng glyph sang TTF đầy đủ repertoire để bake không gãy.
6. **Hiệu chuẩn `edge` theo từng family sau khi đổi nguồn.** Vì outline nguồn khác glyph gốc, truyền chung vẫn lệch vài %. Tính sd một lần cho mỗi glyph rồi quét `edge ∈ [118,146]`, chọn giá trị cho tỷ lệ `VN/ASCII` gần 1.00 nhất. Mục tiêu mọi font nằm trong `±7 %`.
7. **Bitmap/BC4 không có edge để chỉnh.** Với atlas bitmap thuần (render trực tiếp 0/255, không distance field), ghi nhận riêng và đừng nhét vào bảng hiệu chuẩn SDF; chỉ còn nút px EM để chỉnh.
8. **Bake từ bản gốc sạch, không bake chồng.** Nếu cache live đã có glyph VN từ lần trước, `missing_cps` sẽ rỗng và lần bake sau im lặng giữ nguyên nét cũ. Luôn chỉ `SOURCE_CACHE` về backup pristine (12 file `.cache/.toc`).
9. **Rebuild phải ghép lại payload text.** `H.Misc_en.cache` chứa cả header `.fl` lẫn `/Languages.bin`. Bake font từ bản gốc sẽ làm text trở lại tiếng Anh nếu không patch lại blob ngôn ngữ vào cặp cache vừa bake.
10. **Verify 3 lớp trước khi chạy client:** text mẫu có dấu, số glyph tăng, và tỷ lệ độ đậm. Thiếu một lớp là chưa xong.
11. **Đo từ ảnh người dùng bằng NumPy khi vision model trả 403/503.** Trừ nền median, ngưỡng `bg+35`, gom cụm theo chiếu cột, đếm run ngang. So cụm ASCII gốc (``BOOK``) với cụm VN trong cùng thanh nav — cùng font, cùng size, bằng chứng trực tiếp nhất.
12. **Launcher có thể khôi phục cả bảng glyph lẫn blob text.** Với engine có ContentUpdate applet, không chỉ hash `/Languages.bin` mà còn ghi đè `F_en.fl` về English-only → `B'N BĒ`, `TH'TIN`, `V'O NIGHTFOLD`. Cài đè **toàn bộ** cặp cache rồi chạy thẳng binary client; `chmod -w` gây `CreateFile Error 5`.

## Công cụ tham chiếu (workspace Soulframe)

| Script | Việc |
|---|---|
| `tools/sdf_forensics.py` | Trích atlas + histogram giá trị SDF của glyph ASCII gốc |
| `tools/font_calibrate.py` | Hồi quy `edge/grad/max` từ sd_field căn crop theo MSE |
| `tools/font_identify.py` | Xếp hạng TTF nguồn, có nhánh ``best_full`` (đủ 134 cp) |
| `tools/build_font_config.py` | Gộp báo cáo thành cấu hình hiệu lực, có rule loại |
| `tools/font_audit.py` | `mean horizontal ink-run` @ 128, tỷ lệ VN/ASCII mỗi font |
| `tools/font_tune.py` | Quét edge từng font tới parity, số liệu nằm trong ``reports/`` |
| `<workspace>/scripts/35_build_final.py` | Ghép text đã dịch vào cache font vừa bake |
| `<workspace>/scripts/50_play_vi.py` | Cài 12 file + verify 3 lớp + chạy thẳng client |

## Nghiệm thu

- `reports/font_weight_audit.json`: mọi font có `ratio` và `n_base/n_vn > 0`.
- Tỷ lệ trung bình `0.99 ± 0.07`; font của màn hình đang QA nằm trong `±5 %`.
- `0 missing`, `0 zero-rect`, `0 out-of-bounds` trên 18 × 134 glyph.
- Ảnh runtime mới + log verify có cả 3 dòng `OK`.
