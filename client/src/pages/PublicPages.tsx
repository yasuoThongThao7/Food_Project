import { useEffect, useMemo, useRef, useState, type DragEvent, type FormEvent } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import ReactMarkdown from 'react-markdown';
import rehypeSanitize from 'rehype-sanitize';
import {
  getArticles, getArticle, getFavorites, getFood, getFoods, getRestaurant, getRestaurants,
  getReviews, removeFavorite, addFavorite, saveReview, searchImage, getSearchHistory, clearSearchHistory
} from '../api/endpoints';
import { ApiError } from '../api/http';
import { queryKeys } from '../api/queryKeys';
import type { Food, Restaurant } from '../api/types';
import {
  DataState, FoodCard, MapPanel, PageHeading, Pagination,
  RestaurantCard, SearchBox, StarRating
} from '../components/Shared';
import { categoryLabel } from '../components/helpers';

const categories = [
  ['noodle', 'Món nước'], ['seafood', 'Hải sản'], ['snack', 'Ăn vặt'],
  ['dessert', 'Tráng miệng'], ['drink', 'Đồ uống'], ['other', 'Đặc sản']
];

const homeCollections = [
  {
    title: 'Món nước chuẩn vị',
    count: 'Mì Quảng, Bún chả cá',
    to: '/foods?category=noodle',
    img: 'https://images.unsplash.com/photo-1582878826629-29b7ad1cdc43?auto=format&fit=crop&w=800&q=80',
  },
  {
    title: 'Hải sản tươi sống',
    count: 'Ven biển Sơn Trà & Mỹ Khê',
    to: '/foods?category=seafood',
    img: 'https://images.unsplash.com/photo-1559737558-2f5a35f4523b?auto=format&fit=crop&w=800&q=80',
  },
  {
    title: 'Ăn vặt đường phố',
    count: 'Bánh tráng, ốc hút, nem lụi',
    to: '/foods?category=snack',
    img: 'https://images.unsplash.com/photo-1504674900247-0877df9cc836?auto=format&fit=crop&w=800&q=80',
  },
  {
    title: 'Chè & tráng miệng',
    count: 'Chè sầu, kem bơ mát lạnh',
    to: '/foods?category=dessert',
    img: 'https://images.unsplash.com/photo-1563805042-7684c019e1cb?auto=format&fit=crop&w=800&q=80',
  },
  {
    title: 'Cà phê & đồ uống',
    count: 'Cà phê muối, nước mía',
    to: '/foods?category=drink',
    img: 'https://images.unsplash.com/photo-1495474472287-4d71bcdd2085?auto=format&fit=crop&w=800&q=80',
  },
  {
    title: 'Quán đánh giá cao nhất',
    count: 'Được thực khách yêu thích',
    to: '/restaurants?sort=rating',
    img: 'https://images.unsplash.com/photo-1555939594-58d7cb561ad1?auto=format&fit=crop&w=800&q=80',
  },
];

const itineraryPreviewStops = [
  { slot: 'Sáng • 07:30', title: 'Bún chả cá gần cầu Rồng', note: 'Khởi đầu nhẹ nhàng', dot: '#2B8A7E' },
  { slot: 'Trưa • 12:00', title: 'Mì Quảng gà ta Hải Châu', note: 'Đậm đà chuẩn vị', dot: '#2B8A7E' },
  { slot: 'Xế • 15:30', title: 'Chè sầu & ăn vặt chiều', note: 'Giải nhiệt buổi chiều', dot: '#2B8A7E' },
  { slot: 'Tối • 18:30', title: 'Hải sản bên biển Mỹ Khê', note: 'Lộng gió biển đêm', dot: '#E85D44' },
];

