# CHƯƠNG 2: NGHIÊN CỨU, HUẤN LUYỆN VÀ ĐÁNH GIÁ MÔ HÌNH AI

## 2.1. Phát biểu bài toán và các thách thức đặc thù

Phân hệ trí tuệ nhân tạo của hệ thống nhận diện và gợi ý ẩm thực Đà Nẵng giải quyết bài toán nhận diện đồng thời nhiều món ăn từ một ảnh đầu vào (`JPEG`, `PNG` hoặc `WebP`) được chụp trong điều kiện thực tế. Đầu ra của phân hệ bao gồm danh sách các món ăn đạt ngưỡng tin cậy tối thiểu (`CONF_THRESHOLD = 0.35`), tên lớp thuộc tập **43 nhãn** (gồm 35 món ăn Việt Nam phổ biến có mã lớp từ `0` đến `34` và 8 đặc sản Đà Nẵng trọng tâm có mã lớp từ `35` đến `42`), xác suất tin cậy, tọa độ khung bao và tỷ lệ hiển thị phục vụ giao diện web, từ đó kết nối với dịch vụ bản đồ (OpenStreetMap và Google Maps) để gợi ý quán ăn phù hợp cho người dùng.

Trong quá trình phân tích dữ liệu và xây dựng mô hình, nhóm xác định ba thách thức kỹ thuật cốt lõi ảnh hưởng trực tiếp đến độ chính xác nhận diện và khả năng triển khai thực tế:

Thứ nhất là hiện tượng **mất cân bằng dữ liệu nghiêm trọng (Class Imbalance)**. Trong bộ dữ liệu 43 lớp dùng cho nhánh phân loại ảnh, lớp có số lượng mẫu lớn nhất (`Banh_beo`) sở hữu **1.283** ảnh cắt ở tập huấn luyện, trong khi hai đặc sản Đà Nẵng là `be_thui` (**145** ảnh) và `mit_tron` (**151** ảnh) chỉ bằng xấp xỉ 1/9 (tỷ lệ chênh lệch **8,85 : 1**). Tính tổng thể, toàn bộ 8 lớp đặc sản Đà Nẵng chỉ chiếm **1.849 / 24.663** ảnh cắt, tương đương **7,50%** tập huấn luyện, khiến các mô hình huấn luyện bằng hàm mất mát tiêu chuẩn dễ thiên lệch về nhóm lớp đa số.

Thứ hai là sự **tương đồng thị giác tinh vi (Fine-grained Visual Similarity)** giữa nhiều món ăn truyền thống Việt Nam. Nhóm món nước sợi trắng (_Bánh canh, Hủ tiếu, Phở, Bún bò Huế, Bún chả cá, Cao lầu, Bún riêu_) có bố cục tô tròn và màu nước dùng gần giống nhau; nhóm món cuốn (_Bánh tráng cuốn thịt heo_ và _Gỏi cuốn_), nhóm cơm nghệ (_Cơm gà Hội An_ và _Cơm chiên gà_), cũng như nhóm gỏi trộn (_Mít trộn_ và _Nộm hoa chuối_) dễ gây nhầm lẫn khi chỉ quan sát ở độ phân giải thấp của đầu phân loại trên mạng phát hiện đối tượng.

Thứ ba là **nhiễu nền và ràng buộc tài nguyên tính toán**. Ảnh chụp thực địa thường chứa mặt bàn, chén nước chấm, đĩa rau sống hoặc bát đĩa rỗng gây dương tính giả. Về hạ tầng, mô hình cần hoàn tất huấn luyện trong giới hạn **3–5 giờ** trên GPU NVIDIA Tesla T4 và phải đủ gọn nhẹ để đáp ứng suy luận thời gian thực trên máy chủ backend.

---

## 2.2. Cơ sở lý thuyết và biện luận lựa chọn thuật toán

### 2.2.1. Đối sánh kiến trúc phát hiện đối tượng (Giai đoạn 1 – Đề xuất vùng món ăn)

Ở giai đoạn đầu tiên, mô hình phát hiện đối tượng chịu trách nhiệm định vị chính xác tất cả các đĩa và tô thức ăn xuất hiện trong ảnh toàn cảnh. Bảng 4 tổng hợp phân tích đối sánh bốn họ kiến trúc tiêu biểu nhằm biện luận cho lựa chọn thuật toán ở giai đoạn đề xuất vùng.

**Bảng 4: Đối sánh các kiến trúc phát hiện đối tượng cho bài toán nhận diện đa món ăn (43 lớp)**

| Kiến trúc                   | Cơ chế                                  | Tham số / GFLOPs                | Ưu điểm chính                                                                                                                                                             | Hạn chế                                                                                                   | Đánh giá              |
| :-------------------------- | :-------------------------------------- | :------------------------------ | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | :-------------------------------------------------------------------------------------------------------- | :-------------------- |
| Faster R-CNN (ResNet50-FPN) | Hai giai đoạn (Anchor-based)            | ~41,8M / ~180 GFLOPs            | Định vị chính xác, đặc trưng RoI sâu                                                                                                                                      | Quá nặng, suy luận chậm trên CPU server, huấn luyện lâu trên GPU T4                                       | Không chọn            |
| RT-DETR-L                   | Transformer End-to-End                  | ~32,0M / ~110 GFLOPs            | Không cần bước lọc NMS, nắm bắt ngữ cảnh toàn cục tốt                                                                                                                     | Đòi hỏi tập dữ liệu rất lớn để hội tụ, tiêu tốn nhiều VRAM trên GPU T4                                    | Không chọn            |
| YOLOv8n                     | Một giai đoạn (Anchor-Free)             | 3,02M / 8,2 GFLOPs              | Tốc độ nhanh, cộng đồng hỗ trợ rộng, hội tụ ổn định (`mAP@0.5 = 0,8432`, `mAP@0.5:0.95 = 0,6962`)                                                                         | Chưa có khối chú ý không gian `C2PSA` và tối ưu `C3k2`; chỉ số `Recall` thấp hơn `YOLO11n` (`-0,0342`)    | Đối chứng thực nghiệm |
| **YOLO11n**                 | **Một giai đoạn (Anchor-Free + C2PSA)** | **2,61M / 6,5 GFLOPs (5,5 MB)** | **Gọn hơn YOLOv8n `-13,6%` tham số và `-20,7%` GFLOPs, tích hợp `C3k2` và `C2PSA`, dẫn đầu thực nghiệm (`mAP@0.5 = 0,8569`, `mAP@0.5:0.95 = 0,7178`, `Recall = 0,7921`)** | **Đầu phân loại ở độ phân giải thấp vẫn còn hạn chế với nhóm món tinh vi (được khắc phục bởi nhánh CNN)** | **Lựa chọn chính**    |

### 2.2.2. Đối sánh kiến trúc phân loại ảnh (Giai đoạn 2 – Thẩm định tinh)

Ở giai đoạn thứ hai, mô hình phân loại ảnh tiếp nhận các vùng ảnh món ăn đã được cắt từ khung bao của giai đoạn một để thẩm định lại nhãn lớp ở mức độ tinh vi. Trong thiết kế lý thuyết ban đầu, nhóm từng cân nhắc kiến trúc `ResNet-50 + CBAM` làm phương án chính nhờ tính trực quan khi chèn khối chú ý vào các tầng đặc trưng sâu. Tuy nhiên, quá trình thực nghiệm đối chứng công bằng trên cùng tập 43 lớp đã cho thấy kiến trúc **`EfficientNet-B0 + GeM + Balanced Loss`** không chỉ vượt trội hoàn toàn về độ chính xác trên cả tập Validation lẫn tập Test mà còn nhẹ hơn gần 6 lần và suy luận nhanh hơn gần 3,9 lần. Bảng 5 tóm tắt kết quả đối sánh các kiến trúc phân loại ảnh.

