import { useEffect, useMemo, useState, type FormEvent, type ReactNode } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  clearSearchHistory, generateItinerary, getFavorites, getItineraries,
  getItinerary, getSearchHistory, login, register, removeFavorite
} from '../api/endpoints';
import { ApiError, saveToken } from '../api/http';
import { queryKeys } from '../api/queryKeys';
import type { Itinerary, ItineraryStop } from '../api/types';
import {
  DataState, Form, FormMessage, MapPanel, PageHeading,
  RestaurantCard, StarRating
} from '../components/Shared';

function AuthShowcaseLayout({
  heroTitle,
  heroDesc,
  title,
  subtitle,
  switchPrompt,
  switchLabel,
  switchLinkText,
  switchTo,
  children,
}: {
  heroTitle: string;
  heroDesc: string;
  title: string;
  subtitle: string;
  switchPrompt: string;
  switchLabel: string;
  switchLinkText: string;
  switchTo: string;
  children: ReactNode;
}) {
  return (
    <section className="login-shell">
      <div className="login-top-bar">
        <Link className="login-back-link" to="/">← Quay lại Khám phá Đà Nẵng</Link>
        <span className="login-live-pill"><span className="login-live-dot" aria-hidden="true" />Rất nhiều quán ngon bản địa đang chờ bạn</span>
      </div>

      <div className="login-card">
        <div className="login-hero">
          <div className="login-hero-content">
            <span className="login-hero-badge">🔥 CẨM NANG CHUẨN VỊ 100% NGƯỜI BẢN ĐỊA</span>
            <h2>{heroTitle}</h2>
            <p className="login-hero-desc">{heroDesc}</p>
          </div>

          <div className="login-benefits-block">
            <span className="login-benefits-heading">LỢI ÍCH THÀNH VIÊN ĐỘC QUYỀN</span>
            <div className="login-benefits-grid">
              <div className="login-benefit-card">
                <span className="login-benefit-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z" />
                  </svg>
                </span>
                <h3>Lưu quán yêu thích</h3>
                <p>Đánh dấu quán ruột, xem nhanh mọi lúc khi cần.</p>
              </div>
              <div className="login-benefit-card">
                <span className="login-benefit-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <line x1="4" y1="21" x2="4" y2="14" />
                    <line x1="4" y1="10" x2="4" y2="3" />
                    <line x1="12" y1="21" x2="12" y2="12" />
                    <line x1="12" y1="8" x2="12" y2="3" />
                    <line x1="20" y1="21" x2="20" y2="16" />
                    <line x1="20" y1="12" x2="20" y2="3" />
                    <line x1="1" y1="14" x2="7" y2="14" />
                    <line x1="9" y1="8" x2="15" y2="8" />
                    <line x1="17" y1="16" x2="23" y2="16" />
                  </svg>
                </span>
                <h3>Cá nhân hoá vị giác</h3>
                <p>Gợi ý món ngon hợp khẩu vị và sở thích riêng.</p>
              </div>
              <div className="login-benefit-card">
                <span className="login-benefit-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <circle cx="6" cy="19" r="3" />
                    <path d="M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15" />
                    <circle cx="18" cy="5" r="3" />
                  </svg>
                </span>
                <h3>Lộ trình 24 giờ</h3>
                <p>Xuất lịch trình ăn sáng - trưa - xế - tối tối ưu tuyến đường.</p>
              </div>
            </div>

            <div className="login-social-proof">
              <div className="login-avatars" aria-hidden="true">
                <img src="https://images.unsplash.com/photo-1555939594-58d7cb561ad1?auto=format&fit=crop&w=100&q=80" alt="" />
                <img src="https://images.unsplash.com/photo-1504674900247-0877df9cc836?auto=format&fit=crop&w=100&q=80" alt="" />
                <img src="https://images.unsplash.com/photo-1546069901-ba9599a7e63c?auto=format&fit=crop&w=100&q=80" alt="" />
              </div>
              <span>Rất nhiều tín đồ ẩm thực đã đồng hành cùng cẩm nang</span>
            </div>
          </div>
        </div>

        <div className="login-panel">
          <div className="login-brand">
            <span className="login-brand-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M3 2v7c0 1.1.9 2 2 2h4a2 2 0 0 0 2-2V2" />
                <path d="M7 2v20" />
                <path d="M21 15V2v0a5 5 0 0 0-5 5v6c0 1.1.9 2 2 2h3Zm0 0v7" />
              </svg>
            </span>
            <div>
              <strong>DaNang</strong>
              <span>FOOD GUIDE</span>
            </div>
          </div>

          <h1>{title}</h1>
          <p className="login-subtitle">{subtitle}</p>

          {children}

          <div className="login-register-box">
            <p>{switchPrompt}</p>
            <p className="login-register-cta">
              {switchLabel} <Link to={switchTo}>{switchLinkText}</Link>
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}

function PasswordInput({
  autoComplete,
  placeholder,
  minLength,
}: {
  autoComplete: string;
  placeholder: string;
  minLength?: number;
}) {
  const [showPassword, setShowPassword] = useState(false);
  return (
    <label className="login-field">
      <span>Mật khẩu <em aria-hidden="true">*</em></span>
      <div className="login-input-wrap">
        <span className="login-input-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
            <rect x="3" y="11" width="18" height="11" rx="2" ry="2" />
            <path d="M7 11V7a5 5 0 0 1 10 0v4" />
          </svg>
        </span>
        <input
          name="password"
          type={showPassword ? 'text' : 'password'}
          autoComplete={autoComplete}
          placeholder={placeholder}
          minLength={minLength}
          required
        />
        <button
          type="button"
          className="login-eye-btn"
          onClick={() => setShowPassword((prev) => !prev)}
          aria-label={showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
        >
          {showPassword ? (
            <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
              <path d="M9.88 9.88a3 3 0 1 0 4.24 4.24" />
              <path d="M10.73 5.08A10.43 10.43 0 0 1 12 5c7 0 10 7 10 7a13.16 13.16 0 0 1-1.67 2.68" />
              <path d="M6.61 6.61A13.526 13.526 0 0 0 2 12s3 7 10 7a9.74 9.74 0 0 0 5.39-1.61" />
              <line x1="2" y1="2" x2="22" y2="22" />
            </svg>
          ) : (
            <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
              <path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z" />
              <circle cx="12" cy="12" r="3" />
            </svg>
          )}
        </button>
      </div>
    </label>
  );
}

export function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const client = useQueryClient();
  const state = location.state;
  const redirectTo = state && typeof state === 'object' && 'from' in state && typeof state.from === 'string' ? state.from : '/';
  const itineraryPrompt = redirectTo === '/itinerary';
  const [message, setMessage] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const mutation = useMutation({
    mutationFn: login,
    onSuccess: ({ token, user }) => {
      saveToken(token);
      client.setQueryData(queryKeys.me, user);
      navigate(redirectTo, { replace: true });
    }
  });
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setMessage('');
    mutation.mutate({ email: String(form.get('email')), password: String(form.get('password')) });
  };

  return (
    <section className="login-shell">
      <div className="login-top-bar">
        <Link className="login-back-link" to="/">← Quay lại Khám phá Đà Nẵng</Link>
        <span className="login-live-pill"><span className="login-live-dot" aria-hidden="true" />Rất nhiều quán ngon bản địa đang chờ bạn</span>
      </div>

      <div className="login-card">
        <div className="login-hero">
          <div className="login-hero-content">
            <span className="login-hero-badge">🔥 CẨM NANG CHUẨN VỊ 100% NGƯỜI BẢN ĐỊA</span>
            <h2>Chào mừng bạn quay lại với ẩm thực Đà Nẵng!</h2>
            <p className="login-hero-desc">
              Hương thơm nước lèo mì Quảng bốc khói, tiếng xèo giòn tan góc chợ Cồn và những hàng hải sản lộng gió biển Mỹ Khê đang đợi bạn tiếp tục hành trình.
            </p>
          </div>

          <div className="login-benefits-block">
            <span className="login-benefits-heading">LỢI ÍCH THÀNH VIÊN ĐỘC QUYỀN</span>
            <div className="login-benefits-grid">
              <div className="login-benefit-card">
                <span className="login-benefit-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z" />
                  </svg>
                </span>
                <h3>Lưu quán yêu thích</h3>
                <p>Đánh dấu quán ruột, xem nhanh mọi lúc khi cần.</p>
              </div>
              <div className="login-benefit-card">
                <span className="login-benefit-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <line x1="4" y1="21" x2="4" y2="14" />
                    <line x1="4" y1="10" x2="4" y2="3" />
                    <line x1="12" y1="21" x2="12" y2="12" />
                    <line x1="12" y1="8" x2="12" y2="3" />
                    <line x1="20" y1="21" x2="20" y2="16" />
                    <line x1="20" y1="12" x2="20" y2="3" />
                    <line x1="1" y1="14" x2="7" y2="14" />
                    <line x1="9" y1="8" x2="15" y2="8" />
                    <line x1="17" y1="16" x2="23" y2="16" />
                  </svg>
                </span>
                <h3>Nhận diện Món ăn</h3>
                <p>Tìm được món ngon theo hình ảnh</p>
              </div>
              <div className="login-benefit-card">
                <span className="login-benefit-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <circle cx="6" cy="19" r="3" />
                    <path d="M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15" />
                    <circle cx="18" cy="5" r="3" />
                  </svg>
                </span>
                <h3>Lộ trình 24 giờ</h3>
                <p>Xuất lịch trình ăn sáng - trưa - xế - tối tối ưu tuyến đường.</p>
              </div>
            </div>

            <div className="login-social-proof">
              <div className="login-avatars" aria-hidden="true">
                <img src="https://images.unsplash.com/photo-1555939594-58d7cb561ad1?auto=format&fit=crop&w=100&q=80" alt="" />
                <img src="https://images.unsplash.com/photo-1504674900247-0877df9cc836?auto=format&fit=crop&w=100&q=80" alt="" />
                <img src="https://images.unsplash.com/photo-1546069901-ba9599a7e63c?auto=format&fit=crop&w=100&q=80" alt="" />
              </div>
              <span>Rất nhiều tín đồ ẩm thực đã đồng hành cùng cẩm nang</span>
            </div>
          </div>
        </div>

        <div className="login-panel">
          <div className="login-brand">
            <span className="login-brand-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M3 2v7c0 1.1.9 2 2 2h4a2 2 0 0 0 2-2V2" />
                <path d="M7 2v20" />
                <path d="M21 15V2v0a5 5 0 0 0-5 5v6c0 1.1.9 2 2 2h3Zm0 0v7" />
              </svg>
            </span>
            <div>
              <strong>DaNang</strong>
              <span>FOOD GUIDE</span>
            </div>
          </div>

          <h1>Đăng nhập tài khoản</h1>
          <p className="login-subtitle">
            {itineraryPrompt
              ? 'Đăng nhập để mở khoá lộ trình cá nhân và bộ sưu tập quán ngon đã lưu.'
              : 'Đăng nhập để mở khoá lộ trình cá nhân và bộ sưu tập quán ngon đã lưu.'}
          </p>

          <Form onSubmit={submit}>
            <label className="login-field">
              <span>Email <em aria-hidden="true">*</em></span>
              <div className="login-input-wrap">
                <span className="login-input-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                    <rect x="2" y="4" width="20" height="16" rx="2" />
                    <path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7" />
                  </svg>
                </span>
                <input name="email" type="email" autoComplete="email" placeholder="ban@email.com" required />
              </div>
            </label>

            <label className="login-field">
              <span>Mật khẩu <em aria-hidden="true">*</em></span>
              <div className="login-input-wrap">
                <span className="login-input-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                    <rect x="3" y="11" width="18" height="11" rx="2" ry="2" />
                    <path d="M7 11V7a5 5 0 0 1 10 0v4" />
                  </svg>
                </span>
                <input
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  placeholder="••••••••"
                  required
                />
                <button
                  type="button"
                  className="login-eye-btn"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
                >
                  {showPassword ? (
                    <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                      <path d="M9.88 9.88a3 3 0 1 0 4.24 4.24" />
                      <path d="M10.73 5.08A10.43 10.43 0 0 1 12 5c7 0 10 7 10 7a13.16 13.16 0 0 1-1.67 2.68" />
                      <path d="M6.61 6.61A13.526 13.526 0 0 0 2 12s3 7 10 7a9.74 9.74 0 0 0 5.39-1.61" />
                      <line x1="2" y1="2" x2="22" y2="22" />
                    </svg>
                  ) : (
                    <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                      <path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z" />
                      <circle cx="12" cy="12" r="3" />
                    </svg>
                  )}
                </button>
              </div>
            </label>

            <div className="login-options-row">
              <label className="login-remember">
                <input type="checkbox" defaultChecked />
                <span>Ghi nhớ đăng nhập</span>
              </label>
            </div>

            <FormMessage message={message || mutation.error?.message || ''} />

            <button className="login-submit-btn" disabled={mutation.isPending}>
              {mutation.isPending ? 'Đang đăng nhập...' : 'Đăng nhập ngay →'}
            </button>
          </Form>

          <div className="login-register-box">
            <p>Bạn là du khách mới hay người yêu ẩm thực?</p>
            <p className="login-register-cta">
              Chưa có tài khoản? <Link to="/register">Đăng ký miễn phí ngay →</Link>
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}

export function RegisterPage() {
  const navigate = useNavigate();
  const client = useQueryClient();
  const mutation = useMutation({
    mutationFn: register,
    onSuccess: ({ token, user }) => {
      saveToken(token);
      client.setQueryData(queryKeys.me, user);
      navigate('/', { replace: true });
    }
  });
  const [passwordError, setPasswordError] = useState('');
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const password = String(form.get('password'));
    if (password.length < 8) { setPasswordError('Mật khẩu cần có ít nhất 8 ký tự.'); return; }
    setPasswordError('');
    mutation.mutate({ email: String(form.get('email')), name: String(form.get('name')), password });
  };

  return (
    <AuthShowcaseLayout
      heroTitle="Bắt đầu hành trình khám phá ẩm thực Đà Nẵng!"
      heroDesc="Tạo tài khoản miễn phí để lưu quán ngon yêu thích, nhận gợi ý món chuẩn vị bản địa và xây dựng lộ trình ăn uống trọn vẹn."
      title="Tạo tài khoản mới"
      subtitle="Đăng ký miễn phí để lưu quán ruột và tạo lộ trình khám phá ẩm thực Đà Nẵng."
      switchPrompt="Bạn đã đồng hành cùng DaNang Food Guide?"
      switchLabel="Đã có tài khoản?"
      switchLinkText="Đăng nhập ngay →"
      switchTo="/login"
    >
      <Form onSubmit={submit}>
        <label className="login-field">
          <span>Tên của bạn <em aria-hidden="true">*</em></span>
          <div className="login-input-wrap">
            <span className="login-input-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
                <circle cx="12" cy="7" r="4" />
              </svg>
            </span>
            <input name="name" autoComplete="name" placeholder="Nguyễn An" required />
          </div>
        </label>

        <label className="login-field">
          <span>Email <em aria-hidden="true">*</em></span>
          <div className="login-input-wrap">
            <span className="login-input-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                <rect x="2" y="4" width="20" height="16" rx="2" />
                <path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7" />
              </svg>
            </span>
            <input name="email" type="email" autoComplete="email" placeholder="ban@email.com" required />
          </div>
        </label>

        <PasswordInput autoComplete="new-password" placeholder="Ít nhất 8 ký tự" minLength={8} />

        <FormMessage message={passwordError || mutation.error?.message || ''} />

        <button className="login-submit-btn" disabled={mutation.isPending}>
          {mutation.isPending ? 'Đang tạo tài khoản...' : 'Tạo tài khoản ngay →'}
        </button>
      </Form>
    </AuthShowcaseLayout>
  );
}

