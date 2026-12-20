import { useEffect, useMemo, useRef, useState, type DragEvent, type FormEvent } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { useMutation, useQueries, useQuery, useQueryClient } from '@tanstack/react-query';
import ReactMarkdown from 'react-markdown';
import rehypeSanitize from 'rehype-sanitize';
import {
  getAiModels, getArticles, getArticle, getFavorites, getFood, getFoods, getRestaurant, getRestaurants,
  getReviews, removeFavorite, addFavorite, saveReview, predictImage, getSearchHistory, clearSearchHistory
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

function normalizeAiLabel(label: string): string {
  return label.toLowerCase().replace(/[-\s]/g, '_');
}

export function HomePage() {
  const navigate = useNavigate();
  const [heroQuery, setHeroQuery] = useState('');
  const foods = useQuery({ queryKey: queryKeys.foods({ page: 1 }), queryFn: () => getFoods({ page: 1, limit: 8 }) });
  const restaurants = useQuery({ queryKey: queryKeys.restaurants({ sort: 'rating', page: 1 }), queryFn: () => getRestaurants({ sort: 'rating', page: 1, limit: 6 }) });
  const articles = useQuery({ queryKey: queryKeys.articles(1), queryFn: () => getArticles({ page: 1, limit: 4 }) });
  const heroSlides = [
    { src: 'https://images.unsplash.com/photo-1555939594-58d7cb561ad1?auto=format&fit=crop&w=1100&q=85', alt: 'Bàn đồ ăn Việt Nam', caption: 'Thực đơn địa phương' },
    { src: 'https://images.unsplash.com/photo-1504674900247-0877df9cc836?auto=format&fit=crop&w=1100&q=85', alt: 'Món ăn đa dạng', caption: 'Đủ món, đủ trải nghiệm' },
    { src: 'https://images.unsplash.com/photo-1547592180-85f173990554?auto=format&fit=crop&w=1100&q=85', alt: 'Món ăn Việt', caption: 'Hương vị dễ nhớ' }
  ];
  const [heroSlide, setHeroSlide] = useState(0);
  const [articleSlide, setArticleSlide] = useState(0);
  const [articleOffset, setArticleOffset] = useState(0);
  const [articlePaused, setArticlePaused] = useState(false);
  const articleTrackRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const timer = window.setInterval(() => setHeroSlide((current) => (current + 1) % heroSlides.length), 4500);
    return () => window.clearInterval(timer);
  }, [heroSlides.length]);
  useEffect(() => {
    if (!articles.data?.items.length || articlePaused) return;
    let frame = 0;
    let previous = performance.now();
    const speed = 18;
    const animate = (now: number) => {
      const elapsed = Math.min(32, now - previous);
      previous = now;
      const cards = articleTrackRef.current?.querySelectorAll<HTMLElement>('.article-card') ?? [];
      const count = articles.data?.items.length ?? 0;
      if (cards.length && count) {
        const cardWidth = cards[0].getBoundingClientRect().width;
        const styles = articleTrackRef.current ? window.getComputedStyle(articleTrackRef.current) : null;
        const gap = styles ? parseFloat(styles.columnGap || styles.gap) || 0 : 18;
        const loopWidth = (cardWidth + gap) * count;
        setArticleOffset((offset) => {
          const next = offset + speed * elapsed / 1000;
          const normalized = next >= loopWidth ? next - loopWidth : next;
          setArticleSlide(Math.floor(normalized / (cardWidth + gap)) % count);
          return normalized;
        });
      }
      frame = window.requestAnimationFrame(animate);
    };
    frame = window.requestAnimationFrame(animate);
    return () => window.cancelAnimationFrame(frame);
  }, [articles.data, articlePaused]);
  return <div className="home-page">
    <section className="hero home-hero">
      <div className="home-cityscape" aria-hidden="true">
        <span className="city-sun" />
        <svg viewBox="0 0 720 220">
          <path d="M0 196c88-20 154-28 232-16 83 13 137-12 212-20 87-9 172 24 276 2v58H0Z" />
          <path d="M78 178v-65h28v65M106 113l12-21 12 21M118 92V76M180 178v-93h22v93M202 85l10-18 10 18M198 67V52M284 178v-54h38v54M303 124V88M295 88h16M350 178v-75h24v75M362 103V76M493 178v-112h20v112M503 66V43M481 66h44M561 178v-62h42v62M582 116V84M548 116h68M620 178v-35h26v35" fill="none" />
          <circle cx="503" cy="43" r="5" />
          <path d="M448 178c0-43 35-78 78-78s78 35 78 78M460 178c0-34 29-61 66-61s66 27 66 61M478 178c0-24 21-43 48-43s48 19 48 43" fill="none" />
          <path d="M18 178c70-22 136-22 206 0 58 18 119 18 177-1 67-22 130-22 204 2" fill="none" />
          <path d="M224 178c32-18 69-18 101 0M271 176c18-38 63-38 81 0M300 138c-4-16 1-29 13-39M313 99c12-9 24-7 32 5M345 104c13-8 25-5 34 7M379 111c11-5 21 0 27 8" fill="none" />
        </svg>
      </div>
      <div className="hero-copy">
        <span className="eyebrow">CẨM NANG ẨM THỰC ĐÀ NẴNG</span>
        <h1>Hai, ba điểm dừng —<br /><em>một ngày trọn vị.</em></h1>
        <p>Tìm nhanh đặc sản Đà Nẵng bằng tên hoặc tải ảnh món ăn lên để AI nhận diện và gợi ý quán ngon quanh bạn.</p>
        <form
          className="home-quick-search"
          onSubmit={(event) => {
            event.preventDefault();
            const q = heroQuery.trim();
            navigate(q ? `/foods?q=${encodeURIComponent(q)}` : '/foods');
          }}
        >
          <span className="home-quick-search-icon" aria-hidden="true">⌕</span>
          <input
            type="text"
            value={heroQuery}
            onChange={(event) => setHeroQuery(event.target.value)}
            placeholder="Tìm mì Quảng, bánh tráng cuốn thịt heo, kem bơ..."
            aria-label="Tìm món ăn Đà Nẵng"
          />
          <Link
            to="/search"
            className="home-quick-camera"
            title="Tìm món bằng hình ảnh (AI)"
            aria-label="Tìm món bằng hình ảnh"
          >
            <span aria-hidden="true">📷</span>
            <span>Tìm bằng ảnh</span>
          </Link>
        </form>
        <div className="hero-actions">
          <Link className="button primary home-ai-cta" to="/search">📷 Nhận diện món ăn qua ảnh</Link>
          <Link className="button home-search-button" to="/itinerary">Tạo lộ trình <span>→</span></Link>
        </div>
      </div>
      <div className="hero-visual home-hero-gallery" aria-label="Hình ảnh ẩm thực nổi bật">
        <div className="home-carousel">
          {heroSlides.map((slide, index) => <img key={slide.src} className={index === heroSlide ? 'home-carousel-slide active' : 'home-carousel-slide'} src={slide.src} alt={slide.alt} />)}
          <div className="home-carousel-caption">
            <strong>{heroSlides[heroSlide].caption}</strong>
            <div className="home-carousel-dots" aria-label="Chọn ảnh">
              {heroSlides.map((slide, index) => <button key={slide.src} type="button" className={index === heroSlide ? 'active' : ''} aria-label={`Ảnh ${index + 1}`} aria-current={index === heroSlide ? 'true' : undefined} onClick={() => setHeroSlide(index)} />)}
            </div>
          </div>
          <div className="home-carousel-controls">
            <button className="home-carousel-prev" type="button" aria-label="Ảnh trước" onClick={() => setHeroSlide((heroSlide - 1 + heroSlides.length) % heroSlides.length)}>←</button>
            <button className="home-carousel-next" type="button" aria-label="Ảnh tiếp theo" onClick={() => setHeroSlide((heroSlide + 1) % heroSlides.length)}>→</button>
          </div>
        </div>
      </div>
    </section>
    <nav className="home-discovery" aria-label="Khám phá nhanh">
      <Link to="/foods"><span className="discovery-number">01</span><span className="discovery-icon" aria-hidden="true">♨</span><span className="discovery-copy"><strong>Đặc sản & món ngon</strong><small>Xem danh mục</small></span><span className="discovery-arrow" aria-hidden="true">→</span></Link>
      <Link to="/restaurants"><span className="discovery-number">02</span><span className="discovery-icon" aria-hidden="true">⌂</span><span className="discovery-copy"><strong>Quán ăn nổi bật</strong><small>Tìm địa chỉ</small></span><span className="discovery-arrow" aria-hidden="true">→</span></Link>
      <Link to="/itinerary"><span className="discovery-number">03</span><span className="discovery-icon" aria-hidden="true">⌁</span><span className="discovery-copy"><strong>Lập lộ trình</strong><small>Bắt đầu hành trình</small></span><span className="discovery-arrow" aria-hidden="true">→</span></Link>
    </nav>
    <section className="section home-food-section"><SectionTitle eyebrow="ĐẶC SẢN ĐỊA PHƯƠNG" title="Món ngon nên thử" link="/foods" /><DataState loading={foods.isLoading} error={foods.error} empty={!foods.data?.items.length} retry={() => void foods.refetch()}><div className="food-grid home-food-grid">{foods.data?.items.map((food) => <FoodCard key={food.id} food={food} />)}</div></DataState></section>
    <section className="section section-tint home-restaurants-section"><SectionTitle eyebrow="ĐƯỢC YÊU THÍCH" title="Quán ăn nổi bật" link="/restaurants?sort=rating" /><DataState loading={restaurants.isLoading} error={restaurants.error} empty={!restaurants.data?.items.length} retry={() => void restaurants.refetch()}><div className="restaurant-grid home-restaurant-grid">{restaurants.data?.items.map((restaurant) => <RestaurantCard key={restaurant.id} restaurant={restaurant} />)}</div></DataState></section>
    <section className="home-itinerary-banner">
      <div className="itinerary-banner-scenery" aria-hidden="true" />
      <div className="itinerary-banner-copy"><span className="eyebrow">ĂN THEO NGÀY CỦA BẠN</span><h2>Hai, ba điểm dừng — một ngày trọn vị.</h2><p>Chọn quán và món phù hợp để tạo lộ trình quanh Đà Nẵng.</p><Link className="button" to="/itinerary">Tạo lộ trình <span>→</span></Link></div>
      <div className="itinerary-banner-visual" aria-hidden="true">
        <svg className="itinerary-route" viewBox="0 0 560 300"><path d="M38 235c82-14 93-96 173-79 69 15 70-91 151-77 55 10 64 67 158 32" /><circle cx="38" cy="235" r="9" /><circle cx="211" cy="156" r="9" /><circle cx="362" cy="79" r="9" /><circle cx="520" cy="111" r="9" /></svg>
        <div className="route-stop route-stop-one"><span>1</span></div>
        <div className="route-stop route-stop-two"><span>2</span></div>
        <div className="route-stop route-stop-three"><span>3</span></div>
        <div className="banner-food banner-food-one"><img src="https://images.unsplash.com/photo-1569718212165-3a8278d5f624?auto=format&fit=crop&w=300&q=80" alt="" /><span>Mì Quảng</span></div>
        <div className="banner-food banner-food-two"><img src="https://images.unsplash.com/photo-1559847844-5315695dadae?auto=format&fit=crop&w=300&q=80" alt="" /><span>Hải sản</span></div>
        <div className="banner-food banner-food-three"><img src="https://images.unsplash.com/photo-1504674900247-0877df9cc836?auto=format&fit=crop&w=300&q=80" alt="" /><span>Bữa tối</span></div>
      </div>
    </section>
    <section className="section home-article-section">
      <SectionTitle eyebrow="CẨM NANG ĐÀ NẴNG" title="Đọc thêm trước khi đi" link="/articles" />
      <DataState loading={articles.isLoading} error={articles.error} empty={!articles.data?.items.length} retry={() => void articles.refetch()}>
        <div className="home-article-carousel" onMouseEnter={() => setArticlePaused(true)} onMouseLeave={() => setArticlePaused(false)}>
          <div ref={articleTrackRef} className="home-article-track" style={{ transform: `translateX(-${articleOffset}px)` }}>
            {[...(articles.data?.items ?? []), ...(articles.data?.items ?? [])].map((article, index) => {
              const originalIndex = index % (articles.data?.items.length ?? 1);
              return <Link className="article-card" to={`/articles/${article.slug}`} key={`${article.id}-${index}`}><img src={article.coverUrl || `https://images.unsplash.com/photo-${originalIndex % 2 ? '1504674900247-0877df9cc836' : '1555939594-58d7cb561ad1'}?auto=format&fit=crop&w=850&q=80`} alt={article.title} loading="lazy" /><div><span className="eyebrow">Gợi ý cho chuyến đi</span><h3>{article.title}</h3><p>{article.summary}</p><span className="text-link">Đọc bài viết →</span></div></Link>;
            })}
          </div>
        </div>
        <div className="home-article-dots" aria-label="Chọn cẩm nang">
          {articles.data?.items.map((article, index) => <button key={article.id} type="button" className={index === articleSlide ? 'active' : ''} aria-label={`Cẩm nang ${index + 1}`} aria-current={index === articleSlide ? 'true' : undefined} onClick={() => {
            const cards = articleTrackRef.current?.querySelectorAll<HTMLElement>('.article-card');
            const styles = articleTrackRef.current ? window.getComputedStyle(articleTrackRef.current) : null;
            const gap = styles ? parseFloat(styles.columnGap || styles.gap) || 0 : 18;
            const cardWidth = cards?.[0]?.getBoundingClientRect().width ?? 0;
            setArticleSlide(index);
            setArticleOffset(index * (cardWidth + gap));
          }} />)}
        </div>
      </DataState>
    </section>
  </div>;
}