export function HomePage() {
  const navigate = useNavigate();
  const [heroQuery, setHeroQuery] = useState('');
  const foods = useQuery({ queryKey: queryKeys.foods({ page: 1, limit: 6 }), queryFn: () => getFoods({ page: 1, limit: 6 }) });
  const restaurants = useQuery({ queryKey: queryKeys.restaurants({ sort: 'rating', page: 1, limit: 4 }), queryFn: () => getRestaurants({ sort: 'rating', page: 1, limit: 4 }) });
  const articles = useQuery({ queryKey: queryKeys.articles(1), queryFn: () => getArticles({ page: 1, limit: 3 }) });
  const isLoggedIn = Boolean(localStorage.getItem('dnfg_token'));

  const submitHeroSearch = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = heroQuery.trim();
    navigate(trimmed ? `/foods?q=${encodeURIComponent(trimmed)}` : '/foods');
  };

  return (
    <div className="home-page home-figma">
      {/* 1. HERO */}
      <section className="figma-hero-band">
        <div className="figma-hero-inner">
          <span className="figma-hero-eyebrow">ĐÀ NẴNG • ĂN NGON NHƯ NGƯỜI BẢN ĐỊA</span>
          <h1>Hôm nay ăn gì ở Đà Nẵng?</h1>
          <p className="figma-hero-sub">Gợi ý đúng khẩu vị, đúng địa điểm, ngay gần bạn.</p>

          <form className="figma-search-bar" onSubmit={submitHeroSearch}>
            <span className="figma-search-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <circle cx="11" cy="11" r="8" />
                <path d="m21 21-4.3-4.3" />
              </svg>
            </span>
            <input
              type="search"
              value={heroQuery}
              onChange={(event) => setHeroQuery(event.target.value)}
              placeholder="Tìm món, quán, khu vực... (vd: Mì Quảng, Bánh xèo, Hải Châu)"
              aria-label="Tìm món ăn hoặc quán ăn"
            />
            <button type="submit" className="figma-search-submit" aria-label="Tìm kiếm">→</button>
          </form>

          <div className="figma-quick-chips">
            {categories.map(([key, label]) => (
              <Link key={key} className="figma-chip" to={`/foods?category=${key}`}>{label}</Link>
            ))}
            <Link className="figma-chip" to="/restaurants?sort=rating">Quán nổi bật</Link>
          </div>

          <div className="figma-hero-ctas">
            <Link className="figma-cta-primary" to="/search">
              <span aria-hidden="true">✦</span> Tìm món bằng ảnh AI
            </Link>
            <Link className="figma-cta-secondary" to="/itinerary">
              <span aria-hidden="true">📍</span> Lộ trình hôm nay →
            </Link>
          </div>

          <p className="figma-hero-trust">✓ Dữ liệu quán ăn &amp; món ngon Đà Nẵng · Không xếp hạng trả phí</p>
        </div>
      </section>

      {/* 2. DÀNH CHO BẠN (Quán ăn nổi bật + Promo Card) */}
      <section className="figma-band figma-band-cream">
        <div className="figma-container">
          <SectionTitle
            eyebrow="ĐƯỢC YÊU THÍCH"
            title="Dành cho bạn"
            subtitle="Quán ngon được thực khách đánh giá cao — gợi ý minh bạch."
            link="/restaurants?sort=rating"
          />
          <DataState loading={restaurants.isLoading} error={restaurants.error} empty={!restaurants.data?.items.length} retry={() => void restaurants.refetch()}>
            <div className="figma-foryou-grid">
              {restaurants.data?.items.slice(0, 2).map((restaurant) => (
                <Link className="figma-collection-card figma-showcase-card" to={`/restaurants/${restaurant.id}`} key={restaurant.id}>
                  <img
                    src={restaurant.imageUrl || 'https://images.unsplash.com/photo-1555939594-58d7cb561ad1?auto=format&fit=crop&w=800&q=80'}
                    alt={restaurant.name}
                    loading="lazy"
                  />
                  <span className="figma-collection-arrow" aria-hidden="true">↗</span>
                  <span className="figma-overlay-pill">★ {restaurant.ratingAvg.toFixed(1)}</span>
                  <div className="figma-collection-body">
                    <h3>{restaurant.name}</h3>
                    <span>{restaurant.district} · {'₫'.repeat(restaurant.priceLevel)}</span>
                  </div>
                </Link>
              ))}
              <aside className="figma-promo-card">
                <span className="figma-promo-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z" />
                  </svg>
                </span>
                <h3>Lưu gu ăn ngon của riêng bạn</h3>
                <p>
                  {isLoggedIn
                    ? 'Xem lại danh sách món ngon, quán ruột đã lưu và lịch sử tìm kiếm của bạn.'
                    : 'Đăng ký miễn phí để lưu món yêu thích, quán ruột và lộ trình ẩm thực.'}
                </p>
                <Link className="figma-promo-btn" to={isLoggedIn ? '/favorites' : '/register'}>
                  {isLoggedIn ? 'Xem mục đã lưu' : 'Đăng ký miễn phí'}
                </Link>
              </aside>
            </div>
          </DataState>
        </div>
      </section>

      {/* 3. ĐẶC SẢN KHÔNG THỂ BỎ QUA */}
      <section className="figma-band figma-band-white">
        <div className="figma-container">
          <SectionTitle
            eyebrow="DANH SÁCH PHẢI THỬ"
            title="Đặc sản không thể bỏ qua"
            subtitle="Những hương vị làm nên bản sắc ẩm thực Đà Nẵng."
            link="/foods"
          />
          <DataState loading={foods.isLoading} error={foods.error} empty={!foods.data?.items.length} retry={() => void foods.refetch()}>
            <div className="figma-collections-grid">
              {foods.data?.items.map((food) => (
                <Link className="figma-collection-card" to={`/foods/${food.id}`} key={food.id}>
                  <img
                    src={food.imageUrl || 'https://images.unsplash.com/photo-1555939594-58d7cb561ad1?auto=format&fit=crop&w=800&q=80'}
                    alt={food.name}
                    loading="lazy"
                  />
                  <span className="figma-collection-arrow" aria-hidden="true">↗</span>
                  <span className="figma-overlay-pill">{categoryLabel(food.category)}</span>
                  <div className="figma-collection-body">
                    <h3>{food.name}</h3>
                    <span>{formatPrice(food.priceMin)} – {formatPrice(food.priceMax)}</span>
                  </div>
                </Link>
              ))}
            </div>
          </DataState>
        </div>
      </section>

      {/* 4. BỘ SƯU TẬP THEO CHỦ ĐỀ */}
      <section className="figma-band figma-band-white figma-band-tight-top">
        <div className="figma-container">
          <SectionTitle
            eyebrow="CHỌN THEO TÂM TRẠNG"
            title="Bộ sưu tập theo chủ đề"
            subtitle="Sáu danh sách cho mọi bữa ăn và mọi nhóm bạn."
            link="/foods"
          />
          <div className="figma-collections-grid">
            {homeCollections.map((item) => (
              <Link className="figma-collection-card" to={item.to} key={item.title}>
                <img src={item.img} alt={item.title} loading="lazy" />
                <span className="figma-collection-arrow" aria-hidden="true">↗</span>
                <div className="figma-collection-body">
                  <h3>{item.title}</h3>
                  <span>{item.count}</span>
                </div>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* 5. LỘ TRÌNH ẨM THỰC MỘT NGÀY */}
      <section className="figma-band figma-band-cream">
        <div className="figma-container">
          <div className="figma-itinerary-card">
            <div className="figma-itinerary-copy">
              <h2>Lộ trình ẩm thực một ngày</h2>
              <p className="figma-itinerary-meta">Sáng – Trưa – Xế – Tối • Gợi ý tối ưu theo tuyến đường</p>
              <p className="figma-itinerary-desc">
                Bốn điểm dừng cân bằng, ít vòng lại và còn thời gian dạo biển Đà Nẵng.
              </p>
              <Link className="figma-itinerary-btn" to="/itinerary">
                <span aria-hidden="true">✦</span> Tạo lộ trình cho tôi
              </Link>
            </div>
            <div className="figma-itinerary-timeline">
              {itineraryPreviewStops.map((stop) => (
                <div className="figma-timeline-row" key={stop.slot}>
                  <span className="figma-timeline-dot" style={{ background: stop.dot }} aria-hidden="true" />
                  <div className="figma-timeline-text">
                    <strong>{stop.slot} – {stop.title}</strong>
                  </div>
                  <span className="figma-timeline-note">{stop.note}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* 6. GÓC ĐÀ NẴNG (Bài viết cẩm nang thực tế từ DB) */}
      <section className="figma-band figma-band-cream figma-band-tight-top">
        <div className="figma-container">
          <SectionTitle
            eyebrow="CHUYỆN ĂN UỐNG"
            title="Góc Đà Nẵng"
            subtitle="Kinh nghiệm ăn ngon và câu chuyện ẩm thực địa phương."
            link="/articles"
          />
          <DataState loading={articles.isLoading} error={articles.error} empty={!articles.data?.items.length} retry={() => void articles.refetch()}>
            <div className="figma-collections-grid">
              {articles.data?.items.map((article, index) => (
                <Link className="figma-collection-card" to={`/articles/${article.slug}`} key={article.id}>
                  <img
                    src={article.coverUrl || `https://images.unsplash.com/photo-${index % 2 ? '1504674900247-0877df9cc836' : '1555939594-58d7cb561ad1'}?auto=format&fit=crop&w=850&q=80`}
                    alt={article.title}
                    loading="lazy"
                  />
                  <span className="figma-collection-arrow" aria-hidden="true">↗</span>
                  <span className="figma-overlay-pill">Cẩm nang Đà Nẵng</span>
                  <div className="figma-collection-body">
                    <h3>{article.title}</h3>
                    <span>Đọc bài viết →</span>
                  </div>
                </Link>
              ))}
            </div>
          </DataState>
        </div>
      </section>

      {/* 7. CTA CUỐI */}
      <section className="figma-cta-band">
        <div className="figma-cta-inner">
          <h2>Bắt đầu hành trình ẩm thực của bạn</h2>
          <p>Để mỗi bữa ăn ở Đà Nẵng thành một kỷ niệm ngon lành.</p>
          <div className="figma-cta-actions">
            <Link className="figma-cta-white" to={isLoggedIn ? '/itinerary' : '/register'}>
              {isLoggedIn ? 'Tạo lộ trình ngay' : 'Đăng ký miễn phí'}
            </Link>
            <Link className="figma-cta-ghost" to="/search">
              Tìm món bằng ảnh AI
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}

function SectionTitle({ eyebrow, title, subtitle, link }: { eyebrow: string; title: string; subtitle?: string; link: string }) {
  return (
    <div className="section-title figma-section-head">
      <div>
        <span className="eyebrow">{eyebrow}</span>
        <h2>{title}</h2>
        {subtitle && <p className="figma-section-sub">{subtitle}</p>}
      </div>
      <Link to={link} className="text-link">Xem tất cả <span>→</span></Link>
    </div>
  );
}

async function resizeImage(file: File): Promise<Blob> {
  const image = await createImageBitmap(file);
  const scale = Math.min(1, 1024 / Math.max(image.width, image.height));
  const canvas = document.createElement('canvas');
  canvas.width = Math.max(1, Math.round(image.width * scale));
  canvas.height = Math.max(1, Math.round(image.height * scale));
  const context = canvas.getContext('2d');
  if (!context) throw new Error('Trình duyệt không thể xử lý ảnh này.');
  context.drawImage(image, 0, 0, canvas.width, canvas.height);
  image.close();
  return new Promise((resolve, reject) => canvas.toBlob((blob) => blob ? resolve(blob) : reject(new Error('Không thể chuyển đổi ảnh.')), 'image/jpeg', 0.8));
}

export function SearchPage() {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState('');
  const [fileError, setFileError] = useState('');
  const [selected, setSelected] = useState<number | null>(null);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const history = useQuery({ queryKey: queryKeys.history, queryFn: getSearchHistory, enabled: Boolean(localStorage.getItem('dnfg_token')) });
  const favorites = useQuery({ queryKey: queryKeys.favorites, queryFn: getFavorites, enabled: Boolean(localStorage.getItem('dnfg_token')) });
  const clearHistory = useMutation({
    mutationFn: clearSearchHistory,
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: queryKeys.history })
  });
  const search = useMutation({
    mutationFn: async (image: File) => searchImage(await resizeImage(image)),
    onSuccess: (result) => {
      setSelected(result.foods[0]?.food.id ?? null);
      void queryClient.invalidateQueries({ queryKey: queryKeys.history });
    }
  });
  const chosen = search.data?.foods.find((match) => match.food.id === selected);
  const savedIds = new Set(favorites.data?.restaurants.map((restaurant) => restaurant.id) ?? []);
  const favoriteMutation = useMutation({
    mutationFn: (restaurant: Restaurant) => savedIds.has(restaurant.id)
      ? removeFavorite('RESTAURANT', restaurant.id)
      : addFavorite({ targetType: 'RESTAURANT', targetId: restaurant.id }),
    onSuccess: () => { void queryClient.invalidateQueries({ queryKey: queryKeys.favorites }); }
  });
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);
  const setImage = (image: File | undefined) => {
    if (!image) return;
    if (!image.type.startsWith('image/')) { setFileError('Vui lòng chọn tệp hình ảnh.'); return; }
    setFileError('');
    setFile(image);
    setPreview(URL.createObjectURL(image));
    search.reset();
  };
  const onDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragging(false);
    setImage(event.dataTransfer.files[0]);
  };

  return <div className="content-page"><PageHeading eyebrow="Khám phá bằng AI" title="Món này tên gì nhỉ?" description="Tải ảnh món ăn lên, để chúng mình tìm đúng hương vị và quán ngon gần bạn." />
    <div className="search-layout">
      <div className="search-main">
        <div className={`upload-box ${dragging ? 'dragging' : ''}`} onDragOver={(event) => { event.preventDefault(); setDragging(true); }} onDragLeave={() => setDragging(false)} onDrop={onDrop}>
          {preview ? <div className="upload-preview"><img src={preview} alt="Ảnh món ăn đã chọn" /><button className="remove-image" onClick={() => { setPreview(''); setFile(null); search.reset(); }}>Đổi ảnh</button></div> : <><div className="upload-icon">📸</div><h2>Chọn ảnh món ăn</h2><p>Kéo thả ảnh vào đây hoặc chụp ảnh trực tiếp</p><div className="upload-buttons"><button className="button primary" onClick={() => inputRef.current?.click()}>Chọn ảnh từ thiết bị</button><button className="button" onClick={() => { if (inputRef.current) { inputRef.current.setAttribute('capture', 'environment'); inputRef.current.click(); } }}>Chụp ảnh</button></div><span className="upload-caption">JPG, PNG hoặc WebP · tối đa 5 MB</span></>}
          <input ref={inputRef} className="sr-only" type="file" accept="image/*" capture="environment" aria-label="Chọn hoặc chụp ảnh món ăn" onChange={(event) => setImage(event.target.files?.[0])} />
        </div>
        {fileError && <p className="form-error" role="alert">{fileError}</p>}
        {file && <button className="button primary search-submit" disabled={search.isPending} onClick={() => search.mutate(file)}>{search.isPending ? 'Đang nhận diện món ăn...' : 'Tìm món ăn ✦'}</button>}
        {search.isPending && <div className="ai-progress"><div className="spinner" /><span>Đang tìm hương vị trong ảnh của bạn...</span></div>}
        {search.error && <div role="alert" className="inline-state error-state"><p>{search.error instanceof ApiError && search.error.code === 'AI_UNAVAILABLE' ? 'AI đang bận, thử lại nhé.' : search.error.message}</p><button className="button small" onClick={() => file && search.mutate(file)}>Thử lại</button></div>}
        {favoriteMutation.error && <p className="form-error" role="alert">{favoriteMutation.error.message}</p>}
        {search.data && <section className="results-section"><div className="result-heading"><div><span className="eyebrow">Kết quả nhận diện</span><h2>Đây có thể là món gì?</h2></div></div>
          {search.data.unmatched.length > 0 && <p className="unmatched-note">AI thấy nhưng chưa có trong hệ thống: {search.data.unmatched.join(', ')}</p>}
          {search.data.foods.length === 0 ? <div className="inline-state"><span className="state-icon">🧐</span><h3>Chưa nhận ra món ăn này</h3><p>Thử chụp rõ món ăn hơn, đủ sáng và hạn chế đồ vật xung quanh nhé.</p></div> : <>
            <div className="detected-chips">{search.data.foods.map(({ food, confidence }) => <button key={food.id} className={selected === food.id ? 'detected-chip active' : 'detected-chip'} onClick={() => setSelected(food.id)}><span>{food.name}</span><small>{Math.round(confidence * 100)}%</small></button>)}</div>
            {chosen && <div className="instant-results"><div className="result-heading"><div><span className="eyebrow">Gần bạn có món này</span><h2>Quán bán {chosen.food.name}</h2></div><Link className="text-link" to={`/restaurants?foodId=${chosen.food.id}`}>Xem tất cả quán →</Link></div>
              {chosen.restaurants.length ? <div className="restaurant-grid">{chosen.restaurants.map((restaurant) => <RestaurantCard key={restaurant.id} restaurant={restaurant} favorite={savedIds.has(restaurant.id)} onFavorite={(item) => { if (!localStorage.getItem('dnfg_token')) { navigate('/login'); return; } favoriteMutation.mutate(item); }} />)}</div> : <div className="inline-state"><p>Chưa tìm thấy quán phù hợp. Hãy thử món khác hoặc quay lại sau nhé!</p></div>}
            </div>}
          </>}
        </section>}
      </div>
      <aside className="history-panel"><div className="history-title"><h2>Lịch sử tìm kiếm</h2><span>⏱</span></div>{localStorage.getItem('dnfg_token') ? <><button className="text-button history-clear" disabled={clearHistory.isPending || !history.data?.length} onClick={() => clearHistory.mutate()}>Xóa lịch sử</button>{clearHistory.error && <p className="form-error" role="alert">{clearHistory.error.message}</p>}<DataState loading={history.isLoading} error={history.error} empty={!history.data?.length} retry={() => void history.refetch()}>{history.data?.map((entry) => <div className="history-item" key={entry.id}><span className="history-thumb">🍜</span><span><strong>{entry.foods.map((food) => food.name).join(', ') || 'Ảnh món ăn'}</strong><small>{new Date(entry.createdAt).toLocaleDateString('vi-VN')}</small></span></div>)}</DataState></> : <div className="history-login"><span>🔐</span><p>Đăng nhập để xem lại những món bạn đã tìm.</p><Link className="text-link" to="/login">Đăng nhập ngay →</Link></div>}</aside>
    </div>
  </div>;
}