export function FavoritesPage() {
  const [tab, setTab] = useState<'foods' | 'restaurants' | 'history'>('foods');
  const client = useQueryClient();
  const favorites = useQuery({ queryKey: queryKeys.favorites, queryFn: getFavorites });
  const history = useQuery({ queryKey: queryKeys.history, queryFn: getSearchHistory, enabled: tab === 'history' });
  const clear = useMutation({ mutationFn: clearSearchHistory, onSuccess: () => void client.invalidateQueries({ queryKey: queryKeys.history }) });
  const remove = useMutation({
    mutationFn: ({ type, id }: { type: 'FOOD' | 'RESTAURANT'; id: number }) => removeFavorite(type, id),
    onSuccess: () => void client.invalidateQueries({ queryKey: queryKeys.favorites })
  });
  return <div className="content-page"><PageHeading eyebrow="Dành riêng cho bạn" title="Món ngon đã lưu" description="Những điều bạn muốn quay lại khám phá." /><div className="tabs"><button className={tab === 'foods' ? 'tab active' : 'tab'} onClick={() => setTab('foods')}>Món yêu thích</button><button className={tab === 'restaurants' ? 'tab active' : 'tab'} onClick={() => setTab('restaurants')}>Quán yêu thích</button><button className={tab === 'history' ? 'tab active' : 'tab'} onClick={() => setTab('history')}>Lịch sử tìm kiếm</button></div>
    {remove.error && <p className="form-error" role="alert">{remove.error.message}</p>}
    {tab === 'foods' && <DataState loading={favorites.isLoading} error={favorites.error} empty={!favorites.data?.foods.length} retry={() => void favorites.refetch()}><div className="figma-collections-grid">{favorites.data?.foods.map((food) => <article className="figma-collection-card figma-list-card" key={food.id}><FoodLink food={food} /><button className="heart figma-card-heart active" aria-label={`Bỏ lưu ${food.name}`} onClick={() => remove.mutate({ type: 'FOOD', id: food.id })}>♥</button></article>)}</div></DataState>}
    {tab === 'restaurants' && <DataState loading={favorites.isLoading} error={favorites.error} empty={!favorites.data?.restaurants.length} retry={() => void favorites.refetch()}><div className="figma-collections-grid">{favorites.data?.restaurants.map((restaurant) => <RestaurantCard key={restaurant.id} restaurant={restaurant} favorite={true} onFavorite={() => remove.mutate({ type: 'RESTAURANT', id: restaurant.id })} />)}</div></DataState>}
    {tab === 'history' && <><div className="history-actions"><span>Lần tìm kiếm gần đây</span><button className="text-button" disabled={clear.isPending || !history.data?.length} onClick={() => clear.mutate()}>Xóa lịch sử</button></div>{clear.error && <p className="form-error" role="alert">{clear.error.message}</p>}<DataState loading={history.isLoading} error={history.error} empty={!history.data?.length} retry={() => void history.refetch()}><div className="history-list">{history.data?.map((entry) => <div className="history-row" key={entry.id}><span className="history-thumb">🍜</span><span><strong>{entry.foods.map((food) => food.name).join(', ') || 'Món ăn chưa nhận diện'}</strong><small>{new Date(entry.createdAt).toLocaleString('vi-VN')}</small></span></div>)}</div></DataState></>}
  </div>;
}