**Bảng 5: Đối sánh các kiến trúc phân loại ảnh cho bài toán thẩm định tinh 43 lớp ẩm thực**

| Kiến trúc phân loại                       |   Tham số (43 lớp)    | Tốc độ suy luận (GPU T4, batch=128) | Ưu điểm chính                                                                                                                                                                                                                                                                   | Hạn chế với bài toán 43 lớp ẩm thực                                                                                                | Đánh giá           |
| :---------------------------------------- | :-------------------: | :---------------------------------: | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | :--------------------------------------------------------------------------------------------------------------------------------- | :----------------- |
| MobileNetV3-Large                         | ~5,5M _(tham chiếu)_  |                  —                  | Rất nhẹ, tối ưu cho thiết bị di động biên                                                                                                                                                                                                                                       | Sức chứa biểu diễn hạn chế với kết cấu sợi và nước dùng tinh vi                                                                    | Không chọn         |
| ViT-B/16                                  | ~86,6M _(tham chiếu)_ |                  —                  | Nắm bắt quan hệ không gian tầm xa tốt                                                                                                                                                                                                                                           | Thiếu thiên kiến quy nạp cục bộ, dễ quá khớp lớp hiếm (145 ảnh), nặng trên CPU                                                     | Không chọn         |
| ResNet-50 + CBAM + Balanced Loss          | 24,25M (Base: 23,60M) |             2,25 ms/ảnh             | Trọng số khởi tạo `IMAGENET1K_V2` mạnh, phân tầng `layer1–4` thuận tiện nghiên cứu cắt bỏ (`Val Macro F1 = 88,77%`, `Val DN8 F1 = 88,21%`)                                                                                                                                      | Sức chứa tham số lớn hơn nhu cầu của ~24,6 nghìn ảnh cắt gây khoảng cách quá khớp Train–Val ~11%; dung lượng trọng số lớn (~97 MB) | Đối chứng mạnh     |
| **EfficientNet-B0 + GeM + Balanced Loss** |       **4,06M**       |           **0,58 ms/ảnh**           | **Mở rộng hợp chất (Compound Scaling) cùng khối `MBConv` tích hợp chú ý kênh `SE`, nhẹ hơn ResNet-50 ~6 lần, nhanh hơn ~3,9 lần; dẫn đầu tuyệt đối cả Validation (`Macro F1 = 89,60%`, `DN8 F1 = 88,81%`) lẫn Test (`Top-1 = 90,01%`, `Macro F1 = 89,58%`, `DN8 F1 = 87,62%`)** | **Còn nhạy nhẹ với biến thiên góc chụp cục bộ ở tập Test cỡ mẫu nhỏ như `com_ga_hoi_an` (khắc phục bằng cơ chế `Semantic Veto`)**  | **Lựa chọn chính** |

_Ghi chú: Ký hiệu `—` biểu thị kiến trúc chỉ đối sánh ở mức lý thuyết tham khảo, không triển khai huấn luyện và đo tốc độ thực nghiệm trên tập dữ liệu 43 lớp._

### 2.2.3. Cơ chế kiến trúc phát hiện đối tượng và hàm mất mát đa nhiệm

Cả `YOLO11n` (181 lớp huấn luyện / 101 lớp hợp nhất, `2,61M` tham số, `6,5 GFLOPs`) và `YOLOv8n` (`3,02M` tham số, `8,2 GFLOPs`) đều vận hành theo cơ chế không hộp neo (_Anchor-Free_) kết hợp chiến lược gán nhãn động theo mức độ căn chỉnh tác vụ (_Task-Aligned Assigner – TAL_). Điểm nâng cấp cốt lõi của `YOLO11n` so với `YOLOv8n` nằm ở việc thay thế các khối `C2f` bằng khối `C3k2` gọn nhẹ hơn về phép tính, đồng thời bổ sung khối chú ý không gian `C2PSA` ngay sau tầng tổng hợp đa tỷ lệ `SPPF`. Nhờ vậy, mạng tập trung hiệu quả hơn vào các vùng đĩa thức ăn nhỏ hoặc chồng lấn trên bàn ăn. Hàm mất mát đa nhiệm tối ưu đồng thời ba thành phần được biểu diễn như sau:

$$L_{\text{YOLO}} = 7.5 \cdot L_{\text{CIoU}} + 0.5 \cdot L_{\text{BCE}} + 1.5 \cdot L_{\text{DFL}}$$

Trong đó, hệ số trọng số dành cho bài toán định vị khung bao (`box = 7,5` và `dfl = 1,5`) lớn hơn nhiều so với hệ số phân loại lớp (`cls = 0,5`). Cấu trúc trọng số này lý giải vì sao `YOLO11n` đạt độ chính xác định vị khung thức ăn rất cao nhưng vẫn có xu hướng nhầm lẫn giữa các món ăn có kết cấu gần giống nhau, tạo tiền đề trực tiếp cho kiến trúc thẩm định tinh bằng mạng CNN ở giai đoạn hai.

### 2.2.4. Cơ chế mạng phân loại tinh: ResNet-50 + CBAM và EfficientNet-B0 + GeM

Ở nhánh đối chứng **`ResNet-50 + CBAM`**, mô hình được khởi tạo từ trọng số `IMAGENET1K_V2` và tinh chỉnh toàn phần trên ảnh cắt kích thước $224 \times 224$. Hai khối chú ý tích chập **CBAM** (kết hợp chú ý kênh $M_c$ với tỷ lệ nén `ratio = 16` và chú ý không gian $M_s$ dùng bộ lọc tích chập $7 \times 7$) được chèn sau tầng `layer3` (1024 kênh, $14 \times 14$) và tầng `layer4` (2048 kênh, $7 \times 7$) theo cơ chế trộn dư nhằm bảo toàn biểu diễn đặc trưng gốc:

$$F_{\text{out}} = 0.5 \cdot \text{SA}(\text{CA}(F)) + 0.5 \cdot F$$

Tầng phân loại cuối bổ sung `Dropout(0.3)` trước lớp kết nối đầy đủ. Hai khối CBAM làm tăng thêm **655.560 tham số** (~2,78%), nâng tổng quy mô mô hình từ `23,60M` lên `24,25M`.

Ở nhánh lựa chọn chính **`EfficientNet-B0 + GeM`**, mô hình sử dụng trọng số khởi tạo `IMAGENET1K_V1` với các khối nghịch đảo `MBConv` tích hợp sẵn cơ chế chú ý kênh **Squeeze-and-Excitation (SE)** xuyên suốt toàn mạng (chỉ gồm `4,06M` tham số cho 43 lớp). Nhằm nâng cao khả năng phân biệt chi tiết tinh vi của món ăn, nhóm thay thế tầng gộp trung bình toàn cục (`AdaptiveAvgPool2d`) bằng lớp **Generalized Mean Pooling (GeM)** có tham số mũ $p$ học được:

$$f^{(g)}_k = \left( \frac{1}{|\mathcal{X}_k|} \sum_{x \in \mathcal{X}_k} \max(x, \epsilon)^{p} \right)^{1/p}, \quad p \ge 1.0,\ \epsilon = 10^{-6}$$

