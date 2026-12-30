import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  clearSearchHistory, deleteAllItineraries, deleteItinerary, generateItinerary,
  getAddressSuggestions, getFavorites, getItineraries, getItinerary, getSearchHistory, login, register,
  removeFavorite
} from '../api/endpoints';
import { ApiError, saveToken } from '../api/http';
import { queryKeys } from '../api/queryKeys';
import type { AddressSuggestion, Itinerary, ItineraryStop, OSMItineraryRestaurant } from '../api/types';
import {
  AuthLayout, ConfirmModal, DataState, Form, FormField, FormMessage, MapPanel,
  PageHeading, RestaurantCard, StarRating
} from '../components/Shared';
import { googleMapsDirectionsUrl, googleMapsPlaceUrl } from '../components/helpers';

export function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const client = useQueryClient();
  const state = location.state;
  const redirectTo = state && typeof state === 'object' && 'from' in state && typeof state.from === 'string' ? state.from : '/';
  const itineraryPrompt = redirectTo === '/itinerary';
  const [message, setMessage] = useState('');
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
  return <AuthLayout
    title="Chào mừng bạn trở lại"
    subtitle={itineraryPrompt ? 'Đăng nhập để tạo lộ trình ẩm thực dành riêng cho bạn.' : 'Đăng nhập để lưu lại những khám phá ngon lành.'}
    imageUrl="https://images.unsplash.com/photo-1641440615059-42c8ed3af8c8?auto=format&fit=crop&w=1000&q=85"
    artTitle={<>Mỗi bữa ăn<br />là một kỷ niệm.</>}
    artSubtitle="Hương vị Đà Nẵng mộc mạc, đậm đà từ bữa cơm đến hàng quán quen."
  ><Form onSubmit={submit}><FormField label="Email"><input name="email" type="email" autoComplete="email" placeholder="ban@email.com" required /></FormField><FormField label="Mật khẩu"><input name="password" type="password" autoComplete="current-password" placeholder="Nhập mật khẩu" required /></FormField><FormMessage message={message || mutation.error?.message || ''} /><button className="button primary full-button" disabled={mutation.isPending}>{mutation.isPending ? 'Đang đăng nhập...' : 'Đăng nhập'}</button></Form><p className="auth-switch">Chưa có tài khoản? <Link to="/register">Đăng ký miễn phí</Link></p></AuthLayout>;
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
  return <AuthLayout
    title="Tạo tài khoản mới"
    subtitle="Bắt đầu hành trình khám phá ẩm thực Đà Nẵng."
    imageUrl="https://images.unsplash.com/photo-1715925717150-2a6d181d8846?auto=format&fit=crop&w=1000&q=85"
    artTitle={<>Bắt đầu hành trình<br />ẩm thực Đà Thành.</>}
    artSubtitle="Lưu quán ngon, nhận diện món qua ảnh và tự tạo lộ trình ăn uống mỗi ngày."
  ><Form onSubmit={submit}><FormField label="Tên của bạn"><input name="name" autoComplete="name" placeholder="Nguyễn An" required /></FormField><FormField label="Email"><input name="email" type="email" autoComplete="email" placeholder="ban@email.com" required /></FormField><FormField label="Mật khẩu"><input name="password" type="password" autoComplete="new-password" placeholder="Ít nhất 8 ký tự" minLength={8} required /></FormField><FormMessage message={passwordError || mutation.error?.message || ''} /><button className="button primary full-button" disabled={mutation.isPending}>{mutation.isPending ? 'Đang tạo tài khoản...' : 'Tạo tài khoản'}</button></Form><p className="auth-switch">Đã có tài khoản? <Link to="/login">Đăng nhập</Link></p></AuthLayout>;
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
    {tab === 'foods' && <DataState loading={favorites.isLoading} error={favorites.error} empty={!favorites.data?.foods.length} retry={() => void favorites.refetch()}><div className="food-grid">{favorites.data?.foods.map((food) => <div className="favorite-card" key={food.id}><FoodLink food={food} /><button className="heart active" aria-label={`Bỏ lưu ${food.name}`} onClick={() => remove.mutate({ type: 'FOOD', id: food.id })}>♥</button></div>)}</div></DataState>}
    {tab === 'restaurants' && <DataState loading={favorites.isLoading} error={favorites.error} empty={!favorites.data?.restaurants.length} retry={() => void favorites.refetch()}><div className="restaurant-grid">{favorites.data?.restaurants.map((restaurant) => <div key={restaurant.id} className="favorite-restaurant"><RestaurantCard restaurant={restaurant} /><button className="heart active" aria-label={`Bỏ lưu ${restaurant.name}`} onClick={() => remove.mutate({ type: 'RESTAURANT', id: restaurant.id })}>♥</button></div>)}</div></DataState>}
    {tab === 'history' && <><div className="history-actions"><span>Lần tìm kiếm gần đây</span><button className="text-button" disabled={clear.isPending || !history.data?.length} onClick={() => clear.mutate()}>Xóa lịch sử</button></div>{clear.error && <p className="form-error" role="alert">{clear.error.message}</p>}<DataState loading={history.isLoading} error={history.error} empty={!history.data?.length} retry={() => void history.refetch()}><div className="history-list">{history.data?.map((entry) => <div className="history-row" key={entry.id}><span className="history-thumb">🍜</span><span><strong>{entry.foods.map((food) => food.name).join(', ') || 'Món ăn chưa nhận diện'}</strong><small>{new Date(entry.createdAt).toLocaleString('vi-VN')}</small></span></div>)}</div></DataState></>}
  </div>;
}