export function FoodListPage() {
  const [params, setParams] = useSearchParams();
  const q = params.get('q') ?? '';
  const category = params.get('category') ?? '';
  const page = Number(params.get('page') ?? '1');
  const [search, setSearch] = useState(q);
  const filters = useMemo(() => ({ q, category, page, limit: 12 }), [q, category, page]);
  const query = useQuery({ queryKey: queryKeys.foods(filters), queryFn: () => getFoods(filters) });
  const favorites = useQuery({ queryKey: queryKeys.favorites, queryFn: getFavorites, enabled: Boolean(localStorage.getItem('dnfg_token')) });
  const client = useQueryClient();
  const navigate = useNavigate();
  const favoriteMutation = useMutation({
    mutationFn: ({ food, favorite }: { food: Food; favorite: boolean }) => favorite
      ? removeFavorite('FOOD', food.id)
      : addFavorite({ targetType: 'FOOD', targetId: food.id }),
    onSuccess: () => void client.invalidateQueries({ queryKey: queryKeys.favorites })
  });
  const savedIds = new Set(favorites.data?.foods.map((food) => food.id) ?? []);
  const update = (key: string, value: string) => setParams((current) => {
    const next = new URLSearchParams(current);
    if (value) next.set(key, value); else next.delete(key);
    if (key !== 'page') next.delete('page');
    return next;
  });
  return <div className="content-page"><PageHeading eyebrow="Hương vị Đà Nẵng" title="Món ngon địa phương" description="Từ tô mì Quảng đậm đà đến món ăn vặt thân quen." />
    <div className="filter-bar"><SearchBox value={search} onChange={(value) => { setSearch(value); if (value !== q) update('q', value); }} placeholder="Tìm món ăn..." /><div className="category-pills"><button className={!category ? 'pill active' : 'pill'} onClick={() => update('category', '')}>Tất cả</button>{categories.map(([id, name]) => <button key={id} className={category === id ? 'pill active' : 'pill'} onClick={() => update('category', id)}>{name}</button>)}</div></div>
    {favoriteMutation.error && <p className="form-error" role="alert">{favoriteMutation.error.message}</p>}<DataState loading={query.isLoading} error={query.error} empty={!query.data?.items.length} retry={() => void query.refetch()}><div className="figma-collections-grid">{query.data?.items.map((food) => <FoodCard key={food.id} food={food} favorite={savedIds.has(food.id)} onFavorite={(item) => { if (!localStorage.getItem('dnfg_token')) { navigate('/login'); return; } favoriteMutation.mutate({ food: item, favorite: savedIds.has(item.id) }); }} />)}</div></DataState><Pagination page={page} total={query.data?.meta.total ?? 0} limit={12} onChange={(next) => update('page', String(next))} />
  </div>;
}