Tham số $p$ được khởi tạo tại `3,0` (chặn dưới $p \ge 1,0$ và tính lũy thừa ở độ chính xác đơn `float32` để tránh tràn số khi bật huấn luyện hỗn hợp AMP). Khác với gộp trung bình ($p = 1$) dễ làm loãng tín hiệu đặc trưng bởi phần nền bát đĩa, GeM với $p > 1$ khuếch đại có chọn lọc các vùng kích hoạt nổi bật như lát chả cá, độ dày sợi bánh canh hay lớp rau răm. Kết thúc huấn luyện, tham số $p$ hội tụ ổn định về **`2,9737`**, chỉ tăng đúng **1 tham số** so với bản cơ sở (tổng `4.062.632` tham số, vẫn giữ nguyên mức `4,06M`), kết hợp `Dropout(0.3)` trước lớp tuyến tính `Linear(1280, 43)`.

### 2.2.5. Hàm mất mát cân bằng lớp kết hợp làm mượt nhãn và nguyên tắc đánh giá

Để giải quyết bài toán mất cân bằng lớp 8,85 : 1 và chống hiện tượng quá khớp tự tin, nhóm áp dụng hàm mất mát **Class-Balanced Label Smoothing Cross-Entropy** cho cả hai phiên bản cải tiến (`ResNet-50 + CBAM + Balanced Loss` và `EfficientNet-B0 + GeM + Balanced Loss`). Trọng số từng lớp được tính trực tiếp từ phân bố tập huấn luyện theo công thức $w_c = (N_{\max} / N_c)^\gamma$ với $\gamma = 0.5$ và chuẩn hóa sao cho $w'_c = K \cdot w_c / \sum_{j=1}^{K} w_j$ ($K = 43$). Theo đó, lớp nhiều mẫu nhất (`Banh_beo`, 1.283 ảnh) nhận trọng số **0,615**, còn lớp ít mẫu nhất (`be_thui`, 145 ảnh) nhận trọng số **1,829** (gấp ~2,97 lần). Kết hợp hệ số làm mượt nhãn $\varepsilon = 0.1$, phân bố mục tiêu trở thành $y'_i = (1 - \varepsilon) y_i + \varepsilon / 43$ với đỉnh xác suất lớp đúng $\approx 0,9023$, giúp làm mịn biên quyết định và hiệu chuẩn xác suất Softmax phục vụ tầng `Semantic Veto`.

Về phương pháp luận đánh giá, hệ thống tuân thủ nghiêm ngặt nguyên tắc **tách biệt hai nhánh**: tuyệt đối không so sánh ngang `mAP` của bài toán phát hiện đối tượng với `Accuracy` hoặc `F1-Score` của bài toán phân loại ảnh. Nhánh YOLO được đánh giá độc lập qua `Precision`, `Recall`, `mAP@0.5`, `mAP@0.5:0.95` và hàm mất mát kiểm thử (`Val Box Loss`, `Val Cls Loss`); nhánh CNN sử dụng **Macro F1 trên toàn bộ 43 lớp** và **DN8 F1 trên 8 đặc sản Đà Nẵng** làm tiêu chí chọn điểm dừng tối ưu.

---

## 2.3. Quy trình xây dựng và tinh lọc dữ liệu

### 2.3.1. Lộ trình xây dựng và tinh lọc dữ liệu qua 7 giai đoạn

Để khắc phục nhiễu nhãn từ dữ liệu công khai và đảm bảo hiệu năng cao trên 8 món đặc sản địa phương, bộ dữ liệu chuẩn của đề tài được xây dựng và tinh lọc tuần tự qua 7 giai đoạn:

1. **VietFood68 (68 lớp – dữ liệu gốc):** Gồm `161.733` ảnh huấn luyện, `6.602` ảnh kiểm thử và `3.284` ảnh kiểm tra độc lập. Qua kiểm định, nhóm phát hiện tập huấn luyện đã bị tăng cường ngoại tuyến mạnh từ khoảng 30 nghìn ảnh gốc (~67,5% số ảnh chứa $\ge 4$ loại món và ~68% có dấu hiệu ghép méo, mờ, trong khi tỷ lệ này ở tập kiểm thử chỉ là 2–3%), đồng thời chứa nhiều ảnh rác cùng 12 lớp tạp không phải món ăn Việt Nam (_Rau, Con người, Hamburger, Khoai tây chiên, Bông cải, Ớt chuông, Phô mai, Trứng, Cà chua, Cà rốt, Chanh, Dưa leo_).
2. **VietFood56 (56 lớp – làm sạch lần 1):** Phân tách tập huấn luyện thành bốn nhóm (`22.109` ảnh đơn sạch, `134.855` ảnh ghép, `1.212` ảnh chưa rõ và `3.557` ảnh nền/nhiễu), sau đó loại bỏ 12 lớp tạp cùng ảnh ghép nhiễu, thu được `21.999` ảnh huấn luyện (gồm `660` ảnh nền) và `5.977` ảnh kiểm thử (gồm `299` ảnh nền).
3. **Bộ dữ liệu 8 đặc sản Đà Nẵng (tự thu thập):** Thu thập khoảng 1.700 ảnh thực tế và gán nhãn thủ công qua Roboflow theo tỷ lệ 70/21/9 (`1.160` huấn luyện, `343` kiểm thử, `159` kiểm tra), bao phủ 8 món trọng tâm: `banh_bot_loc`, `banh_trang_cuon_thit_heo`, `banh_trang_kep`, `be_thui`, `com_ga_hoi_an`, `kem_bo`, `mit_tron` và `oc_hut`.
4. **VietFood64 (64 lớp – gộp thử nghiệm lần 1):** Hợp nhất VietFood56 với 8 đặc sản Đà Nẵng (`24.319` huấn luyện, `6.320` kiểm thử). Kết quả thực nghiệm cho thấy hiệu năng trên 8 món Đà Nẵng bị suy giảm do xung đột ngữ nghĩa trực tiếp với các lớp nguyên liệu đơn lẻ.
5. **Bộ dữ liệu 35 lớp (tinh lọc lần 2):** Loại bỏ tiếp 21 lớp nguyên liệu hoặc món phụ có độ chính xác thấp và chồng chéo nhãn với đặc sản Đà Nẵng (_Banh trang, Bun, Ca, Ca phao, Canh, Cha, Com, Cu kieu, Cua, Dau hu, Dua chua, Mi, Muc, Nam, Oc, Salad, Thit bo, Thit ga, Thit heo, Thit nuong, Tom_ — điển hình là xung đột giữa `Oc` với `oc_hut`, `Banh trang` với `banh_trang_kep`/`banh_trang_cuon_thit_heo`, và `Com`/`Thit ga` với `com_ga_hoi_an`), thu được `15.713` ảnh huấn luyện và `4.056` ảnh kiểm thử.
6. **Bộ dữ liệu phát hiện đối tượng chính thức (43 lớp):** Hợp nhất 35 món Việt Nam đã tinh lọc với 8 đặc sản Đà Nẵng, đạt quy mô `16.873` ảnh huấn luyện, `4.399` ảnh kiểm thử và `2.202` ảnh kiểm tra độc lập.
7. **Bộ dữ liệu phân loại ảnh chính thức (43 lớp):** Trích xuất vùng ảnh cắt từ nhãn chuẩn của bộ 43 lớp theo quy trình chống rò rỉ dữ liệu ở mục 2.3.2.

[Chèn Hình 1: Sơ đồ quy trình xây dựng và tinh lọc dữ liệu qua 7 giai đoạn (lưu ý cập nhật nhãn đầu ra nhánh phân loại từ ResNet-50 sang EfficientNet-B0 + GeM)]

