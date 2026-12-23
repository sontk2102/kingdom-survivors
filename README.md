# Kingdom Survivors — Full Online

Game thủ thành sinh tồn chơi trên web: điều khiển hiệp sĩ (WASD), vũ khí tự
tấn công, lên cấp chọn kỹ năng, xây/nâng tháp, đánh boss theo wave — hoặc
vào chế độ **Săn Boss** qua 3 khu vực của từng bản đồ để nhặt đồ rơi. Bản
full online có tài khoản, bảng xếp hạng, cửa hàng (nâng cấp/skin/hiệu ứng
bắn/trang bị), ví kim cương nạp giả lập, nhiệm vụ ngày, thông báo và màn
hình quản trị (admin).

## Tính năng chơi

- **2 chế độ**: Thủ thành (bảo vệ lâu đài 10 wave, xây tháp phím B, endless
  sau khi thắng) và Săn Boss (3 khu vực nối bằng cổng khóa: diệt 2 đợt quái
  để gọi boss khu vực, hạ boss nhặt đồ rơi trên mặt đất và qua cổng; boss
  khu cuối chết là phá đảo; boss săn boss có đòn lao tới, bắn vòng đạn, gọi
  viện binh).
- **5 bản đồ** có theme/quái/boss riêng: Đồng Cỏ Hoàng Gia, Rừng Độc, Sa
  Mạc Cát Vàng, Băng Giá Vĩnh Cửu, Núi Lửa Địa Ngục. Mở khóa theo cấp tài
  khoản hoặc wave kỷ lục (server kiểm tra khi nộp kết quả); khách chơi thử
  được mọi map nhưng không lưu điểm/đồ.
- **5 độ khó** chọn trước ván: Dễ/Thường/Khó/Ác mộng/Địa ngục — quái mạnh
  dần, thưởng vàng/XP/loot nhân hệ số x0.8 → x3.2.
- **3 loại vũ khí lối đánh khác nhau** (trang bị món nào đánh theo loại đó,
  chưa có đồ thì mặc định cung; khách chọn vũ khí cơ bản ở màn bắt đầu):
  - **Kiếm**: cận chiến, tự chém vòng cung trước mặt trúng nhiều quái, sát
    thương cao, +máu. Skill thêm đòn làm vòng chém rộng/mạnh hơn.
  - **Cung**: bắn xa, tốc độ bắn nhanh, +chí mạng/+tốc chạy.
  - **Gậy phép**: cầu phép chậm, sát thương lớn, **nổ lan (AoE)** giảm dần
    theo khoảng cách.
  Mỗi loại có 4 món theo độ hiếm Thường/Hiếm/Sử thi/Huyền thoại, mua trong
  shop hoặc rơi từ boss; giáp + bùa cộng chỉ số thật (sát thương/máu/chí
  mạng/tốc chạy/vàng/nổ lan).
- **8 skin** ngoại hình riêng (vương miện, sừng quỷ, cánh, hào quang, vòng
  thánh...) kèm **hiệu ứng bắn riêng**; **6 hiệu ứng bắn độc lập** (Lửa thiêu
  đốt, Băng làm chậm, Sét nảy lan, Độc ăn mòn, Hư không +20% sát thương,
  Cầu vồng +10% vàng) áp dụng cho vệt chém kiếm/mũi tên/cầu phép. Hiệu ứng
  đã chọn ghi đè hiệu ứng của skin; bấm lại để tắt.
- **Đồ rơi (loot) phía server**: săn boss mỗi boss cho lượt quay đồ + vàng,
  thắng map chắc chắn rơi trang bị; độ hiếm tăng theo tier map + độ khó.
  Seed theo idempotency key nên gửi trùng kết quả không nhân đôi đồ.
  Bình máu dùng phím Q (server trừ túi đồ qua API consume).
- **Kim cương + nạp giả lập**: gói 10k/20k/50k/100k/200k VND hiển thị đổi
  kim cương kèm thưởng. ⚠️ **Đây là nạp GIẢ LẬP (demo): không có cổng thanh
  toán, không thu tiền thật** — giao dịch ghi `simulated: true`, idempotent
  theo `idempotency_key`.