export function FoodDetailPage() {
  const id = Number(useParams().id);
  const query = useQuery({ queryKey: queryKeys.food(id), queryFn: () => getFood(id), enabled: Number.isInteger(id) && id > 0 });
  const related = useQuery({
    queryKey: queryKeys.foods({ category: query.data?.category, page: 1, limit: 7 }),
    queryFn: () => getFoods({ category: query.data!.category, page: 1, limit: 7 }),
    enabled: Boolean(query.data?.category),
  });
  const client = useQueryClient();
  const navigate = useNavigate();
  const favorites = useQuery({ queryKey: queryKeys.favorites, queryFn: getFavorites, enabled: Boolean(localStorage.getItem('dnfg_token')) });
  const favoriteMutation = useMutation({
    mutationFn: (saved: boolean) => saved ? removeFavorite('FOOD', id) : addFavorite({ targetType: 'FOOD', targetId: id }),
    onSuccess: () => void client.invalidateQueries({ queryKey: queryKeys.favorites })
  });
  if (!query.data) return <DataState loading={query.isLoading} error={query.error} empty={!query.isLoading && !query.error} retry={() => void query.refetch()}><></></DataState>;
  const { data: food } = query;
  const saved = Boolean(favorites.data?.foods.some((item) => item.id === food.id));
  const relatedFoods = (related.data?.items ?? []).filter((item) => item.id !== food.id).slice(0, 6);
  return <div className="content-page"><Link to="/foods" className="back-link">← Tất cả món ngon</Link>{favoriteMutation.error && <p className="form-error" role="alert">{favoriteMutation.error.message}</p>}<section className="detail-hero"><img src={food.imageUrl} alt={food.name} /><div className="detail-hero-body"><span className="eyebrow">{categoryLabel(food.category)}</span><h1>{food.name}</h1><p>{food.description}</p><div className="detail-meta-actions"><span className="detail-price">{formatPrice(food.priceMin)} – {formatPrice(food.priceMax)}</span><button className={saved ? 'button detail-fav-btn active' : 'button detail-fav-btn'} onClick={() => { if (!localStorage.getItem('dnfg_token')) { navigate('/login'); return; } favoriteMutation.mutate(saved); }}>{saved ? '♥ Đã yêu thích' : '♡ Thêm yêu thích'}</button></div></div></section><div className="section"><PageHeading title={`Quán bán ${food.name}`} description="Những địa chỉ để bạn thưởng thức món ngon này." /><DataState loading={query.isLoading} error={query.error} empty={!food.restaurants.length} retry={() => void query.refetch()}><div className="figma-collections-grid">{food.restaurants.map((restaurant) => <RestaurantCard key={restaurant.id} restaurant={restaurant} />)}</div></DataState></div><div className="section"><PageHeading eyebrow={categoryLabel(food.category)} title={`Món ngon cùng danh mục ${categoryLabel(food.category)}`} description={`Gợi ý thêm các món thuộc nhóm ${categoryLabel(food.category).toLowerCase()} để bạn khám phá.`} /><DataState loading={related.isLoading} error={related.error} empty={!relatedFoods.length} retry={() => void related.refetch()}><div className="figma-collections-grid">{relatedFoods.map((item) => <FoodCard key={item.id} food={item} />)}</div></DataState></div></div>;
}

