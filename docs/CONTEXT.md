# CHƯƠNG 2: CƠ SỞ LÝ THUYẾT

## 2.1 Phát biểu bài toán và các thách thức đặc thù của dữ liệu ẩm thực

Phân hệ trí tuệ nhân tạo trong đồ án “Hệ thống nhận diện và gợi ý ẩm thực Đà Nẵng” giải quyết bài toán nhận diện đồng thời nhiều món ăn từ một bức ảnh đầu vào (JPEG/PNG/WebP) do du khách chụp trong điều kiện thực tế. Đầu ra của mô-đun là danh sách các món ăn đạt ngưỡng tin cậy tối thiểu, bao gồm tên lớp thuộc tập 43 nhãn (35 món ăn Việt Nam phổ biến và 8 đặc sản Đà Nẵng), xác suất tin cậy, tọa độ khung bao và tỷ lệ hiển thị phục vụ giao diện web. Kết quả này sau đó được chuyển tới dịch vụ bản đồ (OpenStreetMap / Google Maps) để tìm kiếm và gợi ý quán ăn phù hợp.

Khảo sát dữ liệu và thực nghiệm cho thấy bài toán nhận diện ẩm thực Việt Nam – Đà Nẵng tồn tại ba thách thức kỹ thuật cốt lõi quyết định trực tiếp việc lựa chọn và cải tiến thuật toán:

a) **Mất cân bằng dữ liệu nghiêm trọng:** Trong bộ dữ liệu phân loại 43 lớp (Dataset-CNN-43class), lớp nhiều mẫu nhất là Bánh bèo có 1.283 ảnh cắt huấn luyện, trong khi hai đặc sản Đà Nẵng là Bê thui (145 ảnh) và Mít trộn (151 ảnh) chỉ bằng khoảng $1/9$ (tỷ lệ mất cân bằng 8,85:1). Toàn bộ 8 lớp đặc sản Đà Nẵng chỉ chiếm 1.849/24.663 ảnh cắt (7,50% tập huấn luyện). Nếu huấn luyện bằng hàm mất mát chuẩn không có trọng số, gradient từ nhóm lớp đa số sẽ áp đảo và làm suy giảm mạnh độ nhạy của nhóm đặc sản địa phương.

b) **Tương đồng thị giác tinh vi:** Nhiều món ăn Việt Nam có hình thái vật chứa (tô tròn, đĩa trắng) và cấu trúc màu sắc rất gần nhau, tạo ra hiện tượng tương đồng nội lớp/liên lớp mạnh. Tiêu biểu là nhóm món nước sợi trắng (Bánh canh, Hủ tiếu, Phở, Bún bò Huế, Bún chả cá, Cao lầu, Bún riêu), nhóm món cuốn (Bánh tráng cuốn thịt heo và Gỏi cuốn), nhóm cơm nghệ (Cơm gà Hội An và Cơm chiên gà) và nhóm gỏi trộn (Mít trộn và Nộm hoa chuối).

c) **Nhiễu nền và ràng buộc tài nguyên huấn luyện, triển khai:** Ảnh thực tế chứa mặt bàn, chén nước chấm, rau sống hoặc bát đĩa rỗng dễ gây dương tính giả. Đồng thời, mô hình phải thỏa mãn hai ràng buộc kỹ thuật của dự án: thời gian huấn luyện mỗi thử nghiệm trong khoảng 3–5 giờ trên GPU NVIDIA T4 (Google Colab) và tốc độ suy luận đủ nhẹ để triển khai thời gian thực trên máy chủ backend.

## 2.2 Cơ sở lý thuyết và biện luận lựa chọn thuật toán học máy

### 2.2.1 Biện luận lựa chọn thuật toán

Thay vì áp dụng máy móc một kiến trúc phổ biến, nghiên cứu tiến hành phân tích đánh đổi giữa các họ mô hình tiêu biểu cho hai bài toán con: phát hiện đa món ăn và phân loại tinh vùng ảnh món ăn, căn cứ theo độ chính xác, chi phí tính toán, thời gian huấn luyện trên Tesla T4 và khả năng triển khai thực tế.

| Kiến trúc                       | Cơ chế                                  | Tham số / GFLOPs                | Ưu điểm chính                                                                           | Hạn chế                                                                                | Đánh giá           |
| :------------------------------ | :-------------------------------------- | :------------------------------ | :-------------------------------------------------------------------------------------- | :------------------------------------------------------------------------------------- | :----------------- |
| **Faster R-CNN (ResNet50-FPN)** | Hai giai đoạn (Anchor-based)            | \~41,8M / \~180 GFLOPs          | Định vị chính xác, đặc trưng RoI sâu                                                    | Quá nặng, suy luận chậm trên CPU server, thời gian train T4 dài                        | Không chọn         |
| **RT-DETR-L**                   | Transformer End-to-End                  | \~32,0M / \~110 GFLOPs          | Không cần NMS, ngữ cảnh toàn cục tốt                                                    | Đòi hỏi dữ liệu lớn để hội tụ, tiêu thụ VRAM cao trên T4                               | Không chọn         |
| **YOLOv8n**                     | Một giai đoạn (Anchor-Free)             | \~3,2M / 8,7 GFLOPs             | Nhanh, cộng đồng lớn, dễ triển khai                                                     | Chưa có khối chú ý không gian C2PSA và tối ưu C3k2 như YOLO11                          | Tham chiếu         |
| **YOLO11n**                     | **Một giai đoạn (Anchor-Free + C2PSA)** | **2,61M / 6,5 GFLOPs (5,5 MB)** | **Nhẹ hơn YOLOv8n \~19% tham số, tích hợp C3k2 & C2PSA, suy luận \~2,8 ms/ảnh trên T4** | **Đầu phân loại độ phân giải thấp dễ nhầm các món tinh vi (khắc phục bằng nhánh CNN)** | **Lựa chọn chính** |

_Bảng 4 Các kiến trúc Phát hiện đối tượng cho GĐ 1 đề xuất vùng món ăn._

| Kiến trúc CNN / ViT   | Tham số                   | Ưu điểm chính                                                                                                                           | Hạn chế với bài toán 43 lớp ẩm thực                                                         | Đánh giá           |
| :-------------------- | :------------------------ | :-------------------------------------------------------------------------------------------------------------------------------------- | :------------------------------------------------------------------------------------------ | :----------------- |
| **MobileNetV3-Large** | \~5,5M                    | Rất nhẹ, tối ưu cho thiết bị di động                                                                                                    | Sức chứa biểu diễn hạn chế khi phân biệt kết cấu sợi/nước dùng tinh vi                      | Không chọn         |
| **EfficientNet-B0**   | \~5,3M                    | Tỷ lệ độ chính xác/FLOPs tốt nhờ Compound Scaling                                                                                       | Khối MBConv phức tạp hơn khi can thiệp chèn mô-đun chú ý lai và phân tích Ablation          | Không chọn         |
| **ViT-B/16**          | \~86,6M                   | Nắm bắt quan hệ không gian tầm xa tốt                                                                                                   | Thiếu inductive bias cục bộ, dễ overfit trên lớp hiếm (145 ảnh) và nặng khi chạy CPU server | Không chọn         |
| **ResNet-50 + CBAM**  | **24,25M (Base: 23,60M)** | **Trọng số IMAGENET1K_V2 mạnh, cấu trúc phân tầng layer1–4 lý tưởng để chèn CBAM & Ablation Study; suy luận batch 2,25 ms/ảnh trên T4** | **Nặng hơn mạng mobile (khắc phục bằng bộ định tuyến Fast-Path bỏ qua 45–55% khung dễ)**    | **Lựa chọn chính** |