## Kiến trúc

```
Trình duyệt ──► FastAPI (app/main.py)
                  ├─ /            → app/static/index.html (frontend)
                  ├─ /static/*    → styles.css, game.js
                  └─ /api/*       → REST JSON
                        │
                        ▼
                  SQLAlchemy 2 ──► PostgreSQL (cột JSONB cho save_data)
```

- **Backend**: FastAPI + SQLAlchemy 2 + PostgreSQL thật (driver `psycopg` v3).
  Cột JSON dùng `postgresql.JSONB().with_variant(JSON, "sqlite")` nên test
  chạy SQLite vẫn được, production là JSONB thật.
- **Auth**: JWT HS256 tự implement bằng stdlib `hmac`; mật khẩu hash
  PBKDF2-HMAC-SHA256 (600.000 vòng, salt ngẫu nhiên). Không seed admin mặc
  định: **user đăng ký đầu tiên** (không tính demo) thành admin, hoặc email
  đăng ký khớp biến môi trường `ADMIN_EMAIL` thì thành admin.
- **Chống gian lận cơ bản**: server tự tính vàng/XP/level/thành tựu/tiến độ
  nhiệm vụ từ kết quả trận; validate giới hạn + quan hệ hợp lý giữa
  score/kills/wave/gold/boss; submit run idempotent theo
  `(user, idempotency_key)`; rate limit in-memory cho auth và submit run;
  security headers; lỗi JSON dạng `{"detail": "..."}`.
- **Seed khi startup** (idempotent): cấu hình game mặc định, thông báo chào
  mừng, 4 demo players (`is_demo=true`, mật khẩu vô hiệu nên không đăng nhập
  được) kèm profile + run mẫu để leaderboard có dữ liệu.

### Cấu trúc thư mục

```
app/
  main.py       # FastAPI app, toàn bộ route /api + phục vụ static
  config.py     # env: DATABASE_URL, JWT_SECRET, ADMIN_EMAIL, PORT
  database.py   # engine/session, init_db (create_all + seed)
  models.py     # SQLAlchemy models
  security.py   # PBKDF2 + JWT HS256 (stdlib)
  schemas.py    # Pydantic request schemas
  services.py   # seed, shop catalog, rewards, achievements, daily/quest
  static/       # index.html, styles.css, game.js (frontend)
tests/          # pytest + SQLite tạm
Dockerfile / render.yaml / docker-compose.yml
```

## Schema database

| Bảng | Cột chính |
|---|---|
| `users` | id, email (unique), username (unique), display_name, avatar_color, password_hash, role (`player`/`admin`), is_banned, is_demo, created_at |
| `player_profiles` | id, user_id (FK unique), level, xp, bank_gold, best_score, best_wave, total_runs, total_kills, total_play_seconds, wins, `save_data` **JSONB** |
| `game_runs` | id, user_id (FK), idempotency_key (unique cùng user_id), score, wave, kills, duration_seconds, gold_earned, towers_built, boss_kills, won, created_at |
| `announcements` | id, title, body, active, created_at |
| `game_config` | id (=1), `config` **JSONB**, updated_at |
| `audit_logs` | id, admin_id (FK, SET NULL khi xóa), admin_username, action, target_type, target_id, `details` **JSONB**, created_at |

`save_data` chứa: `upgrades` (vitality/power/fortune/swiftness),
`owned_skins`, `selected_skin`, `achievements`, trạng thái daily/quest
(ngày UTC, streak, tiến độ + đã nhận thưởng hay chưa) và các khóa mở rộng
`gems`, `wallet_transactions` (tối đa 50), `owned_effects`,
`selected_effect`, `inventory` (item_id → số lượng), `equipment`
(weapon/armor/charm), `map_progress`. Mọi khóa mới đều nằm trong JSONB nên
**không cần migration**: profile cũ thiếu khóa sẽ được `ensure_save_data`
bổ sung mặc định và chuẩn hóa (lọc id lạ, số âm) khi đọc.