function FoodLink({ food }: { food: { id: number; name: string; imageUrl: string } }) {
  return (
    <Link className="figma-card-link" to={`/foods/${food.id}`}>
      <img src={food.imageUrl} alt={food.name} loading="lazy" />
      <span className="figma-collection-arrow" aria-hidden="true">↗</span>
      <div className="figma-collection-body">
        <h3>{food.name}</h3>
        <span>Xem chi tiết món →</span>
      </div>
    </Link>
  );
}

const slots: Record<ItineraryStop['slot'], { label: string; time: string; emoji: string }> = {
  breakfast: { label: 'Sáng', time: '06:00 – 09:00', emoji: '🌤️' },
  lunch: { label: 'Trưa', time: '11:00 – 13:00', emoji: '☀️' },
  snack: { label: 'Xế', time: '15:00 – 17:00', emoji: '🍵' },
  dinner: { label: 'Tối', time: '18:00 – 21:00', emoji: '🌙' }
};
const slotOrder: ItineraryStop['slot'][] = ['breakfast', 'lunch', 'snack', 'dinner'];

export function ItineraryPage() {
  const client = useQueryClient();
  const [activeId, setActiveId] = useState<number | null>(null);
  const [generated, setGenerated] = useState<Itinerary | null>(null);
  const [progress, setProgress] = useState(0);
  const history = useQuery({ queryKey: queryKeys.itineraries, queryFn: getItineraries });
  const favorites = useQuery({ queryKey: queryKeys.favorites, queryFn: getFavorites });
  const searchHistory = useQuery({ queryKey: queryKeys.history, queryFn: getSearchHistory });
  const selected = useQuery({
    queryKey: queryKeys.itinerary(activeId ?? 0),
    queryFn: () => getItinerary(activeId ?? 0),
    enabled: activeId !== null && activeId !== generated?.id
  });
  const generate = useMutation({
    mutationFn: generateItinerary,
    onMutate: () => setProgress(0),
    onSuccess: (itinerary) => {
      setGenerated(itinerary);
      setActiveId(itinerary.id);
      void client.invalidateQueries({ queryKey: queryKeys.itineraries });
    }
  });
  useEffect(() => {
    if (!generate.isPending) return;
    const timer = window.setInterval(() => setProgress((current) => Math.min(current + 1, 15)), 1000);
    return () => window.clearInterval(timer);
  }, [generate.isPending]);
  const itinerary = generated?.id === activeId ? generated : selected.data;
  const sortedPlan = useMemo(() => itinerary?.plan.slice().sort((a, b) => slotOrder.indexOf(a.slot) - slotOrder.indexOf(b.slot)) ?? [], [itinerary]);
  const markers = useMemo(() => sortedPlan.map((stop, index) => ({
    lat: stop.restaurant.lat, lng: stop.restaurant.lng, label: stop.restaurant.name,
    address: stop.restaurant.address, order: index + 1
  })), [sortedPlan]);
  const noPreferences = !favorites.data?.foods.length && !favorites.data?.restaurants.length && !searchHistory.data?.length;
  const create = () => { setGenerated(null); setActiveId(null); generate.mutate({}); };
  return <div className="content-page"><PageHeading eyebrow="Lịch trình ẩm thực" title="Một ngày ăn ngon ở Đà Nẵng" description="Lộ trình riêng với những món ngon và quán ăn địa phương." action={<button className="button primary" onClick={create} disabled={generate.isPending}>{generate.isPending ? 'Đang tạo...' : itinerary ? '↻ Tạo lại' : '✦ Tạo lộ trình hôm nay'}</button>} />
    {noPreferences && <div className="hint-banner"><span>💡</span><p>Thêm món yêu thích, đánh giá quán hoặc tìm món bằng ảnh để gợi ý ngày càng hợp gu hơn nhé.</p></div>}
    {generate.isPending && <div className="generating-card"><div className="spinner" /><div><strong>Đang chuẩn bị hành trình ngon lành...</strong><p>Chúng mình đang chọn quán, cân đối thời gian và sắp xếp lộ trình. Thường mất khoảng 15 giây.</p><div className="progress-track"><span style={{ width: `${Math.min(progress / 15 * 100, 95)}%` }} /></div></div></div>}
    {generate.error && <div className="inline-state error-state" role="alert"><p>{generate.error instanceof ApiError && generate.error.status === 429 ? 'Bạn tạo quá nhiều, thử lại sau nhé.' : generate.error.message}</p><button className="button small" onClick={() => generate.mutate({})}>Thử lại</button></div>}
    {itinerary && <><div className="itinerary-date"><span>{new Date(`${itinerary.date}T00:00:00`).toLocaleDateString('vi-VN', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}</span></div><div className="itinerary-layout"><div className="timeline">{sortedPlan.map((stop, index) => <StopCard key={`${stop.slot}-${stop.restaurant.id}`} stop={stop} order={index + 1} fallback={itinerary.source === 'FALLBACK'} />)}</div>{markers.length > 0 && <div className="itinerary-map"><MapPanel markers={markers} polyline /><p>Hành trình các quán theo thứ tự ghé thăm</p></div>}</div></>}
    {!itinerary && !generate.isPending && !generate.error && <div className="itinerary-intro"><div className="itinerary-illustration">🗺️</div><h2>Sẵn sàng cho một ngày thật ngon?</h2><p>Để chúng mình chọn món ngon, quán thú vị và nối thành một hành trình vừa vặn.</p><button className="button primary" onClick={create}>Tạo lộ trình hôm nay ✦</button></div>}
    <section className="previous-trips"><div className="section-title"><div><span className="eyebrow">Những chuyến đi trước</span><h2>Lộ trình đã tạo</h2></div></div><DataState loading={history.isLoading} error={history.error} empty={!history.data?.length} retry={() => void history.refetch()}><div className="trip-list">{history.data?.map((trip) => <button key={trip.id} className={activeId === trip.id ? 'trip-item active' : 'trip-item'} onClick={() => { setGenerated(null); setActiveId(trip.id); }}><span className="trip-emoji">🍜</span><span><strong>{new Date(`${trip.date}T00:00:00`).toLocaleDateString('vi-VN', { day: 'numeric', month: 'long' })}</strong><small>{trip.plan.length} điểm dừng · {trip.source === 'FALLBACK' ? 'Gợi ý theo đánh giá' : 'Gợi ý AI'}</small></span><span>→</span></button>)}</div></DataState></section>
  </div>;
}

function StopCard({ stop, order, fallback }: { stop: ItineraryStop; order: number; fallback: boolean }) {
  const slot = slots[stop.slot];
  return <article className="stop-card"><div className="stop-marker">{order}</div><div className="stop-content"><div className="stop-header"><span>{slot.emoji} {slot.label}</span><small>{slot.time}</small></div>{fallback && <span className="fallback-badge">Gợi ý theo đánh giá</span>}<Link to={`/restaurants/${stop.restaurant.id}`} className="stop-restaurant"><img src={stop.restaurant.imageUrl} alt={stop.restaurant.name} /><span><strong>{stop.restaurant.name}</strong><small>{stop.restaurant.address}</small></span><span className="stop-arrow">↗</span></Link><div className="stop-details">{stop.food && <span>🍲 {stop.food.name}</span>}<span>{'₫'.repeat(stop.restaurant.priceLevel)}</span><StarRating rating={stop.restaurant.ratingAvg} size="small" /></div><p className="stop-reason">“{stop.reason}”</p><a className="text-link" target="_blank" rel="noreferrer" href={`https://www.openstreetmap.org/directions?to=${stop.restaurant.lat},${stop.restaurant.lng}`}>Chỉ đường →</a></div></article>;
}