### 2.3.2. Quy trình trích xuất vùng ảnh món ăn và chống rò rỉ dữ liệu

Bộ dữ liệu dành cho nhánh phân loại CNN được cắt trực tiếp từ các khung bao chuẩn của bộ 43 lớp phát hiện đối tượng với nguyên tắc bảo toàn tuyệt đối tập chia `Train / Valid / Test` (Zero Data Leakage), đảm bảo không có bất kỳ món ăn nào từ cùng một ảnh bàn ăn gốc xuất hiện đồng thời ở cả tập huấn luyện và tập đánh giá. Mỗi ảnh trước khi cắt đều được chuẩn hóa chiều hướng bằng `EXIF transpose`, mở rộng biên ngữ cảnh thêm 5% mỗi cạnh (`CONTEXT_PADDING = 0.05`) để giữ lại viền bát đĩa, đồng bộ chỉ số lớp từ `00` đến `42`, đồng thời loại bỏ các vùng cắt quá nhỏ (`< 32×32` pixel) hoặc quá dẹt có tỷ lệ cạnh `> 5,0`. Thống kê chi tiết quá trình trích xuất được trình bày ở Bảng 6.

**Bảng 6: Thống kê quá trình lọc và trích xuất bộ dữ liệu phân loại ảnh 43 lớp**

| Tập dữ liệu   | Số ảnh gốc (YOLO) | Tổng khung bao gốc | Ảnh cắt hợp lệ (CNN) | Bị loại (< 32 px) | Bị loại (Tỷ lệ > 5,0) |
| :------------ | :---------------: | :----------------: | :------------------: | :---------------: | :-------------------: |
| Train         |      16.873       |       25.034       |        24.663        |        258        |          113          |
| Valid         |       4.399       |       5.909        |        5.772         |        119        |          18           |
| Test          |       2.202       |       2.869        |        2.832         |        32         |           5           |
| **Tổng cộng** |    **23.474**     |     **33.812**     |      **33.267**      |      **409**      |        **136**        |

Riêng nhóm 8 đặc sản Đà Nẵng chiếm **1.849** mẫu ở tập Train, **515** mẫu ở tập Validation và **238** mẫu ở tập Test.

### 2.3.3. Tiền xử lý dữ liệu và tăng cường ảnh trên GPU

Nhằm loại bỏ nút thắt cổ chai đọc đĩa trong quá trình huấn luyện nhiều biến thể CNN, toàn bộ ảnh cắt hợp lệ được đưa trước vào bộ nhớ đệm định dạng `uint8` kích thước $256 \times 256$. Trong quá trình huấn luyện, các phép tăng cường dữ liệu được thực thi trực tiếp theo lô trên GPU, bao gồm cắt ngẫu nhiên kết hợp đổi kích thước `RandomResizedCrop(224, scale=(0.75, 1.0))`, lật ngang ngẫu nhiên xác suất `0,5`, biến đổi màu sắc `ColorJitter(0.15, 0.15, 0.15, 0.05)` và chuẩn hóa theo kỳ vọng, độ lệch chuẩn ImageNet. Đối với hai tập Validation và Test, ảnh được cắt trung tâm cố định `CenterCrop(224)` từ ảnh đệm $256 \times 256$ để đảm bảo tính nhất quán khi đánh giá.

### 2.3.4. Thiết lập siêu tham số đối chứng công bằng

Để đảm bảo mọi so sánh giữa các họ mô hình phản ánh đúng năng lực kiến trúc và cải tiến thuật toán, nhóm khóa cố định bộ siêu tham số trên từng nhánh:

- **Nhánh phát hiện đối tượng (`YOLO11n` và `YOLOv8n`):** Kích thước ảnh `640×640`, kích thước lô `32`, tối đa `50` epochs, dừng sớm `patience = 15`, bộ tối ưu tự động (`optimizer = auto`), lịch tốc độ học cosine (`cos_lr = True`), bật tăng cường Mosaic (`mosaic = 1.0`) và tắt ở 10 epoch cuối (`close_mosaic = 10`), hạt giống ngẫu nhiên `seed = 0`, huấn luyện độ chính xác hỗn hợp (`AMP = True`).
- **Nhánh phân loại ảnh (5 biến thể `ResNet-50` và `EfficientNet-B0`):** Hạt giống ngẫu nhiên `SEED = 42`, kích thước ảnh đầu vào `224×224`, kích thước lô `64` (huấn luyện) và `128` (đánh giá), tối đa `25` epochs, dừng sớm `patience = 7` theo chỉ số `Val Macro F1`, bộ tối ưu `AdamW(lr = 1e-4, weight_decay = 1e-2)`, lịch tốc độ học `CosineAnnealingLR(T_max = 25, eta_min = 1e-6)` và `AMP = True`.

---

## 2.4. Kết quả thực nghiệm và cải tiến mô hình

### 2.4.1. Thực nghiệm nhánh phát hiện đối tượng

Trước khi đối chứng giữa hai họ kiến trúc Detector, Bảng 7 ghi nhận quá trình cải thiện hiệu năng của `YOLO11n` xuyên suốt 6 phiên bản dữ liệu trên cùng cấu hình huấn luyện (`imgsz = 640`, `batch = 32`, AMP trên GPU Tesla T4).

**Bảng 7: Hiệu năng của YOLO11n qua các giai đoạn tinh lọc dữ liệu**

| Phiên bản dữ liệu           | Số lớp | Số ảnh Train / Val | Epochs & Thời gian   | Precision  |   Recall   |  mAP@0.5   | mAP@0.5:0.95 |
| :-------------------------- | :----: | :----------------: | :------------------- | :--------: | :--------: | :--------: | :----------: |
| VietFood68                  |   68   |  161.733 / 6.602   | 3 ep (2,25 giờ)      |   0,701    |   0,612    |   0,670    |    0,509     |
| VietFood56                  |   56   |   21.999 / 5.977   | 25 ep (2,27 giờ)     |   0,752    |   0,670    |   0,729    |    0,602     |
| DaNang_8                    |   8    |    1.160 / 343     | 50 ep (0,27 giờ)     |   0,845    |   0,767    |   0,829    |    0,606     |
| VietFood64                  |   64   |   24.319 / 6.320   | 25 ep (2,56 giờ)     |   0,777    |   0,699    |   0,756    |    0,627     |
| VietFood35                  |   35   |   15.713 / 4.056   | 50 ep (3,50 giờ)     |   0,858    |   0,805    |   0,875    |    0,753     |
| **VietFood43 (Chính thức)** | **43** | **16.873 / 4.399** | **50 ep (4,11 giờ)** | **0,8495** | **0,7921** | **0,8569** |  **0,7178**  |

Quá trình tinh lọc loại bỏ 21 lớp nguyên liệu gây xung đột (từ 64 lớp xuống 43 lớp) giúp `YOLO11n` tăng vọt **+0,1009** ở `mAP@0.5` và **+0,0908** ở `mAP@0.5:0.95`; riêng trung bình 8 lớp đặc sản Đà Nẵng tăng **+0,0405** `mAP@0.5` (từ `0,7623` lên `0,8028`).

Tiếp theo, nhằm kiểm chứng khách quan sự vượt trội của `YOLO11n` so với thế hệ tiền nhiệm `YOLOv8n`, nhóm tiến hành huấn luyện đối chứng cả hai mô hình trên cùng bộ dữ liệu chính thức 43 lớp với bộ siêu tham số khóa hoàn toàn giống nhau. Kết quả tại epoch đạt đỉnh (chọn theo `mAP@0.5:0.95`) được trình bày trong Bảng 8.