export function RestaurantListPage() {
  const [params, setParams] = useSearchParams();
  const q = params.get('q') ?? '';
  const district = params.get('district') ?? '';
  const foodId = params.get('foodId') ? Number(params.get('foodId')) : undefined;
  const priceLevel = params.get('priceLevel') ? Number(params.get('priceLevel')) : undefined;
  const sort = params.get('sort') ?? 'rating';
  const page = Number(params.get('page') ?? '1');
  const [search, setSearch] = useState(q);
  const filters = useMemo(() => ({ q, district, foodId, priceLevel, sort, page, limit: 12 }), [q, district, foodId, priceLevel, sort, page]);
  const query = useQuery({ queryKey: queryKeys.restaurants(filters), queryFn: () => getRestaurants(filters) });
  const update = (key: string, value: string) => setParams((current) => {
    const next = new URLSearchParams(current);
    if (value) next.set(key, value); else next.delete(key);
    if (key !== 'page') next.delete('page');
    return next;
  });
  const favorites = useQuery({ queryKey: queryKeys.favorites, queryFn: getFavorites, enabled: Boolean(localStorage.getItem('dnfg_token')) });
  const client = useQueryClient();
  const navigate = useNavigate();
  const toggle = useMutation({
    mutationFn: ({ restaurant, isFavorite }: { restaurant: Restaurant; isFavorite: boolean }) => isFavorite ? removeFavorite('RESTAURANT', restaurant.id) : addFavorite({ targetType: 'RESTAURANT', targetId: restaurant.id }),
    onSuccess: () => void client.invalidateQueries({ queryKey: queryKeys.favorites })
  });
  const saved = new Set(favorites.data?.restaurants.map((item) => item.id) ?? []);
  return <div className="content-page"><PageHeading eyebrow="Ăn gì hôm nay?" title="Khám phá quán ăn" description="Những quán ngon được người địa phương yêu thích." />
    <div className="filter-bar"><SearchBox value={search} onChange={(value) => { setSearch(value); if (value !== q) update('q', value); }} placeholder="Tên quán, món ăn..." /><div className="select-filters"><label className="filter-select">Quận<select aria-label="Lọc theo quận" value={district} onChange={(event) => update('district', event.target.value)}><option value="">Tất cả quận</option>{['Hải Châu', 'Sơn Trà', 'Ngũ Hành Sơn', 'Thanh Khê', 'Liên Chiểu', 'Cẩm Lệ'].map((value) => <option key={value}>{value}</option>)}</select></label><label className="filter-select">Giá<select aria-label="Lọc theo mức giá" value={priceLevel ?? ''} onChange={(event) => update('priceLevel', event.target.value)}><option value="">Mọi mức giá</option><option value="1">Bình dân</option><option value="2">Vừa phải</option><option value="3">Cao cấp</option></select></label><label className="filter-select">Sắp xếp<select aria-label="Sắp xếp quán" value={sort} onChange={(event) => update('sort', event.target.value)}><option value="rating">Đánh giá cao</option><option value="new">Mới nhất</option></select></label></div></div>
    {toggle.error && <p className="form-error" role="alert">{toggle.error.message}</p>}<DataState loading={query.isLoading} error={query.error} empty={!query.data?.items.length} retry={() => void query.refetch()}><div className="figma-collections-grid">{query.data?.items.map((restaurant) => <RestaurantCard key={restaurant.id} restaurant={restaurant} favorite={saved.has(restaurant.id)} onFavorite={(item) => { if (!localStorage.getItem('dnfg_token')) { navigate('/login'); return; } toggle.mutate({ restaurant: item, isFavorite: saved.has(item.id) }); }} />)}</div></DataState><Pagination page={page} total={query.data?.meta.total ?? 0} limit={12} onChange={(next) => update('page', String(next))} />
  </div>;
}