## API

Mọi API trả JSON; lỗi dạng `{"detail": "..."}`. API cần đăng nhập gửi header
`Authorization: Bearer <access_token>`.

### Public / người chơi

| Method | Đường dẫn | Mô tả |
|---|---|---|
| GET | `/api/health` | `{status:"ok"}` |
| GET | `/api/health/db` | `{status:"ok", database:"connected"}` |
| POST | `/api/auth/register` | `{email,username,display_name,password}` → `{access_token,token_type,user}` |
| POST | `/api/auth/login` | `{email,password}` → như trên |
| GET | `/api/auth/me` | user hiện tại |
| PATCH | `/api/profile` | `{display_name?,avatar_color?}` → user |
| GET | `/api/profile/history?limit=20` | `{runs:[...]}` |
| GET | `/api/leaderboard?metric=score\|wave\|kills&q=&limit=50` | `{entries:[...], me:{...}\|null}` |
| POST | `/api/runs` | nộp kết quả trận → `{run,mode,map_id,difficulty,rewards:{bank_gold,xp,gems,loot,...},profile,duplicate}`. Body mở rộng `mode` (`defense`/`hunt`), `map_id`, `difficulty`, `zones_cleared` — client cũ không gửi vẫn chạy mặc định thủ thành/map đầu/thường. Server kiểm tra map đã mở khóa, validate theo mode, quay loot và cộng vào túi đồ |
| GET | `/api/maps` | `{maps:[{id,name,theme,monsters,boss_name,zones,recommended_level,unlock_*,unlocked,progress}], difficulties:[...]}` (khách xem được, `unlocked` theo tài khoản nếu có token) |
| GET | `/api/shop` | `{bank_gold,gems,upgrades,owned_skins,selected_skin,owned_effects,selected_effect,inventory,equipment,equipment_stats,weapon_type,catalog}` — catalog gồm nâng cấp/skin/hiệu ứng/trang bị (có `weapon_type`/`slot`/`rarity`/`stats`)/tiêu hao, mỗi món có `currency` gold/gems |
| POST | `/api/shop/purchase` | `{item_id}` → `{shop,profile}`. Skin/hiệu ứng đã có = chọn (hiệu ứng chọn lại = tắt); trang bị/tiêu hao vào túi đồ, trang bị mua lần đầu tự mặc |
| GET | `/api/wallet` | `{gems,bank_gold,simulated:true,note,packages,transactions}` |
| POST | `/api/wallet/topup` | `{package_id,idempotency_key}` nạp kim cương **giả lập** → `{wallet,profile,transaction,duplicate}`; gửi trùng key không cộng lần hai |
| GET | `/api/inventory` | `{inventory,items,equipment,equipment_stats,weapon_type,gems,bank_gold}` |
| POST | `/api/inventory/equip` | `{item_id}` trang bị (validate sở hữu + slot + weapon_type) |
| POST | `/api/inventory/unequip` | `{slot}` tháo trang bị |
| POST | `/api/inventory/consume` | `{item_id}` dùng vật phẩm tiêu hao (bình máu), trừ túi đồ |
| GET | `/api/daily` | `{can_claim,streak,quests:[...]}` |
| POST | `/api/daily/claim` | nhận thưởng đăng nhập ngày |
| POST | `/api/quests/{quest_id}/claim` | nhận thưởng nhiệm vụ (`daily_kills` 100, `daily_wave` 5, `daily_towers` 3) |
| GET | `/api/config` | `{config:{difficulty,monster_hp,monster_damage,gold_reward,xp_reward,tower_cost,boss_every}}` |
| GET | `/api/announcements` | thông báo đang active |

### Admin (role `admin`, không phải admin → 403)

