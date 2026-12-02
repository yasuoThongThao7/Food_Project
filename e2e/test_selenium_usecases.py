r"""
Bộ kiểm thử Selenium cho 10 Use Case (UC-01 -> UC-10) của Đà Nẵng Food Guide.

Chạy kiểm thử:
1. Đảm bảo Backend (http://localhost:8000) và Frontend (http://localhost:5173) đang chạy.
2. Cài đặt selenium (nếu chưa có):
   .\Backend\server\.venv\Scripts\pip.exe install selenium
3. Chạy file test:
   .\Backend\server\.venv\Scripts\python.exe e2e\test_selenium_usecases.py
   hoặc:
   .\Backend\server\.venv\Scripts\pytest.exe e2e\test_selenium_usecases.py -v
"""

import base64
import json
import os
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

BASE_URL = os.getenv("E2E_BASE_URL", "http://localhost:5173").rstrip("/")
API_URL = os.getenv("E2E_API_URL", "http://localhost:8000").rstrip("/")
PREDICT_URL = os.getenv("PREDICT_URL", "http://localhost:8001/predict")

DEMO_USER_EMAIL = os.getenv("DEMO_USER_EMAIL", "demo1@example.com")
DEMO_USER_PASSWORD = os.getenv("DEMO_USER_PASSWORD", "demo-password-123")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@example.com")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "change-me-now")

# Ảnh PNG 1x1 hợp lệ dùng để test upload nhận diện món ăn
TINY_PNG_BASE64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