function SectionTitle({ eyebrow, title, link }: { eyebrow: string; title: string; link: string }) {
  return <div className="section-title"><div><span className="eyebrow">{eyebrow}</span><h2>{title}</h2></div><Link to={link} className="text-link">Xem tất cả <span>→</span></Link></div>;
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
  const [imgOrientation, setImgOrientation] = useState<'landscape' | 'portrait' | 'square'>('square');
  const [fileError, setFileError] = useState('');
  const [pasteNotice, setPasteNotice] = useState('');
  const [selectedClassKey, setSelectedClassKey] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [devOpen, setDevOpen] = useState(false);
  const [selectedYolo, setSelectedYolo] = useState('');
  const [selectedCnn, setSelectedCnn] = useState('');
  const inputRef = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const aiModels = useQuery({
    queryKey: queryKeys.aiModels,
    queryFn: getAiModels,
    staleTime: 5 * 60_000
  });

  useEffect(() => {
    if (aiModels.data) {
      setSelectedYolo((curr) => curr || aiModels.data.defaults.yolo);
      setSelectedCnn((curr) => curr || aiModels.data.defaults.cnn);
    }
  }, [aiModels.data]);

  const history = useQuery({ queryKey: queryKeys.history, queryFn: getSearchHistory, enabled: Boolean(localStorage.getItem('dnfg_token')) });
  const favorites = useQuery({ queryKey: queryKeys.favorites, queryFn: getFavorites, enabled: Boolean(localStorage.getItem('dnfg_token')) });
  const clearHistory = useMutation({
    mutationFn: clearSearchHistory,
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: queryKeys.history })
  });

  const search = useMutation({
    mutationFn: async (image: File) =>
      predictImage(await resizeImage(image), {
        yoloModel: selectedYolo || undefined,
        cnnModel: selectedCnn || undefined
      }),
    onSuccess: () => {
      setSelectedClassKey(null);
      void queryClient.invalidateQueries({ queryKey: queryKeys.history });
    }
  });

  const detectedLabels = useMemo(
    () => Array.from(new Set(search.data?.dishes.map((dish) => dish.class_name) ?? [])),
    [search.data]
  );
  const foodCatalog = useQuery({
    queryKey: queryKeys.predictionFoods(detectedLabels),
    queryFn: () => getFoods({ page: 1, limit: 50 }),
    enabled: Boolean(search.data?.success && detectedLabels.length)
  });

  const matchedDishPairs = useMemo(() => {
    const dishes = search.data?.dishes ?? [];
    const items = foodCatalog.data?.items ?? [];
    return dishes.map((dish, idx) => {
      const classKey = normalizeAiLabel(dish.class_name);
      const food = items.find((item) => normalizeAiLabel(item.aiLabel) === classKey) ?? null;
      return {
        instanceId: dish.id ?? idx,
        classKey,
        displayName: food?.name ?? dish.class_name.replaceAll('_', ' '),
        dish,
        food
      };
    });
  }, [search.data, foodCatalog.data]);

  const groupedDishes = useMemo(() => {
    const groups = new Map<string, {
      classKey: string;
      className: string;
      displayName: string;
      color: string;
      food: Food | null;
      count: number;
      confidences: number[];
      sourceModels: string[];
      items: typeof matchedDishPairs;
    }>();

    for (const pair of matchedDishPairs) {
      const existing = groups.get(pair.classKey);
      if (existing) {
        existing.count += 1;
        existing.confidences.push(pair.dish.confidence);
        if (!existing.sourceModels.includes(pair.dish.source_model)) {
          existing.sourceModels.push(pair.dish.source_model);
        }
        existing.items.push(pair);
      } else {
        groups.set(pair.classKey, {
          classKey: pair.classKey,
          className: pair.dish.class_name,
          displayName: pair.displayName,
          color: pair.dish.color,
          food: pair.food,
          count: 1,
          confidences: [pair.dish.confidence],
          sourceModels: [pair.dish.source_model],
          items: [pair]
        });
      }
    }

    return Array.from(groups.values()).map((group) => ({
      ...group,
      confidences: [...group.confidences].sort((a, b) => b - a)
    }));
  }, [matchedDishPairs]);

  const matchedFoodIds = useMemo(
    () => Array.from(new Set(groupedDishes.map((group) => group.food?.id).filter((id): id is number => Boolean(id)))),
    [groupedDishes]
  );

  const foodDetailQueries = useQueries({
    queries: matchedFoodIds.map((id) => ({
      queryKey: queryKeys.food(id),
      queryFn: () => getFood(id),
      enabled: Boolean(search.data?.success)
    }))
  });

  const foodDetailById = useMemo(() => {
    const map = new Map<number, Awaited<ReturnType<typeof getFood>>>();
    matchedFoodIds.forEach((id, idx) => {
      const data = foodDetailQueries[idx]?.data;
      if (data) map.set(id, data);
    });
    return map;
  }, [matchedFoodIds, foodDetailQueries]);

  const detailsLoading = foodDetailQueries.some((q) => q.isLoading);
  const detailsError = foodDetailQueries.find((q) => q.error)?.error ?? null;

  const activeGroup = selectedClassKey === null
    ? null
    : groupedDishes.find((group) => group.classKey === selectedClassKey) ?? null;

  const displayedRestaurants = useMemo(() => {
    if (activeGroup) {
      if (!activeGroup.food) return [];
      return foodDetailById.get(activeGroup.food.id)?.restaurants ?? [];
    }
    const seen = new Map<number, Restaurant>();
    for (const group of groupedDishes) {
      if (!group.food) continue;
      const detail = foodDetailById.get(group.food.id);
      for (const restaurant of detail?.restaurants ?? []) {
        if (!seen.has(restaurant.id)) seen.set(restaurant.id, restaurant);
      }
    }
    return Array.from(seen.values());
  }, [activeGroup, groupedDishes, foodDetailById]);

  const savedIds = new Set(favorites.data?.restaurants.map((restaurant) => restaurant.id) ?? []);
  const favoriteMutation = useMutation({
    mutationFn: (restaurant: Restaurant) => savedIds.has(restaurant.id)
      ? removeFavorite('RESTAURANT', restaurant.id)
      : addFavorite({ targetType: 'RESTAURANT', targetId: restaurant.id }),
    onSuccess: () => { void queryClient.invalidateQueries({ queryKey: queryKeys.favorites }); }
  });

  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);

  const setImage = (image: File | undefined, fromPaste = false) => {
    if (!image) return;
    if (!image.type.startsWith('image/')) { setFileError('Vui lòng chọn tệp hình ảnh.'); return; }
    if (image.size > 10 * 1024 * 1024) { setFileError('Ảnh phải có dung lượng tối đa 10 MB.'); return; }
    setFileError('');
    setFile(image);
    setPreview(URL.createObjectURL(image));
    setImgOrientation('square');
    setSelectedClassKey(null);
    search.reset();
    if (fromPaste) {
      setPasteNotice('📋 Đã dán ảnh từ Clipboard!');
      window.setTimeout(() => setPasteNotice(''), 3000);
    }
  };

  useEffect(() => {
    const handlePaste = (event: ClipboardEvent) => {
      const items = event.clipboardData?.items;
      if (!items) return;
      for (const item of Array.from(items)) {
        if (item.type.startsWith('image/')) {
          const pasted = item.getAsFile();
          if (pasted) {
            event.preventDefault();
            setImage(pasted, true);
            break;
          }
        }
      }
    };
    window.addEventListener('paste', handlePaste);
    return () => window.removeEventListener('paste', handlePaste);
  });

  const onDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragging(false);
    setImage(event.dataTransfer.files[0]);
  };

  const activeYoloOption = aiModels.data?.yolo_models.find((m) => m.id === selectedYolo);
  const activeCnnOption = aiModels.data?.cnn_models.find((m) => m.id === selectedCnn);
  const currentLatencyMs = search.data?.inference_ms ?? search.data?.inference_time_ms;
  const totalDetections = search.data?.dishes.length ?? 0;
  const uniqueDishCount = groupedDishes.length;
  const toggleClassSelection = (classKey: string) => {
    setSelectedClassKey((curr) => (curr === classKey ? null : classKey));
  };

  return <div className="content-page ai-search-page">
    <section className="ai-search-hero">
      <div className="ai-search-hero-copy">
        <span className="catalog-kicker">TÌM MÓN BẰNG HÌNH ẢNH</span>
        <h1>Món này tên gì nhỉ?</h1>
        <p>Tải ảnh, kéo thả hoặc nhấn Ctrl+V / Cmd+V để dán ảnh — AI sẽ nhận diện toàn bộ các món trong ảnh và gợi ý quán ngon tại Đà Nẵng.</p>
      </div>
      <div className="ai-search-hero-art" aria-hidden="true"><span>📷</span><i /><b /></div>
    </section>

    {/* Hàng trên: Bố cục 2 cột ngang — Trái: Ảnh vuông 480×480 sát trái | Phải: Kết quả nhận diện chiếm hết bên phải */}
    <div className="search-top-grid">
      <div className="search-left-col">
        <div className="upload-card-shell">
          <div className="dev-model-toolbar">
            <div className="dev-model-status">
              <span className="dev-model-badge">
                🤖 {search.data?.models_used
                  ? `${search.data.models_used.yolo_label} + ${search.data.models_used.cnn_label}`
                  : `${activeYoloOption?.short_label ?? 'YOLO11n'} + ${activeCnnOption?.short_label ?? 'EfficientNet-B0 GeM'}`}
              </span>
              {currentLatencyMs !== undefined && (
                <span className="dev-latency-badge">⚡ {currentLatencyMs} ms</span>
              )}
              {pasteNotice && <span className="paste-toast">{pasteNotice}</span>}
            </div>
            <button
              type="button"
              className={devOpen ? 'button small dev-toggle-btn active' : 'button small dev-toggle-btn'}
              onClick={() => setDevOpen((prev) => !prev)}
              aria-expanded={devOpen}
            >
              ⚙️ Dev: Chọn Model
            </button>
          </div>

          {devOpen && (
            <div className="dev-model-panel" role="region" aria-label="Cấu hình chọn mô hình AI">
              <div className="dev-model-grid">
                <label className="dev-select-field">
                  <span>Model Detection (YOLO)</span>
                  <select
                    value={selectedYolo}
                    onChange={(event) => setSelectedYolo(event.target.value)}
                  >
                    {(aiModels.data?.yolo_models ?? []).map((m) => (
                      <option key={m.id} value={m.id}>{m.label}</option>
                    ))}
                  </select>
                </label>
                <label className="dev-select-field">
                  <span>Model Classification (CNN)</span>
                  <select
                    value={selectedCnn}
                    onChange={(event) => setSelectedCnn(event.target.value)}
                  >
                    {(aiModels.data?.cnn_models ?? []).map((m) => (
                      <option key={m.id} value={m.id}>{m.label}</option>
                    ))}
                  </select>
                </label>
              </div>
              <p className="dev-model-hint">
                Thiết bị: <strong>{aiModels.data?.device ?? 'auto'}</strong> · Cả 2 bản CNN đều hiệu chuẩn Label Smoothing (p / 0.90) và tự giải phóng model cũ khi đổi.
              </p>
            </div>
          )}

          {/* Vùng ảnh vuông tối đa 480×480 + bounding box bo tròn click được */}
          <div className="upload-square-wrap">
            <div
              className={`upload-box ai-upload-box upload-square-box ${preview ? 'has-preview' : ''} ${dragging ? 'dragging' : ''}`}
              onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
              onDragLeave={() => setDragging(false)}
              onDrop={onDrop}
            >
              {preview ? (
                <div className="upload-preview">
                  <div className={`prediction-image orientation-${imgOrientation}`}>
                    <img
                      src={preview}
                      alt="Ảnh món ăn đã chọn"
                      onLoad={(event) => {
                        const { naturalWidth, naturalHeight } = event.currentTarget;
                        if (naturalWidth > naturalHeight) setImgOrientation('landscape');
                        else if (naturalHeight > naturalWidth) setImgOrientation('portrait');
                        else setImgOrientation('square');
                      }}
                    />
                    {matchedDishPairs.map(({ instanceId, classKey, displayName, dish }) => {
                      const isFocused = selectedClassKey === null || selectedClassKey === classKey;
                      const isActive = selectedClassKey === classKey;
                      const labelRight = dish.box_percent.left + dish.box_percent.width > 75 || dish.box_percent.left > 60;
                      return (
                        <div
                          key={instanceId}
                          role="button"
                          tabIndex={0}
                          aria-label={`Chọn món ${displayName} (${dish.confidence}%)`}
                          aria-pressed={isActive}
                          className={`prediction-box ${isActive ? 'prediction-box--active' : ''} ${!isFocused ? 'prediction-box--dimmed' : ''}`}
                          style={{
                            left: `${dish.box_percent.left}%`,
                            top: `${dish.box_percent.top}%`,
                            width: `${dish.box_percent.width}%`,
                            height: `${dish.box_percent.height}%`,
                            borderColor: dish.color,
                            boxShadow: isActive ? `0 0 0 3px ${dish.color}55, 0 8px 20px rgba(0,0,0,0.28)` : undefined
                          }}
                          onClick={(event) => {
                            event.stopPropagation();
                            toggleClassSelection(classKey);
                          }}
                          onKeyDown={(event) => {
                            if (event.key === 'Enter' || event.key === ' ') {
                              event.preventDefault();
                              toggleClassSelection(classKey);
                            }
                          }}
                        >
                          <span
                            className={`prediction-label ${labelRight ? 'prediction-label--right' : ''}`}
                            style={{ backgroundColor: dish.color }}
                          >
                            {displayName} · {dish.confidence.toFixed(2)}%
                          </span>
                        </div>
                      );
                    })}
                  </div>
                </div>
              ) : (
                <>
                  <div className="upload-icon">📷</div>
                  <h2>Tải hoặc dán ảnh món ăn</h2>
                  <p>Kéo thả, chọn ảnh từ máy hoặc nhấn Ctrl+V / Cmd+V để dán ảnh</p>
                  <div className="upload-buttons">
                    <button
                      type="button"
                      className="button primary"
                      onClick={() => { if (inputRef.current) { inputRef.current.removeAttribute('capture'); inputRef.current.click(); } }}
                    >
                      Chọn ảnh từ máy
                    </button>
                    <button
                      type="button"
                      className="button"
                      onClick={() => { if (inputRef.current) { inputRef.current.setAttribute('capture', 'environment'); inputRef.current.click(); } }}
                    >
                      Chụp ảnh
                    </button>
                  </div>
                  <span className="upload-caption">JPG, PNG hoặc WebP · tối đa 10 MB · Hỗ trợ dán trực tiếp Ctrl+V / Cmd+V</span>
                </>
              )}
              <input
                ref={inputRef}
                className="sr-only"
                type="file"
                accept="image/*"
                aria-label="Chọn hoặc chụp ảnh món ăn"
                onChange={(event) => setImage(event.target.files?.[0])}
              />
            </div>

            {fileError && <p className="form-error" role="alert">{fileError}</p>}
            {file && (
              <div className="search-action-row">
                <button
                  type="button"
                  className="button primary search-submit"
                  disabled={search.isPending}
                  onClick={() => search.mutate(file)}
                >
                  {search.isPending ? 'Đang nhận diện món ăn...' : 'Tìm món ăn ✦'}
                </button>
                <button
                  type="button"
                  className="button search-change-btn"
                  disabled={search.isPending}
                  onClick={() => { setPreview(''); setFile(null); setSelectedClassKey(null); search.reset(); }}
                >
                  ✕ Đổi ảnh
                </button>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Cột phải: Toàn bộ khối Kết quả nhận diện song song ngay bên phải khung ảnh */}
      <div className="search-right-col">
        <section className="results-panel-card">
          {search.isPending ? (
            <div className="results-waiting-state">
              <div className="spinner" />
              <h3>Đang phân tích hình ảnh...</h3>
              <p>AI đang định vị và nhận diện tất cả các món ăn có trong ảnh của bạn.</p>
            </div>
          ) : search.error ? (
            <div role="alert" className="inline-state error-state">
              <p>{search.error instanceof ApiError && search.error.code === 'AI_UNAVAILABLE' ? 'AI đang bận, thử lại nhé.' : search.error.message}</p>
              <button className="button small" onClick={() => file && search.mutate(file)}>Thử lại</button>
            </div>
          ) : search.data ? (
            <>
              <div className="result-heading result-heading--panel">
                <div>
                  <span className="eyebrow">
                    KẾT QUẢ NHẬN DIỆN ({uniqueDishCount} MÓN{totalDetections > uniqueDishCount ? ` · ${totalDetections} PHẦN` : ''})
                  </span>
                  <h2>
                    {search.data.success && !search.data.require_retake
                      ? `Nhận diện thành công ${uniqueDishCount} món ăn.`
                      : search.data.message}
                  </h2>
                </div>
                {search.data.models_used && (
                  <span className="result-meta-pill">
                    {search.data.models_used.yolo_label} + {search.data.models_used.cnn_label} · {currentLatencyMs} ms
                  </span>
                )}
              </div>

              {!search.data.success || search.data.require_retake ? (
                <div className="inline-state">
                  <span className="state-icon">🧐</span>
                  <h3>Chưa nhận ra món ăn này</h3>
                  <p>{search.data.message}</p>
                </div>
              ) : (
                <>
                  <p className="results-interaction-hint">
                    💡 Bấm trực tiếp vào từng thẻ món bên dưới hoặc bất kỳ khung màu nào trên ảnh để lọc quán ăn tương ứng.
                  </p>
                  <div className="detected-cards-grid">
                    {uniqueDishCount > 1 && (
                      <button
                        type="button"
                        className={selectedClassKey === null ? 'detected-dish-card detected-dish-card--all active' : 'detected-dish-card detected-dish-card--all'}
                        onClick={() => setSelectedClassKey(null)}
                      >
                        <span className="detected-dish-dot" style={{ backgroundColor: '#16483d' }}>★</span>
                        <span className="detected-dish-body">
                          <strong>Tất cả món ({uniqueDishCount})</strong>
                          <small>Xem tổng hợp mọi quán phù hợp</small>
                        </span>
                      </button>
                    )}
                    {groupedDishes.map((group) => {
                      const isSelected = selectedClassKey === group.classKey;
                      const confText = group.confidences.map((c) => `${c.toFixed(2)}%`).join(', ');
                      return (
                        <button
                          type="button"
                          key={group.classKey}
                          className={isSelected ? 'detected-dish-card active' : 'detected-dish-card'}
                          style={{ borderColor: isSelected ? group.color : undefined }}
                          onClick={() => toggleClassSelection(group.classKey)}
                        >
                          <span
                            className="detected-dish-dot"
                            style={{ backgroundColor: group.color }}
                            title={`Phát hiện ${group.count} phần`}
                          >
                            {group.count}
                          </span>
                          <span className="detected-dish-body">
                            <strong>{group.displayName}</strong>
                            <small className="detected-dish-conf">{confText}</small>
                            <span className="detected-dish-source">{group.sourceModels[0]}</span>
                          </span>
                        </button>
                      );
                    })}
                  </div>
                  {foodCatalog.data && groupedDishes.some((group) => !group.food) && (
                    <p className="unmatched-note">Một số món AI nhận diện chưa có trong danh mục quán ăn của hệ thống.</p>
                  )}
                </>
              )}
            </>
          ) : (
            <div className="results-waiting-state">
              <span className="results-waiting-icon" aria-hidden="true">🍜</span>
              <span className="eyebrow">KẾT QUẢ NHẬN DIỆN</span>
              <h3>Sẵn sàng nhận diện món ăn</h3>
              <p>
                {file
                  ? 'Ảnh đã sẵn sàng ở khung bên trái. Nhấn nút "Tìm món ăn ✦" để AI phân tích toàn bộ các món trong ảnh.'
                  : 'Tải ảnh từ máy, kéo thả vào khung bên trái hoặc nhấn Ctrl+V / Cmd+V để dán ảnh trực tiếp, sau đó bấm "Tìm món ăn".'}
              </p>
              <div className="results-waiting-steps">
                <span>1. Tải hoặc dán ảnh</span>
                <span>2. Bấm Tìm món ăn</span>
                <span>3. Chọn món để xem quán</span>
              </div>
            </div>
          )}
        </section>
      </div>
    </div>

    {favoriteMutation.error && <p className="form-error" role="alert">{favoriteMutation.error.message}</p>}

    {/* Danh sách quán ăn gợi ý (hiển thị rộng rãi toàn trang ngay khi có kết quả) */}
    {search.data?.success && !search.data.require_retake && (
      <section className="instant-results instant-results--full">
        <div className="result-heading">
          <div>
            <span className="eyebrow">GỢI Ý QUÁN ĂN TẠI ĐÀ NẴNG</span>
            <h2>
              {activeGroup
                ? `Quán bán ${activeGroup.displayName}`
                : `Quán ngon cho ${uniqueDishCount} món đã nhận diện`}
            </h2>
          </div>
          {activeGroup?.food && (
            <Link className="text-link" to={`/restaurants?foodId=${activeGroup.food.id}`}>Xem tất cả quán →</Link>
          )}
        </div>

        {foodCatalog.isLoading || detailsLoading ? (
          <div className="ai-progress"><div className="spinner" /><span>Đang tìm quán bán phù hợp...</span></div>
        ) : foodCatalog.error ? (
          <p className="form-error" role="alert">{foodCatalog.error.message}</p>
        ) : detailsError ? (
          <p className="form-error" role="alert">{detailsError.message}</p>
        ) : displayedRestaurants.length ? (
          <div className="restaurant-grid">
            {displayedRestaurants.map((restaurant) => (
              <RestaurantCard
                key={restaurant.id}
                restaurant={restaurant}
                favorite={savedIds.has(restaurant.id)}
                onFavorite={(item) => {
                  if (!localStorage.getItem('dnfg_token')) { navigate('/login'); return; }
                  favoriteMutation.mutate(item);
                }}
              />
            ))}
          </div>
        ) : (
          <div className="inline-state">
            <p>{activeGroup && !activeGroup.food ? 'Món AI nhận diện chưa có trong danh mục quán ăn.' : 'Chưa tìm thấy quán phù hợp với món ăn này.'}</p>
          </div>
        )}
      </section>
    )}

    {/* Khung Lịch sử tìm kiếm dạng hình chữ nhật ngang (w-full, lưới 3-4 cột) */}
    <section className="history-panel history-panel--horizontal">
      <div className="history-title history-title--horizontal">
        <div className="history-title-left">
          <span aria-hidden="true">⏱</span>
          <h2>Lịch sử tìm kiếm</h2>
        </div>
        {localStorage.getItem('dnfg_token') && (
          <button
            className="text-button history-clear"
            disabled={clearHistory.isPending || !history.data?.length}
            onClick={() => clearHistory.mutate()}
          >
            Xóa lịch sử
          </button>
        )}
      </div>

      {localStorage.getItem('dnfg_token') ? (
        <>
          {clearHistory.error && <p className="form-error" role="alert">{clearHistory.error.message}</p>}
          <DataState loading={history.isLoading} error={history.error} empty={!history.data?.length} retry={() => void history.refetch()}>
            <div className="history-horizontal-grid">
              {history.data?.map((entry) => (
                <div className="history-card-item" key={entry.id}>
                  <span className="history-thumb">🍜</span>
                  <span className="history-card-text">
                    <strong>{entry.foods.map((food) => food.name).join(', ') || 'Ảnh món ăn'}</strong>
                    <small>{new Date(entry.createdAt).toLocaleDateString('vi-VN')}</small>
                  </span>
                </div>
              ))}
            </div>
          </DataState>
        </>
      ) : (
        <div className="history-login history-login--horizontal">
          <span>🔐</span>
          <p>Đăng nhập để lưu và xem lại những món bạn đã tìm kiếm bằng hình ảnh.</p>
          <Link className="text-link" to="/login">Đăng nhập ngay →</Link>
        </div>
      )}
    </section>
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
  const update = (key: string, value: string) => setParams((current) => { const next = new URLSearchParams(current); if (value) next.set(key, value); else next.delete(key); if (key !== 'page') next.delete('page'); return next; });
  return <div className="content-page catalog-page">
    <div className="catalog-hero-shell">
      <header className="catalog-header"><div><span className="catalog-kicker">ẨM THỰC ĐÀ NẴNG</span><h1>Món ngon địa phương</h1><p>Tìm món theo tên hoặc lựa chọn theo hương vị bạn đang thèm.</p></div><div className="catalog-header-stat"><strong>{query.data?.meta.total ?? 0}</strong><span>món trong danh mục</span></div></header>
      <section className="catalog-search-panel" aria-label="Tìm kiếm món ăn">
        <div className="catalog-search-row"><SearchBox value={search} onChange={(value) => { setSearch(value); update('q', value); }} placeholder="Tìm món ăn, ví dụ: mì Quảng..." /><span className="catalog-search-hint">Nhấn để tìm</span></div>
        <div className="category-pills catalog-pills"><button className={!category ? 'pill active' : 'pill'} onClick={() => update('category', '')}>Tất cả</button>{categories.map(([id, name]) => <button key={id} className={category === id ? 'pill active' : 'pill'} onClick={() => update('category', id)}>{name}</button>)}</div>
      </section>
    </div>
    <div className="catalog-results-heading"><div><strong>{query.data?.meta.total ?? 0} món</strong><span>{category ? `Trong danh mục ${categoryLabel(category as Food['category'])}` : 'Tất cả đặc sản'}</span></div><button type="button" className="catalog-view-all" onClick={() => setParams({})}>Xóa bộ lọc</button></div>
    {favoriteMutation.error && <p className="form-error" role="alert">{favoriteMutation.error.message}</p>}<DataState loading={query.isLoading} error={query.error} empty={!query.data?.items.length} retry={() => void query.refetch()}><div className="food-grid catalog-food-grid">{query.data?.items.map((food) => <FoodCard key={food.id} food={food} favorite={savedIds.has(food.id)} onFavorite={(item) => { if (!localStorage.getItem('dnfg_token')) { navigate('/login'); return; } favoriteMutation.mutate({ food: item, favorite: savedIds.has(item.id) }); }} />)}</div></DataState><Pagination page={page} total={query.data?.meta.total ?? 0} limit={12} onChange={(next) => update('page', String(next))} />
  </div>;
}