**Bảng 8: Đối chứng thực nghiệm trực tiếp giữa YOLO11n và YOLOv8n trên bộ dữ liệu 43 lớp**

| Mô hình Detector                            |  Tham số / GFLOPs   | Epochs (Best Ep) | Precision  |   Recall    |   mAP@0.5   | mAP@0.5:0.95 | Val Box Loss | Val Cls Loss |
| :------------------------------------------ | :-----------------: | :--------------: | :--------: | :---------: | :---------: | :----------: | :----------: | :----------: |
| **YOLO11n (Chọn)**                          |   **2,61M / 6,5**   |    50 (Ep 47)    |   0,8495   | **0,7921**  | **0,8569**  |  **0,7178**  |  **0,5967**  |  **0,6627**  |
| YOLOv8n (Đối chứng)                         |     3,02M / 8,2     |    50 (Ep 49)    | **0,8528** |   0,7579    |   0,8432    |    0,6962    |    0,6396    |    0,7206    |
| **Chênh lệch ($\Delta$ YOLO11n − YOLOv8n)** | **−13,6% / −20,7%** |        —         |  −0,0033   | **+0,0342** | **+0,0137** | **+0,0216**  | **−0,0429**  | **−0,0579**  |

Phân tích động học huấn luyện cho thấy cả hai mô hình đều hưởng lợi rõ rệt từ chiến lược tắt tăng cường Mosaic ở 10 epoch cuối (tại Epoch 41): ở `YOLO11n`, mất mát phân loại huấn luyện giảm đột ngột **25,9%** (từ `0,8319` xuống `0,6167`) và mất mát khung bao giảm **8,3%** (từ `0,5671` xuống `0,5202`), hội tụ mượt đến Epoch 50 (`Val Box Loss = 0,5960`, `Val Cls Loss = 0,6622`) với đỉnh tại Epoch 47. Tương tự, `YOLOv8n` giảm **21,2%** mất mát phân loại (`0,8443` xuống `0,6656`) và **6,1%** mất mát khung bao (`0,5755` xuống `0,5406`) tại Epoch 41, đạt đỉnh ở Epoch 49 nhưng duy trì mức mất mát kiểm thử cao hơn `YOLO11n` xuyên suốt nửa sau chu kỳ huấn luyện.

Xét trên vai trò thực tế của Giai đoạn 1 trong kiến trúc lai hai giai đoạn, dù `YOLOv8n` có `Precision` nhỉnh hơn `0,0033`, nhưng `Recall` lại thấp hơn tới `0,0342`. Vì mọi đĩa thức ăn bị bỏ sót ngay từ khâu đề xuất vùng sẽ không thể khôi phục ở khâu phân loại tinh, ưu thế đồng thời về `Recall` (`+0,0342`), `mAP@0.5` (`+0,0137`), `mAP@0.5:0.95` (`+0,0216`), cùng chi phí tính toán gọn hơn (`−13,6%` tham số và `−20,7%` GFLOPs) khẳng định **`YOLO11n`** là lựa chọn tối ưu cho Giai đoạn 1.

[Chèn Hình 2: Biểu đồ đối sánh các chỉ số mAP@0.5, mAP@0.5:0.95, Precision và Recall giữa YOLO11n và YOLOv8n trên tập 43 lớp]

[Chèn Hình 3: Đường cong huấn luyện và hội tụ của YOLO11n và YOLOv8n qua 50 epoch trên tập dữ liệu 43 lớp]

Chi tiết hiệu năng của `YOLO11n` trên 8 lớp đặc sản Đà Nẵng ở tập Validation được thống kê tại Bảng 9. Có thể thấy hai lớp `banh_bot_loc` (`mAP@0.5 = 0,684`, `Recall = 0,608`) và `banh_trang_cuon_thit_heo` (`mAP@0.5 = 0,720`, `Precision = 0,696`) vẫn là điểm yếu phân loại khi sử dụng `YOLO11n` đơn lẻ, củng cố tính cấp thiết của nhánh thẩm định tinh bằng CNN.

**Bảng 9: Hiệu năng chi tiết của YOLO11n (43 lớp) trên 8 lớp đặc sản Đà Nẵng (tập Validation)**

| ID  | Tên lớp đặc sản Đà Nẵng    | Số khung Val | Precision | Recall | mAP@0.5 | mAP@0.5:0.95 |
| :-: | :------------------------- | :----------: | :-------: | :----: | :-----: | :----------: |
| 35  | `banh_bot_loc`             |      79      |   0,783   | 0,608  |  0,684  |    0,486     |
| 36  | `banh_trang_cuon_thit_heo` |      88      |   0,696   | 0,727  |  0,720  |    0,598     |
| 37  | `banh_trang_kep`           |      55      |   0,693   | 0,818  |  0,810  |    0,609     |
| 38  | `be_thui`                  |      43      |   0,870   | 0,814  |  0,884  |    0,707     |
| 39  | `com_ga_hoi_an`            |      90      |   0,762   | 0,733  |  0,786  |    0,589     |
| 40  | `kem_bo`                   |      58      |   0,905   | 0,793  |  0,873  |    0,680     |
| 41  | `mit_tron`                 |      50      |   0,938   | 0,740  |  0,820  |    0,544     |
| 42  | `oc_hut`                   |      54      |   0,798   | 0,722  |  0,845  |    0,516     |

### 2.4.2. Thực nghiệm nhánh phân loại ảnh (ResNet-50 và EfficientNet-B0)

Trên bộ dữ liệu phân loại ảnh 43 lớp, nhóm triển khai hệ thống thực nghiệm đối chứng gồm 5 biến thể thuộc hai họ kiến trúc theo lộ trình nâng cấp có kiểm soát: bắt đầu từ mô hình cơ sở (`Baseline`), bổ sung cơ chế chú ý hoặc gộp đặc trưng chọn lọc (`CBAM` / `GeM + Dropout`), và cuối cùng áp dụng hàm mất mát cân bằng lớp kết hợp làm mượt nhãn (`Balanced Loss`). Toàn bộ kết quả đánh giá tổng hợp trên hai tập Validation và Test được trình bày tại Bảng 10.

**Bảng 10: Tổng hợp kết quả thực nghiệm đối chứng 5 biến thể CNN trên tập 43 lớp**

| Hạng  | Họ mô hình          | Phiên bản thử nghiệm                             | Params (M) | Suy luận (ms/ảnh) | Best Ep | Val Top-1  | Val Macro F1 | Val DN8 F1 | Test Top-1 | Test Macro F1 | Test DN8 F1 | Min Val Loss |
| :---: | :------------------ | :----------------------------------------------- | :--------: | :---------------: | :-----: | :--------: | :----------: | :--------: | :--------: | :-----------: | :---------: | :----------: |
| **1** | **EfficientNet-B0** | **EfficientNet-B0 + GeM + Balanced Loss (Chọn)** |  **4,06**  |     **0,58**      | **22**  | **89,59%** |  **89,60%**  | **88,81%** | **90,01%** |  **89,58%**   | **87,62%**  |    1,1281    |
|   2   | EfficientNet-B0     | EfficientNet-B0 Baseline                         |    4,06    |       0,78        |   19    |   89,29%   |    89,23%    |   88,12%   |   88,59%   |    87,96%     |   85,55%    |  **0,4567**  |
|   3   | ResNet-50           | ResNet-50 + CBAM + Balanced Loss                 |   24,25    |       2,25        |   17    |   88,74%   |    88,77%    |   88,21%   |   87,64%   |    87,59%     |   84,54%    |    1,1188    |
|   4   | ResNet-50           | ResNet-50 Baseline                               |   23,60    |         —         |   23    |   88,84%   |    88,58%    |   86,38%   |   88,74%   |    88,12%     |   85,29%    |    0,5021    |
|   5   | ResNet-50           | ResNet-50 + CBAM                                 |   24,25    |         —         |   22    |   88,81%   |    88,44%    |   85,99%   |   87,92%   |    87,49%     |   84,68%    |    0,4967    |