export function RestaurantDetailPage() {
  const id = Number(useParams().id);
  const client = useQueryClient();
  const navigate = useNavigate();
  const detail = useQuery({ queryKey: queryKeys.restaurant(id), queryFn: () => getRestaurant(id), enabled: Number.isInteger(id) && id > 0 });
  const reviews = useQuery({ queryKey: queryKeys.reviews(id, 1), queryFn: () => getReviews(id), enabled: Number.isInteger(id) && id > 0 });
  const favorite = useMutation({
    mutationFn: (isFavorite: boolean) => isFavorite ? removeFavorite('RESTAURANT', id) : addFavorite({ targetType: 'RESTAURANT', targetId: id }),
    onMutate: async (isFavorite) => {
      await client.cancelQueries({ queryKey: queryKeys.restaurant(id) });
      const old = client.getQueryData(queryKeys.restaurant(id));
      client.setQueryData(queryKeys.restaurant(id), (current: typeof detail.data) => current ? { ...current, isFavorite: !isFavorite } : current);
      return { old };
    },
    onError: (_error, _variables, context) => client.setQueryData(queryKeys.restaurant(id), context?.old),
    onSettled: () => {
      void client.invalidateQueries({ queryKey: queryKeys.restaurant(id) });
      void client.invalidateQueries({ queryKey: queryKeys.favorites });
    }
  });
  const review = useMutation({
    mutationFn: (input: { rating: number; comment: string }) => saveReview(id, input),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: queryKeys.reviews(id, 1) });
      void client.invalidateQueries({ queryKey: queryKeys.restaurant(id) });
    }
  });
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState('');
  const submitReview = (event: FormEvent) => {
    event.preventDefault();
    if (!localStorage.getItem('dnfg_token')) { navigate('/login'); return; }
    review.mutate({ rating, comment: comment.trim() }, { onSuccess: () => setComment('') });
  };
  if (!detail.data) return <DataState loading={detail.isLoading} error={detail.error} empty={!detail.isLoading && !detail.error} retry={() => void detail.refetch()}><></></DataState>;
  const restaurant = detail.data;
  return <div className="content-page"><Link to="/restaurants" className="back-link">← Tất cả quán ăn</Link><section className="restaurant-detail-hero"><img src={restaurant.imageUrl} alt={restaurant.name} /><div className="detail-overlay"><span className="eyebrow">{restaurant.district} · {restaurant.openTime} – {restaurant.closeTime}</span><h1>{restaurant.name}</h1><StarRating rating={restaurant.ratingAvg} count={restaurant.ratingCount} /><p>{restaurant.address}</p><div className="hero-actions"><a className="button primary" target="_blank" rel="noreferrer" href={`https://www.openstreetmap.org/directions?to=${restaurant.lat},${restaurant.lng}`}>Chỉ đường (OpenStreetMap) ↗</a><button className="button outline-light" onClick={() => favorite.mutate(Boolean(restaurant.isFavorite))}>{restaurant.isFavorite ? '♥ Đã yêu thích' : '♡ Yêu thích'}</button></div></div></section>
    {favorite.error && <p className="form-error" role="alert">{favorite.error.message}</p>}<div className="detail-columns"><div><section className="detail-section"><h2>Về quán</h2><p>{restaurant.description}</p><p><strong>Địa chỉ:</strong> {restaurant.address}</p>{restaurant.phone && <p><strong>Điện thoại:</strong> <a href={`tel:${restaurant.phone}`}>{restaurant.phone}</a></p>}<p><strong>Mức giá:</strong> {'₫'.repeat(restaurant.priceLevel)}</p></section><section className="detail-section"><h2>Món ngon tại quán</h2>{restaurant.foods.length ? <div className="selling-foods">{restaurant.foods.map((food) => <Link className="selling-food" key={food.id} to={`/foods/${food.id}`}><img src={food.imageUrl} alt="" /><span><strong>{food.name}</strong><small>{food.isSignature ? 'Món đặc trưng' : categoryLabel(food.category)}</small></span><b>{food.price ? formatPrice(food.price) : ''}</b></Link>)}</div> : <div className="inline-state">Chưa có thông tin món ăn.</div>}</section>
      <section className="detail-section"><h2>Đánh giá từ thực khách</h2><form className="review-form" onSubmit={submitReview}><label className="form-field"><span>Chấm điểm món ăn</span><div className="star-picker" role="radiogroup" aria-label="Chọn số sao">{[1, 2, 3, 4, 5].map((value) => <button type="button" key={value} aria-label={`${value} sao`} aria-pressed={rating === value} onClick={() => setRating(value)}>{value <= rating ? '★' : '☆'}</button>)}</div></label><label className="form-field"><span>Chia sẻ trải nghiệm của bạn</span><textarea value={comment} maxLength={500} onChange={(event) => setComment(event.target.value)} placeholder="Món ăn, không gian, dịch vụ..." required /></label>{review.error && <p className="form-error">{review.error.message}</p>}<button className="button primary" disabled={review.isPending}>Gửi đánh giá</button></form>
        <DataState loading={reviews.isLoading} error={reviews.error} empty={!reviews.data?.items.length} retry={() => void reviews.refetch()}><div className="reviews-list">{reviews.data?.items.map((entry) => <article className="review-item" key={entry.id}><div className="review-avatar">{entry.user.name.slice(0, 1).toLocaleUpperCase()}</div><div><div className="review-byline"><strong>{entry.user.name}</strong><StarRating rating={entry.rating} size="small" /></div><p>{entry.comment}</p><small>{new Date(entry.createdAt).toLocaleDateString('vi-VN')}</small></div></article>)}</div></DataState>
      </section></div><aside className="detail-aside"><div className="map-card"><MapPanel markers={[{ lat: restaurant.lat, lng: restaurant.lng, label: restaurant.name, address: restaurant.address }]} /><a className="map-open-link" target="_blank" rel="noreferrer" href={`https://www.openstreetmap.org/?mlat=${restaurant.lat}&mlon=${restaurant.lng}#map=17/${restaurant.lat}/${restaurant.lng}`}>Mở bản đồ ↗</a></div><div className="hours-card"><h3>Giờ mở cửa</h3><p>Hằng ngày <strong>{restaurant.openTime} – {restaurant.closeTime}</strong></p><span className="open-status">● Kiểm tra trước khi ghé</span></div></aside></div>
  </div>;
}