_Bảng 5 Đối sánh các kiến trúc Phân loại ảnh cho Giai đoạn 2 thẩm định._

### 2.2.2 Phân tích chuyên sâu cơ chế bên trong của YOLO11n

YOLO11n (Ultralytics) \[1, 2\] là kiến trúc phát hiện một giai đoạn dạng Backbone–Neck–Head gồm 181 lớp khi huấn luyện (101 lớp sau khi hợp nhất Conv+BatchNorm lúc suy luận), 2,61 triệu tham số và 6,5 GFLOPs (với 43 lớp). Các cơ chế thuật toán cốt lõi quyết định hành vi của YOLO11n trên bài toán nhận diện món ăn gồm:

a) **Cấu trúc Backbone & Neck:** Thay vì chia đôi kênh và đi qua chuỗi Bottleneck như C2f ở YOLOv8, khối C3k2 sử dụng hai lớp tích chập nhân nhỏ hơn linh hoạt theo cấu hình, giúp giảm chi phí tính toán nhưng vẫn duy trì khả năng trích xuất đường biên vật chứa (tô, đĩa). Tiếp sau khối tổng hợp đa tỷ lệ SPPF, YOLO11n bổ sung khối chú ý không gian C2PSA tại tầng đặc trưng 256 kênh, cho phép mô hình nhấn mạnh các vùng món ăn bị che khuất một phần trên bàn tiệc đông món.

b) **Cơ chế Anchor-Free và gán nhãn động Task-Aligned Assigner:** YOLO11n loại bỏ hoàn toàn các hộp neo định nghĩa trước, trực tiếp dự đoán khoảng cách từ tâm điểm lưới tới 4 cạnh khung bao ở 3 tỷ lệ đầu ra. Trong lúc huấn luyện, bộ gán nhãn động Task-Aligned Assigner lựa chọn các điểm dự đoán dương tính dựa trên điểm số căn chỉnh đồng thời giữa độ tin cậy phân loại và độ chồng lấn IoU, khắc phục hiện tượng lệch pha giữa nhánh định vị và nhánh phân loại.

c) **Hàm mất mát đa nhiệm và nguyên nhân hạn chế ở phân loại tinh:** Theo cấu hình huấn luyện thực tế ghi nhận trong log ($\text{box}=7,5$; $\text{cls}=0,5$; $\text{dfl}=1,5$), hàm mất mát tổng hợp của YOLO11n có dạng:

$$
L_{YOLO} = 7,5 \cdot L_{CIoU} + 0,5 \cdot L_{BCE} + 1,5 \cdot L_{DFL}
$$

Trong đó: $L_{CIoU}$ tối ưu độ chồng lấn, khoảng cách tâm và tỷ lệ khung hình của hộp bao \[3\]; $L_{DFL}$ mô hình hóa tọa độ cạnh hộp dưới dạng phân phối rời rạc (16 bin) để tăng độ chính xác ở biên mờ; và $L_{BCE}$ tối ưu xác suất từng lớp. Có thể thấy trọng số định vị lớn hơn rất nhiều so với trọng số phân loại ($\text{cls}=0,5$), đồng thời đầu phân loại phải suy luận trên bản đồ đặc trưng toàn ảnh độ phân giải thấp. Đây là lý do về mặt thuật toán giải thích tại sao YOLO11n định vị đĩa thức ăn rất chuẩn nhưng lại bộc lộ điểm yếu phân loại tinh ở các đặc sản Đà Nẵng tương đồng cao.

### 2.2.3 Phân tích chuyên sâu ResNet-50, Học chuyển giao và Mô-đun chú ý CBAM

Để giải quyết bài toán phân loại tinh trên vùng ảnh đã cắt ($224 \times 224$), nghiên cứu sử dụng ResNet-50 \[4\] với kiến trúc khối phần dư cổ chai: $\text{Conv } 1 \times 1 \rightarrow \text{Conv } 3 \times 3 \rightarrow \text{Conv } 1 \times 1$ và kết nối tắt $y = F(x, \{W_i\}) + x$, cho phép lan truyền gradient thông suốt qua 50 lớp sâu. Mạng được khởi tạo từ trọng số tiền huấn luyện `IMAGENET1K_V2` và tinh chỉnh toàn phần nhằm thích nghi đặc trưng kết cấu sang miền ẩm thực Việt Nam.

Vector đầu ra logits $z$ được chuẩn hóa thành xác suất Softmax:

$$
p_i = \frac{\exp(z_i)}{\sum_{j=1}^{K} \exp(z_j)}
$$

Nhằm nâng cao khả năng tập trung vào các chi tiết nhận diện đặc trưng (topping, sợi bún, màu nước dùng, nước chấm) và triệt tiêu nhiễu viền tô/mặt bàn, nghiên cứu tích hợp Mô-đun chú ý CBAM \[6\] gồm hai nhánh tuần tự trên bản đồ đặc trưng $F \in \mathbb{R}^{C \times H \times W}$:

$$
M_c(F) = \sigma\big(\text{MLP}(\text{AvgPool}(F)) + \text{MLP}(\text{MaxPool}(F))\big), \quad F' = M_c(F) \otimes F
$$

**Chú ý theo không gian:** Gộp trung bình và cực đại dọc theo trục kênh, ghép nối thành bản đồ 2 kênh rồi áp dụng tích chập $7 \times 7$ để xác định “vùng không gian nào cần tập trung”:

$$
M_s(F') = \sigma\big(\text{Conv}_{7 \times 7}([\text{AvgPool}_c(F'); \text{MaxPool}_c(F')])\big), \quad F'' = M_s(F') \otimes F'
$$

Trong thiết kế cải tiến của dự án (`ResNet50_CBAM`), hai khối CBAM được chèn sau `layer3` (1024 kênh, kích thước $14 \times 14$) và `layer4` (2048 kênh, kích thước $7 \times 7$) với kết nối trộn dư nhằm bảo toàn ổn định trọng số tiền huấn luyện ban đầu: $F_{out} = 0,5 \cdot SA(CA(F)) + 0,5 \cdot F$, kết hợp tầng `Dropout(0,3)` trước lớp tuyến tính phân loại. Toàn bộ mô-đun CBAM chỉ bổ sung 655.560 tham số (\~2,78% so với ResNet-50 gốc, nâng tổng tham số lên 24,25 triệu).

### 2.2.4 Hàm mất mát cân bằng lớp kết hợp làm mượt nhãn