_Ghi chú: Tốc độ suy luận được đo theo lô `batch = 128` trên GPU Tesla T4; hai phiên bản `ResNet-50 Baseline` và `ResNet-50 + CBAM` không đo riêng thời gian suy luận (ký hiệu `—`). Trị số `Min Val Loss` của hai biến thể dùng `Class-Balanced Label Smoothing CE` ($\varepsilon = 0,1$, sàn ~1,12) có thang đo toán học khác với `CrossEntropyLoss` chuẩn (~0,45–0,50) nên không so sánh trực tiếp giá trị tuyệt đối giữa hai hàm mất mát._

[Chèn Hình 4: Biểu đồ đối sánh Val Macro F1 (43 lớp) và Val DN8 F1 (8 đặc sản Đà Nẵng) giữa 5 biến thể CNN]

Nhằm đánh giá sâu tác động của từng cải tiến lên nhóm mục tiêu trọng tâm, Bảng 11 đối chiếu điểm F1-Score chi tiết trên toàn bộ 8 lớp đặc sản Đà Nẵng (tổng 515 mẫu Validation và 238 mẫu Test).

**Bảng 11: Chi tiết F1-Score trên 8 lớp đặc sản Đà Nẵng giữa các biến thể CNN**

| ID  | Lớp đặc sản Đà Nẵng        | Mẫu Val | ResNet-50 Baseline (Val) | ResNet-50 + CBAM (Val) | ResNet-50 + CBAM + Bal. (Val) | EffNet-B0 Baseline (Val) | **EffNet-B0 + GeM + Bal. (Val)** | Mẫu Test | ResNet-50 Baseline (Test) | EffNet-B0 Baseline (Test) | **EffNet-B0 + GeM + Bal. (Test)** |
| :-: | :------------------------- | :-----: | :----------------------: | :--------------------: | :---------------------------: | :----------------------: | :------------------------------: | :------: | :-----------------------: | :-----------------------: | :-------------------------------: |
| 35  | `banh_bot_loc`             |   77    |          83,44%          |         82,93%         |          **86,96%**           |          81,61%          |              79,77%              |    50    |          78,35%           |        **90,38%**         |              85,71%               |
| 36  | `banh_trang_cuon_thit_heo` |   88    |          86,67%          |         89,02%         |            88,37%             |          90,06%          |            **91,86%**            |    26    |        **87,72%**         |          86,21%           |              84,21%               |
| 37  | `banh_trang_kep`           |   55    |        **93,46%**        |         86,21%         |            92,04%             |          90,91%          |              92,86%              |    27    |          89,29%           |          87,72%           |            **89,29%**             |
| 38  | `be_thui`                  |   43    |          83,78%          |         87,06%         |          **89,16%**           |          87,50%          |              88,10%              |    18    |          86,49%           |          84,85%           |            **91,43%**             |
| 39  | `com_ga_hoi_an`            |   90    |          86,36%          |         90,40%         |            90,17%             |          90,40%          |            **93,33%**            |    45    |        **85,00%**         |          72,00%           |              75,61%               |
| 40  | `kem_bo`                   |   58    |          91,89%          |         89,52%         |          **92,59%**           |          91,23%          |              92,04%              |    22    |          93,33%           |          93,33%           |            **95,65%**             |
| 41  | `mit_tron`                 |   50    |          74,16%          |         70,45%         |            73,68%             |        **83,33%**        |              79,21%              |    22    |          73,68%           |          73,47%           |            **82,61%**             |
| 42  | `oc_hut`                   |   54    |          91,26%          |         92,31%         |            92,73%             |          89,91%          |            **93,33%**            |    28    |          88,46%           |        **96,43%**         |            **96,43%**             |
|  —  | **Trung bình (`DN8 F1`)**  | **515** |          86,38%          |         85,99%         |            88,21%             |          88,12%          |            **88,81%**            | **238**  |          85,29%           |          85,55%           |            **87,62%**             |

_Ghi chú: Phiên bản `ResNet-50 + CBAM + Balanced Loss` không lưu bảng tách F1 từng lớp trên tập Test nên không liệt kê theo từng dòng; giá trị trung bình `Test DN8 F1` tổng thể của phiên bản này là `84,54%` (như ở Bảng 10)._

Để làm rõ cơ chế giúp `EfficientNet-B0 + GeM + Balanced Loss` vượt trội về khả năng tổng quát hóa, Bảng 12 phân tích động học hội tụ và mức độ quá khớp giữa tập huấn luyện và tập kiểm thử của cả 5 mô hình.

**Bảng 12: Động học hội tụ và khoảng cách quá khớp (Train–Val Gap) của 5 biến thể CNN**

| Phiên bản CNN                             | Số Ep chạy | Best Ep | Train Acc tại Best Ep | Val Top-1 tại Best Ep | Khoảng cách Train–Val | Min Val Loss (Epoch) | Val Loss tại Ep cuối |
| :---------------------------------------- | :--------: | :-----: | :-------------------: | :-------------------: | :-------------------: | :------------------: | :------------------: |
| ResNet-50 Baseline                        |     25     |   23    |        99,87%         |        88,84%         |        11,03%         |    0,5021 (Ep 10)    |    0,5252 (Ep 25)    |
| ResNet-50 + CBAM                          |     25     |   22    |        99,83%         |        88,81%         |        11,03%         |    0,4967 (Ep 23)    |    0,5016 (Ep 25)    |
| ResNet-50 + CBAM + Balanced Loss          |     24     |   17    |        99,71%         |        88,74%         |        10,97%         |    1,1188 (Ep 24)    |    1,1188 (Ep 24)    |
| EfficientNet-B0 Baseline                  |     25     |   19    |        98,37%         |        89,29%         |         9,08%         |    0,4567 (Ep 21)    |    0,4585 (Ep 25)    |
| **EfficientNet-B0 + GeM + Balanced Loss** |   **25**   | **22**  |      **98,43%**       |      **89,59%**       |       **8,84%**       |  **1,1281 (Ep 22)**  |  **1,1281 (Ep 25)**  |