export function ArticleListPage() {
  const [page, setPage] = useState(1);
  const query = useQuery({ queryKey: queryKeys.articles(page), queryFn: () => getArticles({ page, limit: 9 }) });
  return <div className="content-page"><PageHeading eyebrow="Cẩm nang địa phương" title="Chuyện ngon Đà Nẵng" description="Cùng khám phá những câu chuyện và bí kíp ăn ngon của thành phố biển." /><DataState loading={query.isLoading} error={query.error} empty={!query.data?.items.length} retry={() => void query.refetch()}><div className="figma-collections-grid">{query.data?.items.map((article, index) => <Link className="figma-collection-card figma-list-card" to={`/articles/${article.slug}`} key={article.id}><img src={article.coverUrl || `https://images.unsplash.com/photo-${index % 2 ? '1504674900247-0877df9cc836' : '1555939594-58d7cb561ad1'}?auto=format&fit=crop&w=850&q=80`} alt={article.title} loading="lazy" /><span className="figma-collection-arrow" aria-hidden="true">↗</span><span className="figma-overlay-pill">Cẩm nang Đà Nẵng</span><div className="figma-collection-body"><h3>{article.title}</h3><span>Đọc bài viết →</span></div></Link>)}</div></DataState><Pagination page={page} total={query.data?.meta.total ?? 0} limit={9} onChange={setPage} /></div>;
}

export function ArticleDetailPage() {
  const slug = useParams().slug ?? '';
  const query = useQuery({ queryKey: queryKeys.article(slug), queryFn: () => getArticle(slug), enabled: Boolean(slug) });
  if (!query.data) return <div className="content-page"><DataState loading={query.isLoading} error={query.error} empty={!query.isLoading && !query.error} retry={() => void query.refetch()}><></></DataState></div>;
  const article = query.data;
  return <article className="article-detail"><Link to="/articles" className="back-link">← Cẩm nang</Link><span className="eyebrow">Chuyện ngon Đà Nẵng</span><h1>{article.title}</h1><p className="article-summary">{article.summary}</p>{article.coverUrl && <img className="article-cover" src={article.coverUrl} alt={article.title} />}<div className="markdown-body"><ReactMarkdown rehypePlugins={[rehypeSanitize]}>{article.content}</ReactMarkdown></div></article>;
}

function formatPrice(value: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(value)}đ`;
}