Hàm mất mát Cross-Entropy chuẩn mặc định gán trọng số như nhau cho mọi mẫu và ép nhãn mục tiêu về dạng cứng one-hot (0 hoặc 1). Dưới điều kiện mất cân bằng lớp 8,85:1 của tập ẩm thực 43 lớp, hàm mất mát chuẩn gây ra hai hệ quả đã được ghi nhận trong thực nghiệm: (1) mô hình thiên lệch về lớp đa số, làm giảm độ nhạy (Recall) của các đặc sản Đà Nẵng ít mẫu; và (2) mô hình rơi vào trạng thái quá khớp tự tin (over-confidence), đẩy xác suất dự đoán lên gần 99,9% ngay cả khi đoán sai.

Để khắc phục đồng thời cả hai vấn đề, nghiên cứu áp dụng hàm mất mát Class-Balanced Label Smoothing Cross-Entropy:

**Trọng số cân bằng lớp:** Gán trọng số phạt nghịch đảo làm mượt theo căn bậc hai tần suất mẫu của từng lớp $c$, sau đó chuẩn hóa để tổng trọng số bằng số lớp $K = 43$:

$$
w_c = \left(\frac{N_{\max}}{N_c}\right)^\gamma, \quad \gamma = 0,5
$$

$$
w_c' = K \cdot \frac{w_c}{\sum_{j=1}^{K} w_j}
$$

Cấu hình này, lớp nhiều mẫu nhất (Bánh bèo – 1.283 ảnh) nhận trọng số 0,615, trong khi lớp ít mẫu nhất (Bê thui – 145 ảnh) nhận trọng số 1,829 (cao gấp \~2,97 lần), tạo động lực tối ưu mạnh hơn cho các lớp hiếm mà không gây bất ổn định gradient như nghịch đảo tuyến tính ($\gamma = 1,0$).

**Làm mượt nhãn:** Áp dụng hệ số làm mượt $\varepsilon = 0,1$ \[6\], chuyển phân phối nhãn mục tiêu từ one-hot sang $y_i' = (1 - \varepsilon) \cdot y_i + \frac{\varepsilon}{K}$. Với $K = 43$, xác suất mục tiêu của lớp đúng được giới hạn ở mức $1 - 0,1 + 0,1/43 \approx 0,9023$, giúp chuẩn hóa phân phối xác suất Softmax phục vụ bước hợp nhất với YOLO11.

### 2.2.5 Hệ thống chỉ số đánh giá và nguyên tắc đối sánh khoa học

Bản chất đầu ra của bài toán phát hiện đối tượng và bài toán phân loại ảnh là khác nhau, do đó nghiên cứu tuyệt đối không so sánh trực tiếp mAP với Accuracy như hai đại lượng tương đương:

a) **Đối với Object Detection (YOLO11n):** Đánh giá đồng thời chất lượng định vị (dựa trên ngưỡng giao trên hợp IoU) và phân loại thông qua Precision (P), Recall (R), mAP@0.5 (diện tích dưới đường cong PR tại $\text{IoU} = 0,50$) và mAP@0.5:0.95 (trung bình trên 10 ngưỡng IoU từ 0,50 đến 0,95, bước 0,05), kết hợp tốc độ suy luận (ms/ảnh).

b) **Đối với Image Classification (ResNet-50):** Đánh giá bằng Top-1 Accuracy, Top-5 Accuracy, Macro Precision, Macro Recall và đặc biệt là Macro F1-Score trên toàn bộ 43 lớp cùng chỉ số trung bình F1-Score riêng cho nhóm 8 đặc sản Đà Nẵng (`DN8_F1`). Macro F1 được chọn làm tiêu chí chính để lưu trọng số tốt nhất vì nó coi trọng bình đẳng mọi lớp, không bị che khuất bởi các lớp nhiều mẫu.

## 2.3 Quy trình xây dựng và tinh lọc dữ liệu

Chất lượng dữ liệu là yếu tố quyết định hiệu năng của mô hình thị giác máy tính trong bài toán thực tế. Thay vì huấn luyện trực tiếp trên bộ dữ liệu công khai nguyên bản, nghiên cứu đã triển khai một quy trình phân tích, làm sạch, bổ sung đặc sản địa phương và tinh lọc nhãn qua 7 giai đoạn liên tiếp.

> **\[Mô tả Hình 1\]:** Sơ đồ khối _Quy trình xây dựng và tinh lọc dữ liệu đa giai đoạn (Data Pipeline)_ gồm 7 bước:
>
> 1. `VietFood68 (Kaggle gốc)`: 68 lớp | Train: 161.733 ảnh, Val: 6.602, Test: 3.284 (nhiều ảnh ghép).
> 2. `VietFood56 (Làm sạch lần 1)`: lọc ảnh ghép & bỏ 12 lớp -> 56 lớp | Train: 21.999 ảnh sạch, Val: 5.977.
> 3. `da_nang_food_8 (Tự tạo)`: 8 đặc sản ĐN | \~1.700 ảnh (Train: 1.160, Val: 343, Test: 159).
> 4. `VietFood64 (Thử nghiệm gộp lần 1)`: gộp 56 + 8 ĐN -> 64 lớp | Train: 24.319, Val: 6.320 (bộc lộ nhiều lớp nguyên liệu).
> 5. `Dataset-35class (Tinh lọc lần 2)`: từ VietFood56 loại 21 lớp nguyên liệu & trùng ĐN -> 35 lớp món hoàn chỉnh | Train: 15.713, Val: 4.056.
> 6. `Dataset-43class-Danang (Bộ dữ liệu Detection chính thức - YOLO11n)`: gộp 35 VN + 8 ĐN -> 43 lớp | Train: 16.873, Val: 4.399, Test: 2.202 ảnh gốc.
> 7. `Dataset-CNN-43class (Bộ dữ liệu Classification chính thức - ResNet50-CBAM)`: cắt ảnh Ground-Truth + Context Padding 5% + EXIF transpose (Zero Data Leakage), lọc bỏ box <32×32 px (409 box) & tỷ lệ >5.0 (136 box) -> Train: 24.663, Val: 5.772, Test: 2.832 ảnh cắt.

_Hình 1 Quy trình làm sạch dữ liệu từ gốc tới bộ Detection 43 lớp và CNN 43 lớp._

### 2.3.1 Phân tích hiện trạng và làm sạch VietFood68 → VietFood56

Bộ dữ liệu khởi điểm là VietFood68 trên Kaggle với số lượng tệp thực tế gồm 161.733 ảnh huấn luyện (train), 6.602 ảnh kiểm định (valid) và 3.284 ảnh kiểm thử (test). Tuy nhiên, qua phân tích định lượng và kiểm tra trực quan, nghiên cứu phát hiện sự bất đồng nhất nghiêm trọng giữa tập huấn luyện và tập đánh giá:

a) **Nhiễu tăng cường ngoại tuyến và ảnh ghép:** Tập train thực chất đã bị tăng cường ngoại tuyến từ khoảng 30.000 ảnh gốc, tạo ra số lượng lớn ảnh ghép dạng mosaic bị méo, lệch, mờ và chồng lấn. Thống kê tự động cho thấy khoảng 67,5% ảnh train chứa từ 4 loại món trở lên (trong khi tỷ lệ này ở tập valid/test chỉ là 2–3%), và thuật toán dò đường nối nghi ngờ \~68% ảnh train là ảnh ghép.