Từ tổng hợp số liệu ở Bảng 10, Bảng 11 và Bảng 12, nhóm chốt **`EfficientNet-B0 + GeM + Balanced Loss`** làm mô hình phân loại tinh chính thức dựa trên bốn luận cứ định lượng rõ ràng. Trước hết, mô hình dẫn đầu tuyệt đối trên mọi thước đo trọng tâm ở cả Validation (`Val Top-1 = 89,59%`, `Val Macro F1 = 89,60%`, `Val DN8 F1 = 88,81%`) lẫn Test độc lập (`Test Top-1 = 90,01%`, `Test Macro F1 = 89,58%`, `Test DN8 F1 = 87,62%`), vượt `ResNet-50 + CBAM + Balanced Loss` lần lượt `+0,83%` Val Macro F1, `+1,99%` Test Macro F1 và `+3,08%` Test DN8 F1. Thứ hai, trên tập dữ liệu ~24,6 nghìn ảnh cắt, `ResNet-50` (~24M tham số) bộc lộ hiện tượng dư thừa dung lượng khi học thuộc tập huấn luyện lên trên `99,7%` với khoảng cách Train–Val ~11%, trong khi `EfficientNet-B0` (`4,06M` tham số) hạ khoảng cách này xuống **8,84%**, đạt cực tiểu mất mát kiểm thử trùng đúng `Best Epoch = 22` (`1,1281`) và không bật tăng ở các epoch cuối; việc `Test Top-1 (90,01%)` nhỉnh hơn `Val Top-1 (89,59%)` xác nhận mô hình không quá khớp vào tập kiểm thử. Thứ ba, so với `EfficientNet-B0 Baseline`, tổ hợp GeM Pooling, Dropout(0.3) và Class-Balanced Label Smoothing mang lại bước nhảy rõ rệt trên tập Test (`+1,42%` Top-1, `+1,62%` Macro F1 và `+2,07%` DN8 F1), đặc biệt nâng lớp thiểu số khó nhất là `mit_tron` lên `82,61%` Test F1 (`+8,93%` so với `ResNet-50 Baseline`). Cuối cùng, về đánh đổi chi phí triển khai, mô hình gọn hơn `ResNet-50 + CBAM` gần **6 lần** về số tham số (`4,06M` so với `24,25M`), suy luận nhanh hơn **~3,9 lần** trên GPU T4 (`0,58 ms/ảnh` so với `2,25 ms/ảnh`) và chỉ cần khoảng **29 phút** (`0,488 giờ`) để huấn luyện hoàn chỉnh 25 epoch.

[Chèn Hình 5: Đường cong huấn luyện (Loss và Validation Metrics) của mô hình EfficientNet-B0 + GeM + Balanced Loss qua 25 epoch]

[Chèn Hình 6: Ma trận nhầm lẫn chuẩn hóa trên tập Validation (43 lớp) của mô hình EfficientNet-B0 + GeM + Balanced Loss]

### 2.4.3. Phân tích lỗi theo nhóm lớp

Dù `EfficientNet-B0 + GeM + Balanced Loss` nâng mặt bằng độ chính xác toàn cục lên xấp xỉ 90%, việc kiểm tra chi tiết từng lớp cho thấy sai số vẫn tập trung vào ba nhóm nguyên nhân thị giác đặc thù như tổng hợp ở Bảng 13.

**Bảng 13: Phân tích lỗi theo nhóm lớp và mức cải thiện từ ResNet-50 + CBAM + Balanced Loss sang EfficientNet-B0 + GeM + Balanced Loss**

| Nhóm nguyên nhân lỗi                              | Các lớp điển hình (Val F1: ResNet-50 + CBAM + Bal. $\rightarrow$ EfficientNet-B0 + GeM + Bal.)                                                                                                                                                                                                                         | Nguyên nhân thị giác và cơ chế cải thiện / sai số                                                                                                                                                                                                                                               |
| :------------------------------------------------ | :--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | :---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. Nhóm món nước sợi trắng đồng dạng              | `Banh_canh` (69,69% $\rightarrow$ **74,23%**), `Hu_tieu` (74,26% $\rightarrow$ **78,69%**), `Bun_cha_ca` (78,57% $\rightarrow$ **83,20%**), `Bun_rieu` (80,88% $\rightarrow$ 80,96%), `Bun_bo_Hue` (85,19% $\rightarrow$ 83,80%), `Pho` (84,10% $\rightarrow$ **84,62%**), `Cao_lau` (87,24% $\rightarrow$ **87,75%**) | Cùng bố cục tô tròn, nước dùng và sợi trắng dễ mờ tiết diện khi nén về $224 \times 224$. Khối `MBConv + SE` kết hợp `GeM Pooling` khuếch đại đặc trưng topping và sợi đặc thù, giúp cải thiện **+4,43% đến +4,63%** ở ba lớp khó nhất (`Banh_canh`, `Hu_tieu`, `Bun_cha_ca`).                   |
| 2. Nhóm đặc sản ít mẫu, kết cấu trộn rời rạc      | `mit_tron` (73,68% $\rightarrow$ **79,21%** Val; Test: **82,61%**), `be_thui` (89,16% $\rightarrow$ 88,10% Val; Test: **91,43%**), `banh_bot_loc` (86,96% $\rightarrow$ 79,77% Val; Test: **85,71%**)                                                                                                                  | Cỡ mẫu huấn luyện nhỏ (145–151 ảnh); kết cấu mít trộn, rau răm, đậu phộng và hành phi rất gần với `Nom_hoa_chuoi`. `EfficientNet-B0 + GeM + Balanced Loss` cải thiện vượt bậc trên `mit_tron`, trong khi dao động ngược chiều giữa Val và Test ở `banh_bot_loc` phản ánh phương sai cỡ mẫu nhỏ. |
| 3. Thiên lệch kết cấu cục bộ (Local Texture Bias) | `com_ga_hoi_an` đạt **93,33%** trên tập Val nhưng giảm xuống **75,61%** trên tập Test (45 mẫu)                                                                                                                                                                                                                         | Khi cắt riêng một đĩa cơm gà về $224 \times 224$, mảng màu vàng của cơm nghệ kết hợp màu xanh rau răm dễ bị nhầm sang `Banh_xeo` hoặc `Com_chien_ga` do mất ngữ cảnh toàn bàn. Cơ chế `Semantic Veto` ở kiến trúc lai được thiết kế trực tiếp để chặn dạng lỗi này.                             |

---

## 2.5. Kiến trúc suy luận lai hai giai đoạn (`Smart Conditional Cascade + Semantic Veto`)

Nhằm kết hợp thế mạnh định vị toàn cảnh của mô hình phát hiện đối tượng với năng lực phân loại tinh của mạng CNN mà vẫn kiểm soát chặt chi phí tính toán, hệ thống áp dụng kiến trúc suy luận lai hai giai đoạn **`Smart Conditional Cascade + Semantic Veto`**. Từ kết quả thực nghiệm đối chứng ở Mục 2.4, nhóm đề xuất nâng cấp bộ thẩm định tinh của kiến trúc lai từ phiên bản thử nghiệm `ResNet-50 + CBAM + Balanced Loss` sang cặp mô hình tối ưu mới là **`YOLO11n + EfficientNet-B0 + GeM + Balanced Loss`**. Luồng xử lý suy luận gồm bốn bước nối tiếp:

Bước một là **đề xuất vùng món ăn bằng `YOLO11n`**: ảnh đầu vào được chuẩn hóa chiều hướng `EXIF transpose`, chuyển sang không gian màu RGB và đưa qua `YOLO11n` với ngưỡng đề xuất sơ bộ `conf >= 0,25` cùng ngưỡng khử trùng khung `IoU = 0,45`.

Bước hai là **định tuyến điều kiện (`Smart Conditional Router`)**: các khung bao có kích thước quá nhỏ (`< 32×32` pixel) hoặc đạt độ tin cậy cao (`conf_YOLO >= 0,80`) đồng thời không thuộc tập 23 lớp dễ nhầm lẫn (gồm 8 đặc sản Đà Nẵng và 15 món Việt Nam giao thoa) sẽ đi qua **nhánh nhanh** và giữ nguyên kết quả từ `YOLO11n`, giúp tiết kiệm xấp xỉ 45–55% chi phí tính toán CNN. Các khung bao còn lại được cắt kèm 5% viền ngữ cảnh, chuẩn hóa về kích thước $224 \times 224$ và gom thành **một lô nhỏ duy nhất (Mini-Batch)** đi qua **nhánh thẩm định tinh** (`EfficientNet-B0 + GeM + Balanced Loss`).