export function FoodDetailPage() {
  const id = Number(useParams().id);
  const query = useQuery({ queryKey: queryKeys.food(id), queryFn: () => getFood(id), enabled: Number.isInteger(id) && id > 0 });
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
  return <div className="content-page"><Link to="/foods" className="back-link">← Tất cả món ngon</Link>{favoriteMutation.error && <p className="form-error" role="alert">{favoriteMutation.error.message}</p>}<section className="detail-hero"><img src={food.imageUrl} alt={food.name} /><div><span className="eyebrow">{categoryLabel(food.category)}</span><h1>{food.name}</h1><p>{food.description}</p><span className="detail-price">{formatPrice(food.priceMin)} – {formatPrice(food.priceMax)}</span><button className="button" onClick={() => { if (!localStorage.getItem('dnfg_token')) { navigate('/login'); return; } favoriteMutation.mutate(saved); }}>{saved ? '♥ Đã yêu thích' : '♡ Thêm yêu thích'}</button></div></section><div className="section"><PageHeading title={`Quán bán ${food.name}`} description="Những địa chỉ để bạn thưởng thức món ngon này." /><DataState loading={query.isLoading} error={query.error} empty={!food.restaurants.length} retry={() => void query.refetch()}><div className="restaurant-grid">{food.restaurants.map((restaurant) => <RestaurantCard key={restaurant.id} restaurant={restaurant} />)}</div></DataState></div></div>;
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
  const update = (key: string, value: string) => setParams((current) => { const next = new URLSearchParams(current); if (value) next.set(key, value); else next.delete(key); if (key !== 'page') next.delete('page'); return next; });
  const favorites = useQuery({ queryKey: queryKeys.favorites, queryFn: getFavorites, enabled: Boolean(localStorage.getItem('dnfg_token')) });
  const client = useQueryClient();
  const navigate = useNavigate();
  const toggle = useMutation({
    mutationFn: ({ restaurant, isFavorite }: { restaurant: Restaurant; isFavorite: boolean }) => isFavorite ? removeFavorite('RESTAURANT', restaurant.id) : addFavorite({ targetType: 'RESTAURANT', targetId: restaurant.id }),
    onSuccess: () => void client.invalidateQueries({ queryKey: queryKeys.favorites })
  });
  const saved = new Set(favorites.data?.restaurants.map((item) => item.id) ?? []);
  return <div className="content-page catalog-page">
    <div className="catalog-hero-shell">
      <header className="catalog-header restaurant-catalog-header"><div><span className="catalog-kicker">ĂN GÌ HÔM NAY?</span><h1>Khám phá quán ăn</h1><p>Địa chỉ được chọn lọc, dễ tìm và phù hợp với ngân sách của bạn.</p></div><div className="catalog-header-stat"><strong>{query.data?.meta.total ?? 0}</strong><span>quán đang hiển thị</span></div></header>
      <section className="catalog-search-panel restaurant-search-panel" aria-label="Tìm kiếm quán ăn">
        <div className="catalog-search-row"><SearchBox value={search} onChange={(value) => { setSearch(value); update('q', value); }} placeholder="Tên quán, món ăn hoặc khu vực..." /></div>
        <div className="catalog-filter-row"><label>Quận<select aria-label="Lọc theo quận" value={district} onChange={(event) => update('district', event.target.value)}><option value="">Tất cả quận</option>{['Hải Châu', 'Sơn Trà', 'Ngũ Hành Sơn', 'Thanh Khê', 'Liên Chiểu', 'Cẩm Lệ'].map((value) => <option key={value}>{value}</option>)}</select></label><label>Giá<select aria-label="Lọc theo mức giá" value={priceLevel ?? ''} onChange={(event) => update('priceLevel', event.target.value)}><option value="">Mọi mức giá</option><option value="1">Bình dân</option><option value="2">Vừa phải</option><option value="3">Cao cấp</option></select></label><label>Sắp xếp<select aria-label="Sắp xếp quán" value={sort} onChange={(event) => update('sort', event.target.value)}><option value="rating">Đánh giá cao</option><option value="new">Mới nhất</option></select></label><button type="button" className="catalog-clear" onClick={() => setParams({})}>Xóa bộ lọc</button></div>
      </section>
    </div>
    <div className="catalog-results-heading"><div><strong>{query.data?.meta.total ?? 0} quán</strong><span>{district ? `Khu vực ${district}` : 'Toàn thành phố Đà Nẵng'}</span></div></div>
    {toggle.error && <p className="form-error" role="alert">{toggle.error.message}</p>}<DataState loading={query.isLoading} error={query.error} empty={!query.data?.items.length} retry={() => void query.refetch()}><div className="restaurant-grid catalog-restaurant-grid">{query.data?.items.map((restaurant) => <RestaurantCard key={restaurant.id} restaurant={restaurant} favorite={saved.has(restaurant.id)} onFavorite={(item) => { if (!localStorage.getItem('dnfg_token')) { navigate('/login'); return; } toggle.mutate({ restaurant: item, isFavorite: saved.has(item.id) }); }} />)}</div></DataState><Pagination page={page} total={query.data?.meta.total ?? 0} limit={12} onChange={(next) => update('page', String(next))} />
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
  const first = query.data?.items[0];
  const rest = query.data?.items.slice(1) ?? [];
  return <div className="content-page magazine-page">
    <header className="magazine-masthead"><div><span>DN · ẨM THỰC & DU LỊCH</span><strong>Đà Nẵng Journal</strong></div><small>Bản tin địa phương · số mới mỗi tuần</small></header>
    <section className="magazine-heading"><span className="catalog-kicker">CẨM NANG ĐỊA PHƯƠNG</span><h1>Chuyện ngon Đà Nẵng</h1><p>Những câu chuyện, địa điểm và bí kíp ăn ngon của thành phố biển.</p></section>
    <DataState loading={query.isLoading} error={query.error} empty={!query.data?.items.length} retry={() => void query.refetch()}>
      {first && <section className="magazine-lead">
        <Link className="magazine-lead-image" to={`/articles/${first.slug}`}><img src={first.coverUrl} alt={first.title} /></Link>
        <div className="magazine-lead-copy"><span>BÀI NỔI BẬT</span><Link to={`/articles/${first.slug}`}><h2>{first.title}</h2></Link><p>{first.summary}</p><Link className="magazine-read-link" to={`/articles/${first.slug}`}>Đọc chuyên mục <b>→</b></Link></div>
      </section>}
      <div className="magazine-section-rule"><strong>TIN MỚI</strong><span /></div>
      <div className="magazine-grid">{rest.map((article, index) => <Link className={`magazine-story ${index === 0 ? 'magazine-story-feature' : ''}`} to={`/articles/${article.slug}`} key={article.id}><img src={article.coverUrl} alt={article.title} loading="lazy" /><div><span>CẨM NANG ĐÀ NẴNG</span><h3>{article.title}</h3><p>{article.summary}</p><small>Đọc tiếp →</small></div></Link>)}</div>
    </DataState>
    <Pagination page={page} total={query.data?.meta.total ?? 0} limit={9} onChange={setPage} />
  </div>;
}