b) **Lớp tạp và dữ liệu rác:** Cả ba tập dữ liệu đều chứa ảnh rác (ảnh quảng cáo, mã video, ảnh không liên quan) và 12 lớp không phải món ăn Việt Nam hoàn chỉnh hoặc là thành phần trang trí (Rau, Con người, Hamburger, Khoai tây chiên, Bông cải, Ớt chuông, Phô mai, Trứng, Cà chua, Cà rốt, Chanh, Dưa leo).

c) **Nhóm nghiên cứu đã chạy kịch bản phân loại tự động toàn bộ tập train thành 4 nhóm:** 22.109 ảnh đơn sạch, 134.855 ảnh ghép, 1.212 ảnh chưa rõ và 3.557 ảnh nền/nhiễu. Sau khi loại bỏ 12 lớp tạp (xóa nhãn nhưng giữ lại ảnh khi còn chứa món ăn hợp lệ), loại bỏ các ảnh ghép méo/mờ kém chất lượng và dữ liệu rác, bộ dữ liệu VietFood56 (56 lớp) được hình thành với 21.999 ảnh train (trong đó có 660 ảnh background) và 5.977 ảnh valid (299 ảnh background).

### 2.3.2 Xây dựng bộ dữ liệu đặc sản Đà Nẵng và thử nghiệm gộp VietFood64

Do VietFood68 chỉ bao phủ một số ít món miền Trung (như Mì Quảng, Cao lầu, Bánh bèo, Bún chả cá) và thiếu nhiều đặc sản nổi tiếng mà du khách thường tìm kiếm tại Đà Nẵng, nghiên cứu đã tự thu thập và xây dựng bộ dữ liệu chuyên biệt gồm 8 lớp: `banh_bot_loc`, `banh_trang_cuon_thit_heo`, `banh_trang_kep`, `be_thui`, `com_ga_hoi_an`, `kem_bo`, `mit_tron` và `oc_hut`. Bộ dữ liệu gồm khoảng 1.700 ảnh thu thập từ nhiều nguồn công khai, sử dụng AI hỗ trợ vẽ khung bao sơ bộ sau đó kiểm tra và kéo chỉnh thủ công từng bounding box trên nền tảng Roboflow, chia theo tỷ lệ 70% / 21% / 9% (1.160 ảnh train, 343 ảnh valid, 159 ảnh test).

Ở bước tiếp theo, nghiên cứu thử nghiệm gộp trực tiếp VietFood56 với `da_nang_food_8` tạo thành bộ VietFood64. Kết quả huấn luyện trên 64 lớp cho thấy các nhóm món đơn lẻ/nguyên liệu có mAP rất thấp và đặc biệt gây suy giảm độ chính xác của nhóm 8 đặc sản Đà Nẵng do xung đột nhãn.

### 2.3.3 Tinh lọc sâu 56 → 35 lớp và chuẩn hóa bộ 43 lớp chính thức

Dựa trên phân tích kết quả từng lớp của VietFood56 và VietFood64, nghiên cứu quyết định loại bỏ thêm 21 lớp (Banh trang, Bun, Ca, Ca phao, Canh, Cha, Com, Cu kieu, Cua, Dau hu, Dua chua, Mi, Muc, Nam, Oc, Salad, Thit bo, Thit ga, Thit heo, Thit nuong, Tom) để thu gọn phần VietFood về 35 lớp món ăn hoàn chỉnh (Dataset-35class: 15.713 ảnh train, 4.056 ảnh valid). Hai căn cứ khoa học cho bước tinh lọc này gồm:

a) **Loại bỏ nguyên liệu đơn lẻ có độ phân tách thấp:** Các lớp bị loại phần lớn là nguyên liệu đơn lẻ hoặc món ăn kèm quá chung chung, không phục vụ trực tiếp bài toán tìm kiếm quán đặc sản và liên tục nằm ở nhóm mAP thấp nhất trên VietFood56 (ví dụ: Đậu hũ mAP@0.5 chỉ đạt 0,326; Thịt bò 0,434; Salad 0,478; Thịt heo 0,486; Cua 0,488).

b) **Triệt tiêu xung đột ngữ nghĩa với 8 đặc sản Đà Nẵng:** Nhiều lớp cũ trùng lặp trực tiếp về mặt thị giác và ngữ nghĩa với 8 đặc sản Đà Nẵng mới bổ sung, cụ thể lớp `Oc` gây nhầm lẫn trực tiếp với `oc_hut`, lớp `Banh trang` gây xung đột với `banh_trang_kep` và `banh_trang_cuon_thit_heo`, còn lớp `Com` / `Thit ga` giao thoa với `com_ga_hoi_an`.

Khi gộp Dataset-35class với `da_nang_food_8`, bộ dữ liệu chính thức `Dataset-43class-Danang` (43 lớp) được chốt với 16.873 ảnh train, 4.399 ảnh valid và 2.202 ảnh test.

### 2.3.4 Quy trình trích xuất dữ liệu phân loại tinh (Dataset-CNN-43class)

Để huấn luyện mạng phân loại tinh ResNet-50 mà vẫn đảm bảo so sánh công bằng và không gây rò rỉ dữ liệu, bộ dữ liệu `Dataset-CNN-43class` được trích xuất trực tiếp từ các khung ground-truth của `Dataset-43class-Danang` theo quy trình chuẩn hóa chặt chẽ: (1) bảo toàn tuyệt đối tập chia train/valid/test theo ảnh gốc; (2) tự động xoay đúng chiều ảnh EXIF trước khi cắt; (3) mở rộng biên đệm 5% (`CONTEXT_PADDING = 0,05`) về bốn phía để giữ ngữ cảnh vật chứa (chén bánh bèo, ly kem bơ, tô mì); (4) đặt tiền tố thư mục 00 đến 42 để chỉ số lớp của PyTorch `ImageFolder` khớp 100% với `data.yaml` của YOLO; và (5) lọc bỏ các vùng cắt quá nhỏ (< 32×32 px) hoặc tỷ lệ cạnh méo bất thường (> 5,0) nhằm tránh nhiễu nội suy khi phóng đại lên $224 \times 224$.

| Tập dữ liệu   | Số ảnh gốc (YOLO) | Tổng Box gốc | Ảnh cắt hợp lệ (CNN) | Bị loại (< 32 px) | Bị loại (Tỷ lệ > 5,0) |
| :------------ | ----------------: | -----------: | -------------------: | ----------------: | --------------------: |
| **Train**     |            16.873 |       25.034 |               24.663 |               258 |                   113 |
| **Valid**     |             4.399 |        5.909 |                5.772 |               119 |                    18 |
| **Test**      |             2.202 |        2.869 |                2.832 |                32 |                     5 |
| **Tổng cộng** |        **23.474** |   **33.812** |           **33.267** |           **409** |               **136** |

_Bảng 6 Kết quả lọc, trích xuất vùng ảnh món ăn từ 43class-Danang sang CNN-43class_