Bước ba là **hiệu chuẩn xác suất và phủ quyết ngữ nghĩa (`Semantic Veto`)**: do nhánh CNN được huấn luyện với làm mượt nhãn $\varepsilon = 0,1$ (đỉnh xác suất lớp đúng $\approx 0,9023$), xác suất đầu ra được hiệu chuẩn lại theo công thức $p_{\text{CNN\_cal}} = \min(0.995,\ p_{\text{CNN}} / 0.90)$. Khi hai mô hình đồng thuận nhãn (`cls_YOLO == cls_CNN`), độ tin cậy cuối cùng được tổng hợp bằng $\text{conf}_{\text{final}} = \max(p_{\text{YOLO}},\ 0.45 \cdot p_{\text{YOLO}} + 0.55 \cdot p_{\text{CNN\_cal}})$. Khi xảy ra bất đồng trong nhóm lớp giao thoa, nhánh CNN được quyền sửa nhãn nếu $p_{\text{CNN\_cal}} \ge 0.45$ và $p_{\text{CNN\_cal}} \ge 0.70 \cdot p_{\text{YOLO}}$. Ngược lại, với bất đồng khác miền nhằm ngăn thiên lệch kết cấu cục bộ (như nhầm cơm gà sang bánh xèo), nhãn chỉ bị thay đổi khi $p_{\text{CNN\_cal}} \ge 0.85$ đồng thời $p_{\text{YOLO}} < 0.55$.

Bước bốn là **hậu xử lý hiển thị**: loại bỏ các dự đoán có độ tin cậy dưới ngưỡng hiển thị `0,35`, khử trùng theo từng lớp giữ lại phát hiện tốt nhất, sắp xếp giảm dần theo xác suất và quy đổi tọa độ khung bao sang tỷ lệ phần trăm để hiển thị trực quan trên giao diện web.

[Chèn Hình 7: Sơ đồ kiến trúc suy luận lai hai giai đoạn Smart Conditional Cascade + Semantic Veto (lưu ý cập nhật nhãn nhánh thẩm định tinh sang EfficientNet-B0 + GeM)]

### 2.5.1. Đối sánh các phương án suy luận và đề xuất nâng cấp

Bảng 14 đối sánh chi phí tài nguyên và độ trễ giữa bốn phương án triển khai, bao gồm phương án đơn lẻ, kiến trúc lai phiên bản thử nghiệm dùng `ResNet-50 + CBAM` và kiến trúc lai đề xuất nâng cấp dùng `EfficientNet-B0 + GeM`.

**Bảng 14: Đối sánh các phương án kiến trúc suy luận cho hệ thống nhận diện ẩm thực**

| Phương án suy luận                                                                      | Tổng tham số | Dung lượng ước tính | Chi phí CNN theo số khung $B$    | Độ trễ ước tính trên GPU T4 / CPU                         | Đánh giá                                                                                                                                                                   |
| :-------------------------------------------------------------------------------------- | :----------: | :-----------------: | :------------------------------- | :-------------------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. YOLO11n đơn lẻ                                                                       |    2,61M     |       5,5 MB        | 0 khung                          | T4: ~5,4 ms                                               | Nhanh nhất nhưng độ chính xác phân loại thấp ở `banh_bot_loc` (0,684) và `banh_trang_cuon_thit_heo` (0,720)                                                                |
| 2. Smart Cascade thử nghiệm (`YOLO11n + ResNet-50 + CBAM`)                              |    26,86M    |       ~102 MB       | ~45–55% khung (1 mini-batch)     | T4: ~5,4 ms (nhánh nhanh) / ~10–15 ms (lai); CPU: ~270 ms | Độ chính xác ổn định nhưng tổng quy mô nặng gấp ~4 lần và nhánh CNN chậm hơn (`2,25 ms/ảnh`)                                                                               |
| 3. Full Two-Stage (`YOLO11n + EfficientNet-B0 + GeM` 100%)                              |    6,67M     |      ~21–22 MB      | 100% khung ($B$ khung)           | T4: ~5,4 ms + $B \times 0,58$ ms; CPU: —                  | Tận dụng tối đa độ chính xác CNN nhưng dư thừa tải ở các món dễ và tăng nguy cơ thiên lệch kết cấu cục bộ                                                                  |
| **4. Smart Conditional Cascade nâng cấp (`YOLO11n + EfficientNet-B0 + GeM` – Đề xuất)** |  **6,67M**   |    **~21–22 MB**    | **~45–55% khung (1 mini-batch)** | **T4: ~5,4 ms (nhánh nhanh) / ~7–9 ms (lai); CPU: —**     | **Cân bằng tối ưu: nhẹ hơn bản thử nghiệm cũ ~4 lần, CNN nhanh hơn ~3,9 lần, đạt `Test Macro F1 = 89,58%` & `Test DN8 F1 = 87,62%`, chặn lỗi lật kèo nhờ `Semantic Veto`** |

_Ghi chú: Độ trễ suy luận trên CPU của cặp mô hình nâng cấp `YOLO11n + EfficientNet-B0 + GeM` (ký hiệu `—`) sẽ được đo chuẩn hóa sau khi hoàn tất tích hợp trọng số mới vào dịch vụ suy luận backend._

---

## 2.6. Hạn chế thực nghiệm và hướng phát triển

Mặc dù các kết quả thực nghiệm đối chứng đã chứng minh rõ ưu thế của cặp mô hình đề xuất **`YOLO11n + EfficientNet-B0 + GeM + Balanced Loss`**, nghiên cứu vẫn còn ba hạn chế cần tiếp tục hoàn thiện. Thứ nhất, cỡ mẫu của tập Test cho 8 đặc sản Đà Nẵng còn nhỏ (238 mẫu, nhiều lớp chỉ gồm 18–28 ảnh), dẫn đến phương sai đáng kể giữa tập Validation và tập Test ở một số lớp như `com_ga_hoi_an` (`93,33%` Val so với `75,61%` Test) hay `banh_bot_loc` (`79,77%` Val so với `85,71%` Test); đồng thời cần tiếp tục thu thập thêm ảnh đa dạng góc chụp cho nhóm lớp khó như `mit_tron`, `Banh_canh` và `Hu_tieu`. Thứ hai, các thực nghiệm CNN hiện mới chạy trên một hạt giống ngẫu nhiên cố định (`SEED = 42`), chưa tính độ lệch chuẩn qua nhiều lần lặp độc lập, và hai bản đối chứng `ResNet-50 Baseline` cùng `ResNet-50 + CBAM` chưa đo riêng tốc độ suy luận theo lô. Thứ ba, độ chính xác đầu cuối (end-to-end), tỷ lệ kích hoạt thực tế của nhánh nhanh và độ trễ trên máy chủ CPU cho kiến trúc nâng cấp `YOLO11n + EfficientNet-B0 + GeM` chưa được đo định lượng trên tập ảnh đa món độc lập mà sẽ được thực hiện đồng bộ ngay sau khi hoàn tất tích hợp trọng số mới vào backend.

Trong giai đoạn phát triển tiếp theo, nhóm định hướng mở rộng tập dữ liệu thực địa cho các lớp đặc sản thiểu số, hoàn tất tích hợp và đo chuẩn hóa độ trễ CPU đầu cuối cho cặp `YOLO11n + EfficientNet-B0 + GeM`, đồng thời nghiên cứu xuất mô hình sang định dạng tối ưu **ONNX** kết hợp lượng tử hóa **INT8** nhằm giảm hơn nữa thời gian phản hồi trên môi trường máy chủ không GPU.