| Method | Đường dẫn | Mô tả |
|---|---|---|
| GET | `/api/admin/dashboard` | thống kê + user/run gần nhất |
| GET | `/api/admin/users?q=&role=&status=` | lọc user (`status`: active/banned/demo) |
| GET/PATCH | `/api/admin/users/{id}` | xem / sửa `{bank_gold?,level?,role?}` |
| POST | `/api/admin/users/{id}/ban` | `{banned:bool}` |
| POST | `/api/admin/users/{id}/reset` | reset profile + xóa run |
| DELETE | `/api/admin/users/{id}` | xóa user |
| GET | `/api/admin/runs?limit=50` | run kèm username/display_name |
| DELETE | `/api/admin/runs/{id}` | xóa run, tính lại best/total của profile |
| GET/PUT | `/api/admin/config` | xem / cập nhật cấu hình (validate khoảng) |
| GET/POST/PATCH/DELETE | `/api/admin/announcements[/{id}]` | CRUD thông báo |
| GET | `/api/admin/audit?limit=50` | nhật ký thao tác admin |

Admin không thể tự khóa/hạ quyền/xóa chính mình, cũng không thể
khóa/hạ quyền/xóa admin cuối cùng. Mọi thao tác ghi của admin đều ghi
`audit_logs`. User bị ban không đăng nhập và không nộp được kết quả trận.

## Chạy local

### Cách 1: Docker Compose (PostgreSQL + web)

```bash
docker compose up --build
# mở http://localhost:8000
```

### Cách 2: Python trực tiếp

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # sửa DATABASE_URL / JWT_SECRET nếu cần
export $(grep -v '^#' .env | xargs)   # hoặc set env thủ công trên Windows
uvicorn app.main:app --reload --port 8000
```

Nếu không đặt `DATABASE_URL`, app dùng SQLite file local để chạy thử nhanh;
production luôn dùng PostgreSQL. `DATABASE_URL` dạng `postgres://...` sẽ
được tự chuẩn hoá sang `postgresql+psycopg://...`.

### Chạy test

```bash
pip install -r requirements.txt
python -m pytest tests/ -q
```

Test dùng SQLite tạm (tự tạo), không đụng database thật.

## Deploy lên Render (free)

Repo có sẵn `render.yaml` (Blueprint): web service Docker free ở region
Singapore, `JWT_SECRET` tự sinh (`generateValue`), health check
`/api/health`. Blueprint không tạo database mới (Render free chỉ cho một
PostgreSQL active mỗi workspace): `DATABASE_URL` và `ADMIN_EMAIL` để bạn
điền lúc tạo Blueprint (`sync: false`), còn `DB_SCHEMA=kingdom` giúp game
dùng schema riêng khi dùng chung PostgreSQL với app khác, tránh trùng bảng.

1. Push code lên GitHub.
2. Render Dashboard → **New → Blueprint** → chọn repo → điền
   `DATABASE_URL` là Internal Database URL của PostgreSQL dùng chung và
   `ADMIN_EMAIL` là email bạn sẽ đăng ký.
3. Chờ deploy xong, mở URL của service. App tự tạo schema `kingdom` và
   các bảng của game trong schema đó khi khởi động.

> ⚠️ **Đăng ký tài khoản đầu tiên NGAY sau khi deploy, TRƯỚC khi chia sẻ
> link.** User đăng ký đầu tiên (hoặc email khớp `ADMIN_EMAIL`) sẽ thành
> admin; nếu người lạ đăng ký trước, họ sẽ giữ quyền admin. Đặt `ADMIN_EMAIL`
> đúng email của bạn để chắc chắn hơn.

### Giới hạn Render free cần biết

- Web service free **ngủ sau ~15 phút không có traffic**; request đầu tiên
  sau khi ngủ có thể chờ ~30–60 giây để khởi động lại.
- PostgreSQL free có dung lượng hạn chế và **hết hạn sau một thời gian**
  (Render thông báo trước); cần nâng cấp hoặc sao lưu dữ liệu nếu muốn giữ
  lâu dài.
- Rate limit đang lưu in-memory nên reset khi service restart và không chia
  sẻ giữa nhiều instance (free chỉ có 1 instance nên ổn).
- Bảng được tạo bằng `create_all` khi startup (chưa dùng migration tool);
  khi schema thay đổi lớn về sau nên bổ sung Alembic.