Trong quá trình huấn luyện CNN, ảnh cắt được lưu đệm ở kích thước $256 \times 256$ và áp dụng tăng cường dữ liệu trực tiếp trên GPU gồm `RandomResizedCrop(224, scale=(0,75; 1,0))`, `RandomHorizontalFlip(p=0,5)`, `ColorJitter(0,15; 0,15; 0,15; 0,05)` và chuẩn hóa theo thống kê ImageNet. Tập Valid và Test chỉ dùng `Resize(256) -> CenterCrop(224)` nhằm đảm bảo đánh giá khách quan.

## 2.4 Quá trình thực nghiệm và cải tiến mô hình

### 2.4.1 Tiến trình nghiên cứu và tinh chỉnh mô hình phát hiện YOLO11n

Toàn bộ 6 mốc thử nghiệm phát hiện đối tượng đều sử dụng kiến trúc YOLO11n, kích thước đầu vào $640 \times 640$, batch size 32, huấn luyện với Mixed Precision (AMP) trên GPU NVIDIA Tesla T4 (Google Colab).

| Phiên bản      | Số lớp | Train / Val        | Epochs & Thời gian   | Precision |    Recall |   mAP@0.5 | mAP@0.5:0.95 |
| :------------- | -----: | :----------------- | :------------------- | --------: | --------: | --------: | -----------: |
| **VietFood68** |     68 | 161.733 / 6.602    | 3 ep (2,25 giờ)      |     0,701 |     0,612 |     0,670 |        0,509 |
| **VietFood56** |     56 | 21.999 / 5.977     | 25 ep (2,27 giờ)     |     0,752 |     0,670 |     0,729 |        0,602 |
| **DaNang_8**   |      8 | 1.160 / 343        | 50 ep (0,27 giờ)     |     0,845 |     0,767 |     0,829 |        0,606 |
| **VietFood64** |     64 | 24.319 / 6.320     | 25 ep (2,56 giờ)     |     0,777 |     0,699 |     0,756 |        0,627 |
| **VietFood35** |     35 | 15.713 / 4.056     | 50 ep (3,50 giờ)     |     0,858 |     0,805 |     0,875 |        0,753 |
| **VietFood43** | **43** | **16.873 / 4.399** | **50 ep (4,11 giờ)** | **0,849** | **0,792** | **0,857** |    **0,718** |

_Bảng 7 Tổng hợp kết quả huấn luyện YOLO11n qua 6 giai đoạn dữ liệu._

> **\[Mô tả Hình 2\]:** Biểu đồ cột nhóm so sánh 4 chỉ số (Precision %, Recall %, mAP@0.5 %, mAP@0.5:0.95 %) của YOLO11n trên tập Validation qua 6 phiên bản dữ liệu (`VietFood68`, `VietFood56`, `DaNang_8`, `VietFood64`, `VietFood35`, `VietFood43`). Phiên bản `VietFood43` (50 ep, 43 lớp) được đóng khung nổi bật là "Mô hình Detection chính thức" với mAP@0.5 = 85,7% và mAP@0.5:0.95 = 71,8%.

_Hình 2 So sánh các chỉ số của YOLO11n qua 6 phiên bản._

Phân tích động học huấn luyện từ log 50 epoch của YOLO11n (43 lớp phiên bản chính thức):

- **Pha khởi động và hội tụ chính (Epoch 1–40):** Với bộ tối ưu MuSGD (`lr0=0,01`, `momentum=0,9`, `warmup_epochs=3,0`) kết hợp lịch trình suy giảm cosine (`cos_lr=True`), mô hình trải qua pha bất ổn nhẹ ở Epoch 3 trước khi hội tụ nhanh và ổn định từ Epoch 8 (0,478) lên Epoch 25 (0,808) và Epoch 40 (0,853).
- **Hiệu ứng tắt tăng cường Mosaic (Epoch 41–50):** Tại Epoch 41, theo cấu hình `close_mosaic=10`, hệ thống tắt hoàn toàn kỹ thuật ghép ảnh Mosaic để mô hình tinh chỉnh trên phân phối ảnh đơn thực tế. Nhật ký huấn luyện ghi nhận bước nhảy giảm hàm mất mát rất rõ rệt ngay tại Epoch 40 → 41: `cls_loss` giảm đột ngột 25,9% (từ 0,8319 xuống 0,6167) và `box_loss` giảm 8,3% (từ 0,5671 xuống 0,5202). Trong 10 epoch cuối (Epoch 41–50), các hàm mất mát tiếp tục giảm mượt mà về `box_loss=0,4681`, `cls_loss=0,4850`, `dfl_loss=1,009` và mô hình đạt đỉnh đánh giá `mAP@0.5 = 0,857`, `mAP@0.5:0.95 = 0,718` mà không xuất hiện dấu hiệu quá khớp.

> **\[Mô tả Hình 3\]:** Lưới 10 biểu đồ đường (`results.png` của Ultralytics) thể hiện động học huấn luyện 50 epoch của YOLO11n (43 lớp): hàng trên gồm `train/box_loss`, `train/cls_loss`, `train/dfl_loss`, `metrics/precision(B)`, `metrics/recall(B)`; hàng dưới gồm `val/box_loss`, `val/cls_loss`, `val/dfl_loss`, `metrics/mAP50(B)`, `metrics/mAP50-95(B)`. Ghi nhận điểm nhảy giảm loss rõ rệt tại Epoch 41 khi tắt Mosaic và đường cong validation hội tụ mượt không quá khớp.

_Hình 3 Biểu đồ động học huấn luyện của mô hình YOLO11n (50 epoch)._

Phân tích tác động của việc tinh lọc nhãn (VietFood64 vs. VietFood43) trên 8 đặc sản Đà Nẵng:

Bảng 5 _(lưu ý trong báo cáo gốc ghi Bảng 5, tương ứng Bảng 8 bên dưới)_ đối chiếu trực tiếp hiệu năng của 8 lớp đặc sản Đà Nẵng giữa mốc gộp 64 lớp (còn 21 lớp nguyên liệu/món phụ) và mốc 43 lớp chính thức. Khi loại bỏ các lớp xung đột ngữ nghĩa, toàn bộ hệ thống tăng +10,1% mAP@0.5 (0,756 → 0,857) và +9,1% mAP@0.5:0.95 (0,627 → 0,718). Riêng trung bình 8 lớp Đà Nẵng tăng +4,05% mAP@0.5 (76,23% → 80,28%) và +3,71% mAP@0.5:0.95 (55,40% → 59,11%), nổi bật nhất là `banh_trang_cuon_thit_heo` (+11,2% mAP@0.5), `banh_trang_kep` (+8,7%) và `oc_hut` (+7,4%). Dù vậy, hai lớp `banh_bot_loc` (Recall 0,608; mAP@0.5 0,684) và `banh_trang_cuon_thit_heo` (Precision 0,696; mAP@0.5 0,720) vẫn còn khoảng cách lớn so với mức trung bình, tạo bằng chứng trực tiếp cho việc phát triển nhánh phân loại tinh ResNet-50.