export function ArticleDetailPage() {
  const slug = useParams().slug ?? '';
  const query = useQuery({ queryKey: queryKeys.article(slug), queryFn: () => getArticle(slug), enabled: Boolean(slug) });
  if (!query.data) return <div className="content-page"><DataState loading={query.isLoading} error={query.error} empty={!query.isLoading && !query.error} retry={() => void query.refetch()}><></></DataState></div>;
  const article = query.data;
  return <article className="article-detail magazine-article">
    <Link to="/articles" className="back-link magazine-back">← Cẩm nang</Link>
    <header className="magazine-article-header"><span className="catalog-kicker">ẨM THỰC · ĐÀ NẴNG</span><h1>{article.title}</h1><p className="article-summary">{article.summary}</p><div className="magazine-byline"><span>Đà Nẵng Journal</span><i /><span>{article.publishedAt ? new Date(article.publishedAt).toLocaleDateString('vi-VN', { day: 'numeric', month: 'long', year: 'numeric' }) : 'Tin địa phương'}</span></div></header>
    {article.coverUrl && <figure className="magazine-cover"><img className="article-cover" src={article.coverUrl} alt={article.title} /><figcaption>Hình ảnh minh họa cho câu chuyện · Đà Nẵng Journal</figcaption></figure>}
    <div className="magazine-reading-layout"><aside className="magazine-share"><strong>CHIA SẺ</strong><button aria-label="Chia sẻ bài viết" onClick={() => void navigator.clipboard?.writeText(window.location.href)}>↗</button></aside><div className="markdown-body"><ReactMarkdown rehypePlugins={[rehypeSanitize]}>{article.content}</ReactMarkdown></div></div>
  </article>;
}

function formatPrice(value: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(value)}đ`;
}