function FoodLink({ food }: { food: { id: number; name: string; imageUrl: string } }) {
  return <Link className="food-card" to={`/foods/${food.id}`}><img src={food.imageUrl} alt={food.name} /><div className="food-card-info"><h3>{food.name}</h3></div></Link>;
}

const slots: Record<ItineraryStop['slot'], { label: string; time: string; emoji: string }> = {
  breakfast: { label: 'Sáng', time: '06:00 – 09:00', emoji: '🌤️' },
  lunch: { label: 'Trưa', time: '11:00 – 13:00', emoji: '☀️' },
  snack: { label: 'Chiều · Thức uống', time: '15:00 – 17:00', emoji: '🥤' },
  dinner: { label: 'Tối', time: '18:00 – 21:00', emoji: '🌙' }
};
const slotOrder: ItineraryStop['slot'][] = ['breakfast', 'lunch', 'snack', 'dinner'];

export function ItineraryPage() {
  const client = useQueryClient();
  const [activeId, setActiveId] = useState<number | null>(null);
  const [generated, setGenerated] = useState<Itinerary | null>(null);
  const [progress, setProgress] = useState(0);
  const [generationNotice, setGenerationNotice] = useState('');
  const [prioritizeNearby, setPrioritizeNearby] = useState(false);
  const [nearbyAddress, setNearbyAddress] = useState('');
  const [selectedCoords, setSelectedCoords] = useState<{ lat: number; lng: number } | null>(null);
  const [addressError, setAddressError] = useState('');
  const [deleteTarget, setDeleteTarget] = useState<number | null>(null);
  const [confirmDeleteAll, setConfirmDeleteAll] = useState(false);
  const [revealedStops, setRevealedStops] = useState(0);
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
    onSuccess: (itinerary, input) => {
      setGenerated(itinerary);
      setActiveId(itinerary.id);
      setGenerationNotice(input?.forceNew
        ? itinerary.source === 'AI'
          ? 'Đã tạo lộ trình mới bằng AI.'
          : 'Đã tạo lộ trình mới theo đánh giá.'
        : '');
      void client.invalidateQueries({ queryKey: queryKeys.itineraries });
    }
  });
  const removeOne = useMutation({
    mutationFn: deleteItinerary,
    onSuccess: (_, id) => {
      setDeleteTarget(null);
      if (activeId === id) {
        setActiveId(null);
        setGenerated(null);
      }
      client.removeQueries({ queryKey: queryKeys.itinerary(id) });
      void client.invalidateQueries({ queryKey: queryKeys.itineraries });
    }
  });
  const removeAll = useMutation({
    mutationFn: deleteAllItineraries,
    onSuccess: () => {
      setConfirmDeleteAll(false);
      setActiveId(null);
      setGenerated(null);
      void client.invalidateQueries({ queryKey: queryKeys.itineraries });
    }
  });
  useEffect(() => {
    if (!generate.isPending) return;
    const timer = window.setInterval(() => setProgress((current) => Math.min(current + 1, 120)), 1000);
    return () => window.clearInterval(timer);
  }, [generate.isPending]);
  const itinerary = generated?.id === activeId ? generated : selected.data;
  const sortedPlan = useMemo(() => itinerary?.plan.slice().sort((a, b) => slotOrder.indexOf(a.slot) - slotOrder.indexOf(b.slot)) ?? [], [itinerary]);
  useEffect(() => {
    if (!itinerary || !sortedPlan.length) {
      setRevealedStops(0);
      return;
    }
    setRevealedStops(0);
    let revealed = 0;
    const timer = window.setInterval(() => {
      revealed += 1;
      setRevealedStops(revealed);
      if (revealed >= sortedPlan.length) window.clearInterval(timer);
    }, 720);
    return () => window.clearInterval(timer);
  }, [itinerary, sortedPlan.length]);
  const markers = useMemo(() => sortedPlan.map((stop, index) => ({
    lat: stop.restaurant.lat, lng: stop.restaurant.lng, label: stop.restaurant.name,
    address: stop.restaurant.address, order: index + 1
  })).slice(0, revealedStops), [sortedPlan, revealedStops]);
  const noPreferences = !favorites.data?.foods.length && !favorites.data?.restaurants.length && !searchHistory.data?.length;
  const create = (forceNew = false) => {
    const input: { forceNew?: boolean; nearbyAddress?: string; nearbyLat?: number; nearbyLng?: number } = {};
    if (forceNew) input.forceNew = true;
    if (prioritizeNearby) {
      const address = nearbyAddress.trim();
      if (!address) {
        setAddressError('Vui lòng nhập địa chỉ để ưu tiên quán gần bạn.');
        return;
      }
      input.nearbyAddress = address;
      if (selectedCoords) {
        input.nearbyLat = selectedCoords.lat;
        input.nearbyLng = selectedCoords.lng;
      }
    }
    setAddressError('');
    setGenerated(null);
    setActiveId(null);
    setGenerationNotice('');
    generate.mutate(input);
  };
  return <div className="content-page itinerary-page"><PageHeading eyebrow="Lịch trình ẩm thực" title="Một ngày ăn ngon ở Đà Nẵng" description="Lộ trình riêng với những món ngon và quán ăn địa phương." action={itinerary ? <button className="button primary" onClick={() => create(true)} disabled={generate.isPending}>{generate.isPending ? 'Đang tạo...' : '↻ Tạo hành trình mới'}</button> : null} />
    {!itinerary && !generate.isPending && <section className="itinerary-builder">
      <div className="itinerary-builder-visual">
        <div className="builder-route" aria-hidden="true"><span>1</span><i /><span>2</span><i /><span>3</span></div>
        <span className="builder-kicker">Hành trình trong ngày</span>
        <h2>Một ngày,<br /><em>đủ vị Đà Nẵng.</em></h2>
        <p>Chúng tôi ghép món ngon, quán phù hợp và khoảng cách di chuyển thành một lộ trình vừa vặn cho bạn.</p>
        {noPreferences && <div className="builder-tip"><span>💡</span><p>Thêm món yêu thích hoặc đánh giá quán để gợi ý hợp gu hơn.</p></div>}
      </div>
      <div className="itinerary-builder-controls">
        <span className="builder-step">Bắt đầu hành trình của bạn</span>
        <h3>Tùy chỉnh điểm xuất phát</h3>
        <p className="builder-controls-desc">Bạn có thể để hệ thống tự chọn quán hoặc ưu tiên khu vực gần địa chỉ của mình.</p>
        <label className="nearby-toggle builder-nearby-toggle"><input type="checkbox" checked={prioritizeNearby} onChange={(event) => { setPrioritizeNearby(event.target.checked); setAddressError(''); }} /><span><strong>Ưu tiên quán gần địa chỉ của tôi</strong><small>Tìm quán gần hơn theo tọa độ OpenStreetMap.</small></span></label>
        {prioritizeNearby && <div className="nearby-address builder-address"><AddressAutocomplete value={nearbyAddress} selectedCoords={selectedCoords} onChange={(nextValue) => { setNearbyAddress(nextValue); setSelectedCoords(null); setAddressError(''); }} onSelect={(suggestion) => { setNearbyAddress(suggestion.label); setSelectedCoords({ lat: suggestion.lat, lng: suggestion.lng }); setAddressError(''); }} /><p>Địa chỉ chỉ dùng để tìm tọa độ, không lưu vào lịch sử và không gửi cho AI.</p></div>}
        {addressError && <p className="form-error" role="alert">{addressError}</p>}
        <button className="button primary builder-submit" onClick={() => create()} disabled={generate.isPending}><span>✦</span> Tạo lộ trình hôm nay</button>
      </div>
    </section>}
    {itinerary && <section className="nearby-preference itinerary-preference">
      <label className="nearby-toggle"><input type="checkbox" checked={prioritizeNearby} onChange={(event) => { setPrioritizeNearby(event.target.checked); setAddressError(''); }} /><span><strong>Ưu tiên quán gần địa chỉ của tôi</strong><small>Chỉ sử dụng khi bạn bật tùy chọn này.</small></span></label>
      {prioritizeNearby && <div className="nearby-address"><AddressAutocomplete value={nearbyAddress} selectedCoords={selectedCoords} onChange={(nextValue) => { setNearbyAddress(nextValue); setSelectedCoords(null); setAddressError(''); }} onSelect={(suggestion) => { setNearbyAddress(suggestion.label); setSelectedCoords({ lat: suggestion.lat, lng: suggestion.lng }); setAddressError(''); }} /><p>Địa chỉ chỉ được dùng để tìm tọa độ qua OpenStreetMap, không lưu vào lịch sử và không gửi cho AI.</p></div>}
      {addressError && <p className="form-error" role="alert">{addressError}</p>}
    </section>}
    {generate.isPending && <div className="generating-card"><div className="spinner" /><div><strong>Đang chuẩn bị hành trình ngon lành...</strong><p>Chúng mình đang tìm quán, cân đối thời gian và sắp xếp lộ trình. Có thể mất đến 2 phút khi AI phản hồi chậm.</p><div className="progress-track"><span style={{ width: `${Math.min(progress / 120 * 95, 95)}%` }} /></div></div></div>}
    {generate.error && <div className="inline-state error-state" role="alert"><p>{generate.error instanceof ApiError && generate.error.status === 429 ? 'Bạn tạo quá nhiều, thử lại sau nhé.' : generate.error.message}</p><button className="button small" onClick={() => create(Boolean(itinerary))}>Thử lại</button></div>}
    {generationNotice && <p className="inline-state" role="status">{generationNotice}</p>}
    {itinerary && <><div className="itinerary-date"><span>{new Date(`${itinerary.date}T00:00:00`).toLocaleDateString('vi-VN', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}</span></div><div className="itinerary-layout"><div className={`timeline ${revealedStops > 0 ? 'is-revealing' : ''}`}><div className="timeline-route-progress" style={{ height: `${sortedPlan.length > 1 ? Math.max(0, revealedStops - 1) / (sortedPlan.length - 1) * 78 : 0}%` }} />{sortedPlan.map((stop, index) => <div key={`${stop.slot}-${stop.restaurant.id}`} className={index < revealedStops ? 'itinerary-stop-reveal reveal-stop' : 'itinerary-stop-reveal pending-stop'}><StopCard stop={stop} order={index + 1} fallback={itinerary.source === 'FALLBACK'} /></div>)}</div>{markers.length > 0 && <div className="itinerary-map"><MapPanel markers={markers} polyline /><p>Hành trình các quán theo thứ tự ghé thăm</p></div>}</div></>}
    <section className="previous-trips"><div className="section-title"><div><span className="eyebrow">Những chuyến đi trước</span><h2>Lộ trình đã tạo</h2></div>{history.data?.length ? <button className="button small danger" onClick={() => setConfirmDeleteAll(true)}>Xóa toàn bộ</button> : null}</div><DataState loading={history.isLoading} error={history.error} empty={!history.data?.length} retry={() => void history.refetch()}><div className="trip-list">{history.data?.map((trip) => <div key={trip.id} className="trip-item-row"><button className={activeId === trip.id ? 'trip-item active' : 'trip-item'} onClick={() => { setGenerated(null); setActiveId(trip.id); }}><span className="trip-emoji">🍜</span><span><strong>{new Date(`${trip.date}T00:00:00`).toLocaleDateString('vi-VN', { day: 'numeric', month: 'long' })}</strong><small>{trip.plan.length} điểm dừng · {trip.source === 'FALLBACK' ? 'Gợi ý theo đánh giá' : 'Gợi ý AI'}</small></span><span>→</span></button><button className="trip-delete" aria-label="Xóa lộ trình" onClick={() => setDeleteTarget(trip.id)}>×</button></div>)}</div></DataState></section>
    {deleteTarget !== null && <ConfirmModal title="Xóa lộ trình này?" danger confirmText="Xóa lộ trình" onCancel={() => { setDeleteTarget(null); removeOne.reset(); }} onConfirm={() => removeOne.mutate(deleteTarget)}><p>Lộ trình sẽ bị xóa khỏi lịch sử của bạn.</p>{removeOne.error && <p className="form-error">{removeOne.error.message}</p>}</ConfirmModal>}
    {confirmDeleteAll && <ConfirmModal title="Xóa toàn bộ lịch sử lộ trình?" danger confirmText="Xóa toàn bộ" onCancel={() => { setConfirmDeleteAll(false); removeAll.reset(); }} onConfirm={() => removeAll.mutate()}><p>Tất cả lộ trình đã lưu sẽ bị xóa. Thao tác này không thể hoàn tác.</p>{removeAll.error && <p className="form-error">{removeAll.error.message}</p>}</ConfirmModal>}
  </div>;
}