|     id | Tên lớp đặc sản Đà Nẵng    | Số khung Val | Precision | Recall | mAP@0.5 | mAP@0.5:0.95 |
| -----: | :------------------------- | -----------: | --------: | -----: | ------: | -----------: |
| **35** | `banh_bot_loc`             |           79 |     0,783 |  0,608 |   0,684 |        0,486 |
| **36** | `banh_trang_cuon_thit_heo` |           88 |     0,696 |  0,727 |   0,720 |        0,598 |
| **37** | `banh_trang_kep`           |           55 |     0,693 |  0,818 |   0,810 |        0,609 |
| **38** | `be_thui`                  |           43 |     0,870 |  0,814 |   0,884 |        0,707 |
| **39** | `com_ga_hoi_an`            |           90 |     0,762 |  0,733 |   0,786 |        0,589 |
| **40** | `kem_bo`                   |           58 |     0,905 |  0,793 |   0,873 |        0,680 |
| **41** | `mit_tron`                 |           50 |     0,938 |  0,740 |   0,820 |        0,544 |
| **42** | `oc_hut`                   |           54 |     0,798 |  0,722 |   0,845 |        0,516 |

_Bảng 8 Hiệu năng chi tiết của mô hình YOLO11n trên 8 lớp đặc sản Đà Nẵng._

> **\[Mô tả Hình 4\]:** Ma trận nhầm lẫn chuẩn hóa (`Confusion Matrix Normalized`) kích thước 44×44 (43 lớp món ăn + `background`) của YOLO11n trên tập Validation. Đường chéo chính đậm rõ nét ở phần lớn các lớp; một số nhầm lẫn nhẹ tập trung ở nhóm món nước sợi trắng (`Banh canh`, `Hu tieu`) và tỷ lệ bỏ sót vào `background` ở một vài lớp khó.

_Hình 4 Ma trận nhầm lẫn chuẩn hóa của YOLO11n 43 lớp trên tập Validation._

> **\[Mô tả Hình 5\]:** Biểu đồ 2 khung của YOLO11n (43 lớp) vẽ lại từ `results.csv`: khung trái thể hiện đường cong hàm mất mát (`Box Loss (CIoU)`, `Cls Loss (BCE)`, `DFL Loss`) có đường nét đứt đánh dấu mốc tắt Mosaic tại Epoch 41 (`Cls Loss: -25,9%`); khung phải thể hiện đường cong `Precision (%)`, `Recall (%)`, `mAP@0.5 (%)`, `mAP@0.5:0.95 (%)` trên tập Validation với điểm tốt nhất tại Epoch 47 (`mAP@0.5: 85,7%`, `mAP@50-95: 71,8%`). _(Ghi chú: chú thích gốc trong PDF đặt tên là đường cong F1-Confidence)._

_Hình 5 đường cong F1-Confidence của YOLO11n 43 lớp trên tập Validation._

### 2.4.2 Thực nghiệm cắt bỏ trên mạng phân loại tinh ResNet-50

Để đánh giá công bằng đóng góp của từng thành phần cải tiến, ba phiên bản thực nghiệm (Exp01, Exp02, Exp03) được huấn luyện trên cùng tuyệt đối một bộ dữ liệu (`Dataset-CNN-43class`: 24.663 train / 5.772 valid / 2.832 test), cùng phần cứng, cùng hạt giống ngẫu nhiên (`Seed = 42`), cùng bộ tối ưu AdamW ($\text{lr} = 10^{-4}$, $\text{weight\_decay} = 10^{-2}$), lịch trình `CosineAnnealingLR` ($\text{eta\_min} = 10^{-6}$), batch size 64 (train) / 128 (eval), 25 epochs và AMP.

| Phiên bản CNN                     |    Tham số |  Val Top-1 | Val Macro F1 | Val DN8 F1 | Test Top-1 | Test Macro F1 | Test DN8 F1 |
| :-------------------------------- | ---------: | ---------: | -----------: | ---------: | ---------: | ------------: | ----------: |
| **Exp01: ResNet-50 Baseline**     |     23,60M |     88,84% |       88,58% |     86,38% |     88,74% |        88,12% |      85,29% |
| **Exp02: + CBAM + Dropout(0,3)**  |     24,25M |     88,81% |       88,44% |     85,99% |     87,92% |        87,49% |      84,68% |
| **Exp03: + CBAM + Balanced Loss** | **24,25M** | **88,74%** |   **88,77%** | **88,21%** | **87,64%** |    **87,59%** |  **84,54%** |

_Bảng 9 Kết quả thực nghiệm cắt bỏ giữa 3 phiên bản ResNet-50._

|     id | Lớp đặc sản Đà Nẵng           | Mẫu Val | Exp01 (Base) | Exp02 (+CBAM) | Exp03 (Chọn) | $\Delta$ (Exp03 − Exp01) |
| -----: | :---------------------------- | ------: | -----------: | ------------: | -----------: | -----------------------: |
| **35** | `banh_bot_loc`                |      77 |       83,44% |        82,93% |       86,96% |                   +3,52% |
| **36** | `banh_trang_cuon_thit_heo`    |      88 |       86,67% |        89,02% |       88,37% |                   +1,70% |
| **37** | `banh_trang_kep`              |      55 |       93,46% |        86,21% |       92,04% |                   −1,42% |
| **38** | `be_thui`                     |      43 |       83,78% |        87,06% |       89,16% |                   +5,38% |
| **39** | `com_ga_hoi_an`               |      90 |       86,36% |        90,40% |       90,17% |                   +3,81% |
| **40** | `kem_bo`                      |      58 |       91,89% |        89,52% |       92,59% |                   +0,70% |
| **41** | `mit_tron`                    |      50 |       74,16% |        70,45% |       73,68% |                   −0,48% |
| **42** | `oc_hut`                      |      54 |       91,26% |        92,31% |       92,73% |                   +1,47% |
|  **—** | **Trung bình 8 lớp (DN8_F1)** | **517** |   **86,38%** |    **85,99%** |   **88,21%** |               **+1,83%** |

_Bảng 10 Validation F1-Score trên 8 lớp đặc sản DN qua 3 thực nghiệm ResNet-50._

> **\[Mô tả Hình 6\]:** Biểu đồ cột nhóm so sánh Ablation Study (`Exp01: ResNet-50 Baseline`, `Exp02: + CBAM Attention`, `Exp03: + CBAM + Balanced Loss (Chọn)`) theo Validation F1-Score (%) trên từng lớp trong 8 đặc sản Đà Nẵng (517 mẫu) và cột Trung bình 8 lớp Đà Nẵng (Exp03 đạt đỉnh 88,2%).

_Hình 6. Biểu đồ so sánh Validation F1-Score trên 8 lớp đặc sản Đà Nẵng._

Phân tích khoa học kết quả Ablation Study cho thấy rõ vai trò bổ trợ của từng thành phần:

a) **Thực nghiệm 1 (Exp01 – Baseline):** Đạt đỉnh tại Epoch 23. So với YOLO11n đơn lẻ, việc cắt ảnh phóng đại $224 \times 224$ đã cải thiện mạnh các món dễ nhầm (như `banh_trang_cuon_thit_heo` lên Val Precision 0,8478, Recall 0,8864; `banh_bot_loc` lên Recall 0,8831). Tuy nhiên, từ Epoch 10 trở đi, `Tr_Acc` chạm 99,88% ($Tr_{Loss} = 0,0058$) trong khi `Val_Loss` bật tăng lên 0,51–0,56 (quá khớp tự tin), đồng thời Recall các lớp hiếm vẫn thấp (`mit_tron`: 0,6600; `be_thui`: 0,7209).

