import { test, expect } from '@playwright/test';

test('guards redirect guests and show not found', async ({ page }) => {
  await page.goto('/itinerary');
  await expect(page).toHaveURL(/\/login/);
  await page.goto('/admin');
  await expect(page).toHaveURL(/\/login/);
  await page.goto('/unknown-page');
  await expect(page.getByRole('heading', { name: 'Không tìm thấy trang' })).toBeVisible();
});

test('USER admin guard shows forbidden', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Email').fill('demo1@example.com');
  await page.getByLabel('Mật khẩu').fill('demo-password-123');
  await page.getByRole('button', { name: 'Đăng nhập' }).click();
  await expect(page).not.toHaveURL(/\/login/);
  await page.goto('/admin');
  await expect(page.getByRole('heading', { name: 'Bạn chưa có quyền truy cập' })).toBeVisible();
});

test('image search sends multipart file to AI prediction and resolves detected dishes', async ({ page }) => {
  let predictionRequests = 0;
  let hasFileField = false;
  await page.route('**/predict', async (route) => {
    predictionRequests += 1;
    const request = route.request();
    hasFileField = request.headers()['content-type']?.startsWith('multipart/form-data') === true
      && request.postData()?.includes('name="file"') === true;
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        ok: true,
        data: {
          success: true,
          require_retake: false,
          message: 'Nhận diện thành công 2 món ăn.',
          image_size: { width: 1, height: 1 },
          inference_time_ms: 10,
          cnn_triggered_boxes: 0,
          total_dishes: 2,
          dishes: [
            { order: 1, class_id: 1, class_name: 'mi-quang', confidence: 91.4, color: '#FF3B30', source_model: 'test', bbox: [0, 0, 1, 1], box_percent: { left: 0, top: 0, width: 100, height: 100 } },
            { order: 2, class_id: 2, class_name: 'banh-xeo', confidence: 84.2, color: '#34C759', source_model: 'test', bbox: [0, 0, 1, 1], box_percent: { left: 0, top: 0, width: 100, height: 100 } },
          ],
        },
      }),
    });
  });
  await page.goto('/search');
  const png = Buffer.from(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=',
    'base64'
  );
  await page.getByLabel('Chọn hoặc chụp ảnh món ăn').setInputFiles({
    name: 'food.png',
    mimeType: 'image/png',
    buffer: png,
  });
  await page.getByRole('button', { name: /Tìm món ăn/ }).click();
  await expect(page.getByText('Nhận diện thành công 2 món ăn.')).toBeVisible();
  await expect(page.locator('.detected-chip')).toHaveCount(2);
  expect(predictionRequests).toBe(1);
  expect(hasFileField).toBe(true);
  await page.locator('.detected-chip').nth(1).click();
  await expect(page.getByRole('heading', { name: 'Bánh xèo' })).toBeVisible();
  expect(predictionRequests).toBe(1);
});

test('itinerary login and cache generate', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Email').fill('demo1@example.com');
  await page.getByLabel('Mật khẩu').fill('demo-password-123');
  await page.getByRole('button', { name: 'Đăng nhập' }).click();
  await expect(page).not.toHaveURL(/\/login/);
  await page.goto('/itinerary');
  const itineraryDetailLookups: string[] = [];
  page.on('request', (request) => {
    const url = new URL(request.url());
    if (request.method() === 'GET' && /\/(restaurants|foods)\/\d+$/.test(url.pathname)) {
      itineraryDetailLookups.push(request.url());
    }
  });
  const firstResponsePromise = page.waitForResponse((response) =>
    response.url().endsWith('/itinerary/generate') && response.request().method() === 'POST'
  );
  await page.locator('.itinerary-intro').getByRole('button', { name: /Tạo lộ trình hôm nay/ }).click();
  const firstItinerary = (await firstResponsePromise).json();
  await expect(page.locator('.stop-card')).toHaveCount(4);
  await expect(page.locator('.itinerary-map .food-map-marker')).toHaveCount(4);
  expect(itineraryDetailLookups).toHaveLength(0);
  await expect(page.getByText('Gợi ý theo đánh giá').first()).toBeVisible();
  const firstId = (await firstItinerary).data.id;

  const regenerateResponsePromise = page.waitForResponse((response) =>
    response.url().endsWith('/itinerary/generate') && response.request().method() === 'POST'
  );
  await page.getByRole('button', { name: '↻ Tạo lại' }).click();
  const regenerated = await (await regenerateResponsePromise).json();
  expect(regenerated.data.id).not.toBe(firstId);
  await expect(page.getByRole('status')).toHaveText('Đã tạo lộ trình mới theo đánh giá.');
});