function StopCard({ stop, order, fallback }: { stop: ItineraryStop; order: number; fallback: boolean }) {
  const slot = slots[stop.slot];
  const isOSMRestaurant = (restaurant: ItineraryStop['restaurant']): restaurant is OSMItineraryRestaurant =>
    'source' in restaurant && restaurant.source === 'OPENSTREETMAP';
  const osmRestaurant = isOSMRestaurant(stop.restaurant) ? stop.restaurant : null;
  const databaseRestaurant = isOSMRestaurant(stop.restaurant) ? null : stop.restaurant;
  return <article className="stop-card"><div className="stop-marker">{order}</div><div className="stop-content"><div className="stop-header"><span>{slot.emoji} {slot.label}</span><small>{slot.time}</small></div>{fallback && <span className="fallback-badge">Gợi ý theo đánh giá</span>}
    <a href={googleMapsPlaceUrl(stop.restaurant.lat, stop.restaurant.lng)} target="_blank" rel="noreferrer" className="stop-restaurant">
      {osmRestaurant ? <ExternalPlaceImage restaurant={osmRestaurant} /> : databaseRestaurant && <img src={databaseRestaurant.imageUrl} alt={databaseRestaurant.name} />}
      <span><strong>{stop.restaurant.name}</strong><small>{stop.restaurant.address}</small></span>
      <span className="stop-arrow">↗</span>
    </a>
    <div className="stop-details">{stop.food && <span>🍲 {stop.food.name}</span>}{osmRestaurant ? <><span>Giá chưa có dữ liệu</span><span>Chưa có đánh giá</span><span>{osmRestaurant.openingHours || 'Chưa có giờ mở cửa'}</span></> : databaseRestaurant && <><span>{'₫'.repeat(databaseRestaurant.priceLevel)}</span><StarRating rating={databaseRestaurant.ratingAvg} size="small" /></>}</div>
    {osmRestaurant && <div className="stop-attribution"><a href={osmRestaurant.osmUrl} target="_blank" rel="noreferrer">Dữ liệu © OpenStreetMap contributors</a>{osmRestaurant.imageAttribution && osmRestaurant.imageSourceUrl && <a href={osmRestaurant.imageSourceUrl} target="_blank" rel="noreferrer">Ảnh: {osmRestaurant.imageAttribution}</a>}<a href={osmRestaurant.googleImageSearchUrl} target="_blank" rel="noreferrer">Tìm ảnh trên Google</a></div>}
    <p className="stop-reason">“{stop.reason}”</p><a className="text-link" target="_blank" rel="noreferrer" href={googleMapsDirectionsUrl(stop.restaurant.lat, stop.restaurant.lng)}>Chỉ đường (Google Maps) →</a></div></article>;
}