b) **Thực nghiệm 2 (Exp02 – ResNet-50 + CBAM):** Đạt đỉnh tại Epoch 22. Việc bổ sung CBAM giúp mạng tập trung tốt hơn vào kết cấu tinh vi, tăng mạnh F1 ở các món có đặc trưng rõ như `com_ga_hoi_an` (+4,04%), `be_thui` (+3,28%) và `banh_trang_cuon_thit_heo` (+2,35%). Tuy nhiên, khi dùng Cross-Entropy chuẩn trên dữ liệu lệch mẫu, tham số chú ý bị tối ưu thiên về lớp đa số, khiến `mit_tron` giảm xuống 70,45% và `banh_trang_kep` giảm xuống 86,21%, kéo `DN8_F1` tổng thể xuống 85,99%.

c) **Thực nghiệm 3 (Exp03 – ResNet-50 + CBAM + Balanced Loss):** Đạt đỉnh tại Epoch 17 với Val Macro F1 đạt 88,77% và Val `DN8_F1` đạt 88,21%. Đặc biệt, các lớp khó hoặc ít mẫu đều tăng mạnh so với Baseline: `be_thui` (+5,38%), `com_ga_hoi_an` (+3,81%), `banh_bot_loc` (+3,52%), `banh_trang_cuon_thit_heo` (+1,70%), `oc_hut` (+1,47%). Nhờ Label Smoothing, `Val_Loss` giảm đơn điệu suốt 24 epoch mà không bị quá khớp tự tin.

d) **Phân tích khách quan sự chênh lệch giữa tập Validation và Test & Cơ sở chọn Exp03:** Trên tập Test (2.832 mẫu tổng, chỉ có 238 mẫu Đà Nẵng), Exp01 nhỉnh hơn nhẹ so với Exp03. Nguyên nhân đến từ hai yếu tố: (i) cỡ mẫu tập Test ở từng lớp Đà Nẵng rất nhỏ, trong khi tập Validation có số mẫu lớn gấp hơn 2,1 lần (517 mẫu ĐN) nên độ ổn định thống kê cao hơn; và (ii) trọng số lớp cao (1,829) tăng mạnh Recall cho lớp hiếm nhưng đánh đổi nhẹ Precision ở một số mẫu nhiễu. Do ưu tiên trọng tâm đặc sản Đà Nẵng và nhu cầu phân phối xác suất được hiệu chuẩn tốt để hợp nhất với YOLO, Exp03 được lựa chọn làm mô hình phân loại tinh chính thức.

> **\[Mô tả Hình 7\]:** Ma trận nhầm lẫn chuẩn hóa theo hàng (43×43 lớp) của `ResNet50-CBAM (Exp03)`. Đường chéo chính rất đậm và sạch; một số điểm nhầm lẫn nhỏ nằm giữa các cặp món tương đồng cao như `Banh_canh`–`Hu_tieu` và `mit_tron`–`Nom_hoa_chuoi`.

_Hình 7 Ma trận nhầm lẫn của mô hình ResNet50_

> **\[Mô tả Hình 8\]:** Biểu đồ 2 khung của `ResNet50-CBAM (Exp03)`: khung trái là Đường cong Hàm mất mát (`Train Loss` và `Validation Loss` giảm mượt suốt 24 epoch, không tăng ngược); khung phải là Đường cong Độ chính xác & F1-Score trên tập Validation (`Val Top-1 Acc`, `Val Macro F1 - 43 lớp`, `Val DN8 F1 - 8 món ĐN`) với điểm tốt nhất tại `Best Epoch 17` (`Macro F1: 88,77%`, `DN8 F1: 88,21%`).

_Hình 8 Đường cong huấn luyện của mô hình ResNet50-CBAM_

### 2.4.3 Phân tích lỗi chuyên sâu theo nhóm lớp

| Nhóm nguyên nhân lỗi                                  | Các lớp điển hình & Chỉ số (Val F1 / Recall)                                                                                                                          | Nguyên nhân thị giác & Cơ chế sai số                                                                                                                                    |
| :---------------------------------------------------- | :-------------------------------------------------------------------------------------------------------------------------------------------------------------------- | :---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **1. Nhóm món nước sợi trắng đồng dạng**              | `Banh_canh` (70,29% / R=63,82%), `Hu_tieu` (76,58% / R=69,11%), `Bun_cha_ca` (82,32%), `Cao_lau` (82,72%), `Bun_rieu` (82,78%), `Bun_bo_Hue` (83,29%), `Pho` (83,39%) | Cùng bố cục tô tròn, nước dùng và sợi trắng; chi tiết phân biệt nằm ở tiết diện sợi nhỏ và topping dễ bị mờ khi nén về $224 \times 224$.                                |
| **2. Nhóm đặc sản ít mẫu, kết cấu trộn rời rạc**      | `mit_tron` (73,68–74,16% / R=66,0%), `banh_bot_loc` (83,44% → 86,96%), `be_thui` (83,78% → 89,16%)                                                                    | Cỡ mẫu huấn luyện thấp (145–151 ảnh); sợi mít trộn kết hợp rau răm, đậu phộng, hành phi rất giống `Nom_hoa_chuoi`.                                                      |
| **3. Thiên lệch kết cấu cục bộ (Local Texture Bias)** | `com_ga_hoi_an` bị CNN cục bộ đoán nhầm sang `Banh_xeo` trong kiểm thử thực tế                                                                                        | Khi cắt riêng 1 đĩa cơm gà và nén về $224 \times 224$, mảng màu vàng lớn (cơm nghệ) + màu xanh (rau răm) giống kết cấu vỏ bánh xèo + rau sống do mất ngữ cảnh toàn bàn. |

_Bảng 11 Phân tích lỗi theo nhóm lớp, nguyên nhân trên bộ dữ liệu 43 món ăn._

## 2.5 Kiến trúc suy luận lai hai giai đoạn

Để phát huy thế mạnh định vị toàn cảnh của YOLO11n đồng thời tận dụng khả năng phân loại tinh của ResNet50-CBAM mà không gây nghẽn độ trễ, hệ thống triển khai kiến trúc **Smart Conditional Cascade**:

> **\[Mô tả Hình 9\]:** Sơ đồ luồng 5 bước của _Kiến trúc suy luận lai hai giai đoạn (Smart Conditional Cascade + Semantic Veto)_:
>
> 1. Tiền xử lý & Đề xuất vùng ứng viên (`YOLO11n - model_yolov11_v1.pt`): EXIF transpose -> RGB | Chạy YOLO11n với `conf >= 0.25`, `IoU = 0.45`.
> 2. Bộ định tuyến điều kiện thông minh (Smart Conditional Router): kiểm tra từng Bounding Box; chia 2 nhánh:
>    - **3A. Nhánh nhanh (Fast-Path):** `box < 32×32 px` HOẶC (`conf_YOLO >= 0.80` VÀ không thuộc 23 lớp dễ nhầm) -> giữ nguyên nhãn & xác suất YOLO11n, tiết kiệm \~45–55% chi phí tính toán CNN.
>    - **3B. Suy luận CNN theo lô (Batched ResNet50-CBAM Exp03):** `conf_YOLO < 0.80` HOẶC thuộc 8 lớp Đà Nẵng / 15 lớp giao thoa -> cắt vùng + 5% padding -> Resize 256 -> CenterCrop 224 -> chuẩn hóa ImageNet -> gom thành 1 Mini-Batch chạy qua `model_resnet50_v1.pth` -> hiệu chuẩn Label Smoothing: $p_{CNN\_cal} = \min(0,995,\; p_{CNN}/0,90)$.
> 3. Hợp nhất quyết định & Phủ quyết ngữ nghĩa (Semantic Veto): đồng thuận cộng hưởng tin cậy; bất đồng trong nhóm giao thoa hoặc khác miền áp ngưỡng chống Texture Bias.
> 4. Hậu xử lý & Phản hồi JSON (`POST /predict`): lọc ngưỡng hiển thị $\ge 0,35$ -> khử trùng lặp theo lớp (`best_per_class`) -> sắp xếp giảm dần -> gán màu HEX & `box_percent`.

_Hình 9 Kiến trúc suy luận Smart Conditional Cascade và Batched ResNet50-CBAM_

a) **Định tuyến điều kiện & Suy luận theo lô:** YOLO11n quét toàn ảnh với ngưỡng đề xuất thấp ($\text{conf} \ge 0,25$, $\text{IoU} = 0,45$) để tối đa độ bao phủ. Bộ định tuyến điều kiện cho đi qua nhánh nhanh `YOLO11(FastPath)` nếu hộp bao < $32 \times 32$ px hoặc $\text{conf\_YOLO} \ge 0,80$ và nhãn không thuộc tập 23 lớp dễ nhầm lẫn (`CONFUSABLE_CLASSES` gồm 8 đặc sản Đà Nẵng ID 35–42 và 15 món Việt Nam giao thoa). Các khung còn lại được cắt kèm đệm 5%, chuẩn hóa về $224 \times 224$.

b) **Hiệu chuẩn xác suất & Phủ quyết ngữ nghĩa:** Xác suất của Exp03 được hiệu chuẩn theo hệ số làm mượt nhãn: $p_{CNN\_cal} = \min\left(0,995;\; \frac{p_{CNN}}{0,90}\right)$. Khi hai mô hình đồng thuận ($cls_{YOLO} == cls_{CNN}$), độ tin cậy cộng hưởng theo $conf_{final} = \max(p_{YOLO},\; 0,45 \cdot p_{YOLO} + 0,55 \cdot p_{CNN\_cal})$. Khi bất đồng, cơ chế Semantic Veto triệt tiêu lỗi Texture Bias (chặn CNN lật kèo sai Cơm gà → Bánh xèo): nếu cả hai nhãn cùng nằm trong nhóm giao thoa, CNN được sửa nhãn khi $p_{CNN\_cal} \ge 0,45$ và $\ge 0,70 \cdot p_{YOLO}$; nếu đổi sang miền khác (cross-domain), hệ thống áp ngưỡng cực gắt $p_{CNN\_cal} \ge 0,85$ đồng thời $p_{YOLO} < 0,55$. Cuối cùng, hệ thống lọc ngưỡng hiển thị $\ge 0,35$, khử trùng theo lớp (`best_per_class`) và trả về JSON kèm mã màu HEX.

### 2.5.1 Đánh giá độ phức tạp tính toán và đánh đổi tốc độ, độ chính xác

Bảng 9 _(lưu ý trong báo cáo gốc ghi Bảng 9, tương ứng Bảng 12 bên dưới)_ so sánh định lượng ba phương án triển khai suy luận trên cùng cặp trọng số đã huấn luyện, làm rõ giá trị tối ưu của kiến trúc Smart Conditional Cascade.

| Phương án suy luận                         | Tổng tham số                | Dung lượng trọng số | Chi phí CNN theo số khung B               | Độ trễ ước tính trên GPU T4                                                   | Đánh giá Tốc độ – Độ chính xác                                                                       |
| :----------------------------------------- | :-------------------------- | :------------------ | :---------------------------------------- | :---------------------------------------------------------------------------- | :--------------------------------------------------------------------------------------------------- |
| **1. YOLO11n đơn lẻ (One-Stage)**          | 2,61M                       | 5,5 MB              | 0 khung (Không dùng CNN)                  | \~5,4 ms (0,2 pre + 2,8 infer + 2,4 post)                                     | Nhanh nhất, nhưng mAP thấp ở `banh_bot_loc` (0,684) và `banh_trang_cuon` (0,720).                    |
| **2. Full Two-Stage (Chạy CNN 100%)**      | 26,86M (2,61M + 24,25M)     | \~102 MB            | 100% khung (B khung)                      | \~5,4 ms + B × 2,25 ms (+ crop/resize)                                        | Phân loại tinh tốt nhưng dư thừa tính toán với món dễ, tăng rủi ro Texture Bias.                     |
| **3. Smart Conditional Cascade (Đề xuất)** | **26,86M (2,61M + 24,25M)** | **\~102 MB**        | **Chỉ \~45–55% khung (gom 1 mini-batch)** | **Nhánh nhanh: \~5,4 ms; Nhánh lai: \~10–15 ms (T4) / \~270 ms (CPU cục bộ)** | **Cân bằng tối ưu: giảm \~45–55% tải CNN, bảo toàn 8 món ĐN và chặn lật kèo sai nhờ Semantic Veto.** |

_Bảng 12 Đánh giá độ phức tạp tính toán giữa 3 phương án suy luận._

## 2.6 Hạn chế thực nghiệm và hướng phát triển

Đánh giá trung thực theo chuẩn nghiên cứu khoa học, hệ thống hiện còn ba hạn chế cần tiếp tục khắc phục: (1) cỡ mẫu tập Test của 8 lớp đặc sản Đà Nẵng còn nhỏ nên chỉ số F1 trên tập Test có biên độ dao động cao, đặc biệt cần bổ sung thêm dữ liệu đa dạng góc chụp cho `mit_tron` và `Banh_canh`; (2) do giới hạn thời gian GPU trên Colab, mỗi thực nghiệm CNN mới chạy trên một hạt giống ngẫu nhiên (`Seed = 42`), chưa tính độ lệch chuẩn qua nhiều lần lặp độc lập; và (3) cần tiến hành đo đạc định lượng độ chính xác end-to-end (F1/mAP tổng hợp) và tỷ lệ kích hoạt Fast-Path thực tế của toàn bộ pipeline lai trên một tập ảnh đa món độc lập ngoài tập huấn luyện.

Hướng phát triển tiếp theo bao gồm: thu thập mở rộng mẫu thực địa cho các lớp thiểu số, nghiên cứu chưng cất tri thức từ ResNet50-CBAM sang kiến trúc nhẹ hơn và xuất định dạng ONNX/INT8 nhằm giảm sâu hơn nữa thời gian phản hồi trên máy chủ chỉ dùng CPU.