class FoodGuideSeleniumTests(unittest.TestCase):
    driver: webdriver.Chrome
    wait: WebDriverWait
    temp_image_path: str

    @classmethod
    def setUpClass(cls) -> None:
        options = Options()
        if os.getenv("HEADLESS", "false").lower() == "true":
            options.add_argument("--headless=new")
        options.add_argument("--window-size=1400,900")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")

        cls.driver = webdriver.Chrome(options=options)
        cls.wait = WebDriverWait(cls.driver, 15)

        tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        tmp.write(base64.b64decode(TINY_PNG_BASE64))
        tmp.close()
        cls.temp_image_path = tmp.name

    @classmethod
    def tearDownClass(cls) -> None:
        if getattr(cls, "driver", None):
            cls.driver.quit()
        if getattr(cls, "temp_image_path", None) and os.path.exists(cls.temp_image_path):
            os.remove(cls.temp_image_path)

    # ---------- Helpers ----------

    def open(self, path: str) -> None:
        self.driver.get(f"{BASE_URL}{path}")

    def logout_if_needed(self) -> None:
        self.open("/")
        self.driver.execute_script("localStorage.removeItem('dnfg_token');")
        self.driver.refresh()
        self.wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "header.topbar")))

    def login_as(self, email: str, password: str) -> None:
        self.logout_if_needed()
        self.open("/login")
        email_input = self.wait.until(EC.visibility_of_element_located((By.NAME, "email")))
        email_input.clear()
        email_input.send_keys(email)

        pw_input = self.driver.find_element(By.NAME, "password")
        pw_input.clear()
        pw_input.send_keys(password)

        self.driver.find_element(By.CSS_SELECTOR, "button[type='submit'], form button.primary").click()
        self.wait.until(lambda d: "/login" not in d.current_url)

    def upload_food_image_and_search(self) -> None:
        self.open("/search")
        file_input = self.wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='file']"))
        )
        file_input.send_keys(self.temp_image_path)

        search_btn = self.wait.until(
            EC.element_to_be_clickable(
                (By.XPATH, "//button[contains(normalize-space(), 'Tìm món ăn')]")
            )
        )
        search_btn.click()

        self.wait.until(
            EC.visibility_of_element_located(
                (By.XPATH, "//h2[contains(normalize-space(), 'Đây có thể là món gì?')]")
            )
        )

    # ---------- Test Cases theo bảng Use Case ----------

    def test_uc01_browse_and_search_foods(self) -> None:
        """UC-01: Duyệt/tìm món ăn (Khách, USER)"""
        self.logout_if_needed()
        self.open("/foods")

        cards = self.wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, ".food-card")))
        self.assertGreater(len(cards), 0, "Danh sách món ăn phải hiển thị ít nhất 1 món")

        # Lọc theo từ khóa tìm kiếm
        search_input = self.driver.find_element(By.CSS_SELECTOR, "input[type='search']")
        search_input.clear()
        search_input.send_keys("Mì Quảng")

        self.wait.until(
            lambda d: any("Mì Quảng" in el.text for el in d.find_elements(By.CSS_SELECTOR, ".food-card"))
        )

        # Xem chi tiết món ăn
        first_food_link = self.driver.find_element(By.CSS_SELECTOR, ".food-card a")
        first_food_link.click()

        self.wait.until(EC.url_matches(r".*/foods/\d+$"))
        heading = self.wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, ".detail-hero h1")))
        self.assertIn("Mì Quảng", heading.text)

    def test_uc02_search_restaurants_detail_and_map(self) -> None:
        """UC-02: Tìm nhà hàng, xem chi tiết và bản đồ (Khách, USER)"""
        self.logout_if_needed()
        self.open("/restaurants")

        self.wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, ".restaurant-card")))

        # Lọc theo quận Hải Châu
        district_select = Select(
            self.driver.find_element(By.CSS_SELECTOR, "select[aria-label='Lọc theo quận']")
        )
        district_select.select_by_visible_text("Hải Châu")

        self.wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, ".restaurant-card")))

        # Mở trang chi tiết nhà hàng đầu tiên
        self.driver.find_element(By.CSS_SELECTOR, ".restaurant-card a").click()
        self.wait.until(EC.url_matches(r".*/restaurants/\d+$"))

        title = self.wait.until(
            EC.visibility_of_element_located((By.CSS_SELECTOR, ".restaurant-detail-hero h1"))
        )
        self.assertTrue(title.text.strip(), "Tên nhà hàng phải hiển thị")

        # Kiểm tra bản đồ Leaflet và marker
        map_container = self.wait.until(
            EC.visibility_of_element_located((By.CSS_SELECTOR, ".leaflet-container"))
        )
        self.assertTrue(map_container.is_displayed())
        markers = self.driver.find_elements(By.CSS_SELECTOR, ".food-map-marker")
        self.assertGreaterEqual(len(markers), 1, "Bản đồ phải có marker vị trí quán")

    def test_uc03_recognize_food_from_image_search_image(self) -> None:
        """UC-03: Nhận diện món từ ảnh qua /search/image (Khách, USER, AI tìm món)"""
        self.logout_if_needed()
        self.upload_food_image_and_search()

        chips = self.wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, ".detected-chip")))
        self.assertGreaterEqual(len(chips), 1, "Phải có ít nhất 1 món được nhận diện")

        # Click chip thứ 2 (nếu có) để xem danh sách quán bán món đó
        if len(chips) > 1:
            chips[1].click()

        selling_heading = self.wait.until(
            EC.visibility_of_element_located(
                (By.XPATH, "//h2[contains(normalize-space(), 'Quán bán')]")
            )
        )
        self.assertTrue(selling_heading.is_displayed())

    def test_uc04_register_login_and_view_account(self) -> None:
        """UC-04: Đăng ký, đăng nhập, xem tài khoản (Khách, USER)"""
        self.logout_if_needed()
        unique_email = f"selenium_{int(time.time())}@example.com"
        password = "selenium-password-123"

        # 1. Đăng ký tài khoản mới
        self.open("/register")
        self.wait.until(EC.visibility_of_element_located((By.NAME, "name"))).send_keys("Selenium Tester")
        self.driver.find_element(By.NAME, "email").send_keys(unique_email)
        self.driver.find_element(By.NAME, "password").send_keys(password)
        self.driver.find_element(By.XPATH, "//button[contains(normalize-space(), 'Tạo tài khoản')]").click()

        self.wait.until(lambda d: "/register" not in d.current_url)
        token = self.driver.execute_script("return localStorage.getItem('dnfg_token');")
        self.assertTrue(token, "Token phải được lưu sau khi đăng ký")

        # 2. Đăng xuất
        self.driver.find_element(By.CSS_SELECTOR, "button.nav-logout").click()
        self.wait.until(EC.url_matches(r".*/login$"))

        # 3. Đăng nhập lại và kiểm tra truy cập trang tài khoản (/favorites)
        self.login_as(unique_email, password)
        self.open("/favorites")
        heading = self.wait.until(
            EC.visibility_of_element_located((By.XPATH, "//h1[contains(normalize-space(), 'Món ngon đã lưu')]"))
        )
        self.assertTrue(heading.is_displayed())

    def test_uc05_manage_favorites_and_search_history(self) -> None:
        """UC-05: Quản lý yêu thích và lịch sử tìm kiếm (USER)"""
        self.login_as(DEMO_USER_EMAIL, DEMO_USER_PASSWORD)

        # Lưu món ăn vào yêu thích
        self.open("/foods/1")
        fav_btn = self.wait.until(
            EC.element_to_be_clickable(
                (By.XPATH, "//section[contains(@class,'detail-hero')]//button")
            )
        )
        if "Thêm yêu thích" in fav_btn.text:
            fav_btn.click()
            self.wait.until(lambda d: "Đã yêu thích" in fav_btn.text)

        # Tìm kiếm ảnh để tạo lịch sử tìm kiếm cho USER
        self.upload_food_image_and_search()

        # Kiểm tra trang Yêu thích & Lịch sử tìm kiếm
        self.open("/favorites")
        self.wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, ".favorite-card")))

        # Chuyển sang tab Lịch sử tìm kiếm
        history_tab = self.driver.find_element(
            By.XPATH, "//button[contains(normalize-space(), 'Lịch sử tìm kiếm')]"
        )
        history_tab.click()

        history_rows = self.wait.until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, ".history-row"))
        )
        self.assertGreaterEqual(len(history_rows), 1, "Phải có lịch sử tìm kiếm sau khi tìm món bằng ảnh")

        # Xóa lịch sử tìm kiếm
        clear_btn = self.driver.find_element(By.XPATH, "//button[contains(normalize-space(), 'Xóa lịch sử')]")
        clear_btn.click()
        self.wait.until(lambda d: len(d.find_elements(By.CSS_SELECTOR, ".history-row")) == 0)

    def test_uc06_review_restaurant(self) -> None:
        """UC-06: Đánh giá nhà hàng (USER)"""
        self.login_as(DEMO_USER_EMAIL, DEMO_USER_PASSWORD)
        self.open("/restaurants/1")

        review_text = f"Đồ ăn rất ngon, phục vụ nhiệt tình! ({int(time.time())})"
        star_5 = self.wait.until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, "button[aria-label='5 sao']"))
        )
        star_5.click()

        comment_box = self.driver.find_element(By.CSS_SELECTOR, "form.review-form textarea")
        comment_box.clear()
        comment_box.send_keys(review_text)

        submit_btn = self.driver.find_element(
            By.XPATH, "//form[contains(@class,'review-form')]//button[contains(normalize-space(), 'Gửi đánh giá')]"
        )
        submit_btn.click()

        self.wait.until(
            lambda d: any(
                review_text in item.text
                for item in d.find_elements(By.CSS_SELECTOR, ".reviews-list .review-item")
            )
        )

    def test_uc07_create_and_view_itinerary(self) -> None:
        """UC-07: Tạo/xem lịch trình ăn uống (USER, AI lịch trình)"""
        self.login_as(DEMO_USER_EMAIL, DEMO_USER_PASSWORD)
        self.open("/itinerary")

        # Nhấn nút Tạo lộ trình hôm nay hoặc Tạo lại
        generate_btn = self.wait.until(
            EC.element_to_be_clickable(
                (
                    By.XPATH,
                    "//button[contains(normalize-space(), 'Tạo lộ trình hôm nay') or contains(normalize-space(), 'Tạo lại')]",
                )
            )
        )
        generate_btn.click()

        stops = self.wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, ".stop-card")))
        self.assertEqual(len(stops), 4, "Lộ trình ăn uống 1 ngày phải gồm 4 chặng (Sáng, Trưa, Chiều, Tối)")

        map_markers = self.wait.until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, ".itinerary-map .food-map-marker"))
        )
        self.assertEqual(len(map_markers), 4, "Bản đồ lộ trình phải hiển thị đủ 4 điểm dừng")

    def test_uc08_read_articles(self) -> None:
        """UC-08: Đọc cẩm nang (Khách, USER)"""
        self.logout_if_needed()
        self.open("/articles")

        articles = self.wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, ".article-card")))
        self.assertGreater(len(articles), 0, "Phải có ít nhất 1 bài viết cẩm nang")

        articles[0].click()
        self.wait.until(EC.url_matches(r".*/articles/.+"))

        article_title = self.wait.until(
            EC.visibility_of_element_located((By.CSS_SELECTOR, "article.article-detail h1"))
        )
        body = self.driver.find_element(By.CSS_SELECTOR, ".markdown-body")
        self.assertTrue(article_title.text.strip())
        self.assertTrue(body.text.strip())

    def test_uc09_admin_manage_users_and_content(self) -> None:
        """UC-09: Quản lý người dùng và nội dung (ADMIN, Nominatim)"""
        self.login_as(ADMIN_EMAIL, ADMIN_PASSWORD)
        self.open("/admin")

        self.wait.until(
            EC.visibility_of_element_located(
                (By.XPATH, "//h1[contains(normalize-space(), 'Quản lý nội dung')]")
            )
        )

        # Kiểm tra tab Tổng quan
        stats = self.wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, ".stat-card")))
        self.assertGreaterEqual(len(stats), 4)

        # Kiểm tra tab Người dùng
        self.driver.find_element(By.XPATH, "//button[@role='tab' and contains(normalize-space(), 'Người dùng')]").click()
        self.wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".admin-section table tbody tr")))

        # Kiểm tra tab Nhà hàng & modal Thêm nhà hàng (hỗ trợ để trống tọa độ cho Nominatim)
        self.driver.find_element(By.XPATH, "//button[@role='tab' and contains(normalize-space(), 'Nhà hàng')]").click()
        add_btn = self.wait.until(
            EC.element_to_be_clickable((By.XPATH, "//button[contains(normalize-space(), 'Thêm nhà hàng')]"))
        )
        add_btn.click()
        self.wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, "section.modal form.editor-form")))
        nominatim_hint = self.driver.find_element(By.CSS_SELECTOR, "p.helper-text")
        self.assertIn("tự định vị", nominatim_hint.text)
        self.driver.find_element(By.CSS_SELECTOR, "button.modal-close").click()

        # Kiểm tra tab Món ăn & Bài viết
        self.driver.find_element(By.XPATH, "//button[@role='tab' and contains(normalize-space(), 'Món ăn')]").click()
        self.wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".admin-section table tbody tr")))

        self.driver.find_element(By.XPATH, "//button[@role='tab' and contains(normalize-space(), 'Bài viết')]").click()
        self.wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".admin-section table")))

    def test_uc10_local_model_predict_endpoint(self) -> None:
        """UC-10: Nhận diện bằng model cục bộ /predict (Khách, USER)"""
        # Kiểm tra luồng gọi qua giao diện web khi dùng tính năng nhận diện
        self.logout_if_needed()
        self.upload_food_image_and_search()

        # Kiểm tra trực tiếp endpoint /predict của model AI cục bộ (nếu service AI cục bộ đang bật)
        boundary = "----SeleniumBoundary7MA4YWxkTrZu0gW"
        png_bytes = base64.b64decode(TINY_PNG_BASE64)
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="image"; filename="food.png"\r\n'
            f"Content-Type: image/png\r\n\r\n"
        ).encode("utf-8") + png_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")

        req = urllib.request.Request(
            PREDICT_URL,
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                payload = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(
                    "predictions" in payload or "detections" in payload,
                    "Response từ /predict phải chứa predictions hoặc detections",
                )
        except urllib.error.URLError:
            self.skipTest(
                f"Service model cục bộ tại {PREDICT_URL} hiện chưa chạy (hệ thống đang dùng chế độ MOCK_AI=true)."
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