function AddressAutocomplete({
  value,
  selectedCoords,
  onChange,
  onSelect
}: {
  value: string;
  selectedCoords: { lat: number; lng: number } | null;
  onChange: (value: string) => void;
  onSelect: (suggestion: AddressSuggestion) => void;
}) {
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [items, setItems] = useState<AddressSuggestion[]>([]);
  const wordCount = value.trim().split(/\s+/).filter(Boolean).length;

  useEffect(() => {
    const trimmed = value.trim();
    if (selectedCoords || wordCount < 3) {
      setLoading(false);
      setError('');
      setItems([]);
      return;
    }
    const controller = new AbortController();
    setLoading(true);
    setError('');
    const timer = window.setTimeout(() => {
      getAddressSuggestions(trimmed, controller.signal)
        .then((list) => {
          setItems(list);
          setLoading(false);
          setOpen(true);
        })
        .catch((err: unknown) => {
          if (err instanceof DOMException && err.name === 'AbortError') return;
          setItems([]);
          setLoading(false);
          setError('Không thể tải gợi ý địa chỉ lúc này.');
          setOpen(true);
        });
    }, 350);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [value, wordCount, selectedCoords]);

  const showDropdown = open && !selectedCoords && wordCount >= 3;

  return <div className="address-autocomplete">
    <FormField label="Địa chỉ gần bạn">
      <input
        value={value}
        maxLength={240}
        autoComplete="street-address"
        role="combobox"
        aria-expanded={showDropdown}
        aria-autocomplete="list"
        onFocus={() => { if (wordCount >= 3 && !selectedCoords) setOpen(true); }}
        onBlur={() => { window.setTimeout(() => setOpen(false), 150); }}
        onKeyDown={(event) => { if (event.key === 'Escape') setOpen(false); }}
        onChange={(event) => { onChange(event.target.value); setOpen(true); }}
        placeholder="Nhập từ 3 từ trở lên, ví dụ: 54 Nguyễn Lương Bằng"
      />
    </FormField>
    {selectedCoords && <p className="address-verified-note">✓ Đã chọn địa chỉ chính xác tại Đà Nẵng</p>}
    {!selectedCoords && wordCount > 0 && wordCount < 3 && <p className="address-hint-note">Nhập thêm để đủ 3 từ trở lên để xem gợi ý địa chỉ chính xác.</p>}
    {showDropdown && <div className="address-suggestions-box" role="listbox" aria-label="Gợi ý địa chỉ tại Đà Nẵng">
      {loading && <div className="address-suggestion-status">Đang tìm địa chỉ chính xác tại Đà Nẵng...</div>}
      {!loading && error && <div className="address-suggestion-status error">{error}</div>}
      {!loading && !error && items.length === 0 && <div className="address-suggestion-status">Không tìm thấy địa chỉ chính xác khớp tại Đà Nẵng.</div>}
      {!loading && !error && items.map((item) => <button
        key={`${item.label}-${item.lat}-${item.lng}`}
        type="button"
        role="option"
        aria-selected={false}
        className="address-suggestion-item"
        onMouseDown={(event) => {
          event.preventDefault();
          onSelect(item);
          setOpen(false);
        }}
      >
        <span className="address-suggestion-pin" aria-hidden="true">📍</span>
        <span><strong>{item.label}</strong><small>{item.detail}</small></span>
      </button>)}
    </div>}
  </div>;
}

function ExternalPlaceImage({ restaurant }: { restaurant: OSMItineraryRestaurant }) {
  return restaurant.imageUrl
    ? <img src={restaurant.imageUrl} alt={restaurant.name} />
    : <span className="stop-image-placeholder" role="img" aria-label="Chưa có ảnh quán">🍜</span>;
}
