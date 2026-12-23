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
- **3 lớp nhân vật** chọn khi đăng nhập lần đầu (miễn phí; đổi lớp sau tốn
  50 kim cương, vũ khí không hợp lớp mới tự tháo). Khách chọn lớp chơi thử
  ở màn bắt đầu (chỉ số cấp 1, chưa có kỹ năng lớp):
  - **⚔ Đấu sĩ** (Kiếm): máu 225, giáp 14, dame 30, tầm 108, phép 5, tốc 205.
  - **🏹 Cung thủ** (Cung): máu 148, giáp 6, dame 20, tầm 385, phép 8, tốc 246, chí mạng 13%.
  - **🔮 Pháp sư** (Gậy phép): máu 128, giáp 5, dame 12, tầm 345, phép 34, tốc 196.
  Chỉ số tăng theo cấp tài khoản; giáp giảm sát thương nhận theo công thức
  `dame × 100/(100+giáp)`. Vũ khí chỉ trang bị được đúng loại của lớp
  (mua/nhặt vũ khí khác lớp vẫn được).
- **Cấp tối đa 60, điểm chỉ số, kỹ năng lớp**: đường cong XP tích lũy
  `180×(cấp-1) + 22×(cấp-1)²` (cấp đầu nhanh, về sau chậm dần; cấp 60 cần
  87.202 XP, đạt 60 hiển thị MAX). Mỗi cấp được **5 điểm** cộng vào
  dame (+2/điểm), giáp (+1), tầm đánh (+5), phép thuật (+2), máu (+14),
  tốc độ (+2) — tối đa 295 điểm, cấp bù cho tài khoản cũ, tẩy điểm 500 vàng.
  Mỗi **5 cấp mở 1 kỹ năng** (12 mốc/lớp, cấp 60 là chiêu cuối): chọn tối
  đa 4 kỹ năng chủ động/chiêu cuối gắn phím **1–4**, bị động tự áp dụng.
- **3 loại vũ khí lối đánh khác nhau** theo lớp nhân vật:
  - **Kiếm**: cận chiến, tự chém vòng cung trước mặt trúng nhiều quái, sát
    thương cao, +máu. Skill thêm đòn làm vòng chém rộng/mạnh hơn.
  - **Cung**: bắn xa, tốc độ bắn nhanh, +chí mạng/+tốc chạy.
  - **Gậy phép**: cầu phép chậm, sát thương lớn, **nổ lan (AoE)** giảm dần
    theo khoảng cách.
  Mỗi loại có 4 món theo phẩm chất màu **Xanh lá / Xanh lam / Tím / Vàng**, mua trong
  shop hoặc rơi từ boss; giáp + bùa cộng chỉ số thật (sát thương/máu/chí
  mạng/tốc chạy/vàng/nổ lan).
- **8 skin** ngoại hình riêng (vương miện, sừng quỷ, cánh, hào quang, vòng
  thánh...) kèm **hiệu ứng bắn riêng**; **6 hiệu ứng bắn độc lập** (Lửa thiêu
  đốt, Băng làm chậm, Sét nảy lan, Độc ăn mòn, Hư không +20% sát thương,
  Cầu vồng +10% vàng) áp dụng cho vệt chém kiếm/mũi tên/cầu phép. Hiệu ứng
  đã chọn ghi đè hiệu ứng của skin; bấm lại để tắt.
- **Đập đồ cường hóa +N bằng đá**: trang bị đập tối đa **+15**, mỗi +1
  tăng **8% chỉ số món đồ** (tuyến tính, hiện dạng "Tên +7"). Chọn 1–10 đá
  mỗi lần đập: mỗi đá quay ngẫu nhiên **1–10%** cộng dồn thành tỉ lệ thành
  công (kẹp 1–95%); từ +5 trở đi mỗi cấp trừ thêm 4% (vd đập từ +10 trừ
  24%) và **thất bại tụt 1 cấp** (dưới +5 giữ nguyên). Đá bị tiêu dù thành
  công hay thất bại. **Đá cường hóa kiếm từ phó bản Săn Boss** (mỗi boss +
  thưởng phá đảo, nhân theo tier map/độ khó; thủ thành rơi ít hơn) hoặc mua
  gói 5 đá bằng kim cương trong shop.
- **Đồ rơi (loot) phía server**: săn boss mỗi boss cho lượt quay đồ + vàng,
  thắng map chắc chắn rơi trang bị; độ hiếm tăng theo tier map + độ khó.
  Seed theo idempotency key nên gửi trùng kết quả không nhân đôi đồ.
  Bình máu dùng phím Q (server trừ túi đồ qua API consume).
- **Kim cương + nạp giả lập**: gói 10k/20k/50k/100k/200k VND hiển thị đổi
  kim cương kèm thưởng. ⚠️ **Đây là nạp GIẢ LẬP (demo): không có cổng thanh
  toán, không thu tiền thật** — giao dịch ghi `simulated: true`, idempotent
  theo `idempotency_key`.

### Kỹ năng ⚔ Đấu sĩ (12 mốc)

| Cấp | Kỹ năng | Loại | Hồi chiêu | Mô tả |
|---|---|---|---|---|
| 5 | 🌀 Xoáy Kiếm | Chủ động | 8s | Xoay kiếm quanh người, gây sát thương lớn cho mọi quái xung quanh. |
| 10 | 🛡 Thân Thể Thép | Bị động | — | Bị động: +8 giáp, +8% máu tối đa. |
| 15 | 💨 Khiên Xung Phong | Chủ động | 10s | Lao về phía trước, nhận khiên chắn sát thương và hất quái trên đường lao. |
| 20 | 🩸 Huyết Kiếm | Bị động | — | Bị động: hút 4% sát thương gây ra thành máu. |
| 25 | 🌋 Địa Chấn | Chủ động | 14s | Đập kiếm xuống đất: sát thương diện rộng quanh người và làm chậm quái. |
| 30 | 🔥 Cuồng Nộ | Bị động | — | Bị động: +10% sát thương; máu dưới 50% tăng thêm 15%. |
| 35 | 📣 Tiếng Gầm Chiến Trận | Chủ động | 18s | Hồi máu, nhận khiên lớn và tăng tốc chạy trong vài giây. |
| 40 | 🌵 Giáp Gai | Bị động | — | Bị động: +12 giáp, +6% máu tối đa. |
| 45 | ☄ Thiên Kiếm Giáng Thế | Chủ động | 16s | Triệu hồi kiếm trời rơi xuống cụm quái đông nhất. |
| 50 | ♾ Bất Tử Chiến Binh | Bị động | — | Bị động: mỗi ván hồi sinh 1 lần với 35% máu. |
| 55 | 🗡 Trảm Quyết | Chủ động | 12s | Đòn chém cực mạnh vào quái/boss gần nhất, sát thương tăng theo máu đã mất của mục tiêu. |
| 60 | 👑 Hóa Thần Chiến Binh | Chiêu cuối | 45s | Chiêu cuối: hóa thần 8 giây — sát thương, giáp, tốc độ tăng vọt và xoáy kiếm liên tục. |

### Kỹ năng 🏹 Cung thủ (12 mốc)

| Cấp | Kỹ năng | Loại | Hồi chiêu | Mô tả |
|---|---|---|---|---|
| 5 | 🌧 Mưa Tên | Chủ động | 10s | Trút mưa tên lên cụm quái đông nhất. |
| 10 | 🦅 Mắt Ưng | Bị động | — | Bị động: +8% chí mạng, +8% tầm đánh. |
| 15 | 🍃 Lướt Gió | Chủ động | 7s | Lướt nhanh về hướng di chuyển và tăng tốc chạy ngắn hạn. |
| 20 | 🪶 Thân Pháp Nhẹ Nhàng | Bị động | — | Bị động: +10% tốc độ di chuyển, bắn nhanh hơn 8%. |
| 25 | 🎯 Tên Xuyên Tâm | Chủ động | 9s | Mũi tên xuyên qua mọi quái trên một đường thẳng, sát thương rất lớn. |
| 30 | ❄ Bẫy Băng Giá | Chủ động | 13s | Đặt bẫy băng tại vị trí đứng: quái quanh đó bị sát thương và đóng băng làm chậm. |
| 35 | 🌑 Sát Thủ Thầm Lặng | Bị động | — | Bị động: sát thương chí mạng tăng từ x2 lên x2.5. |
| 40 | 👥 Ảnh Phân Thân | Chủ động | 18s | Tạo bóng phân thân bắn loạt tên vào mọi hướng. |
| 45 | 🐉 Thợ Săn Boss | Bị động | — | Bị động: +18% sát thương lên boss. |
| 50 | 💥 Tên Bộc Phá | Chủ động | 12s | Mũi tên nổ lớn vào cụm quái đông nhất. |
| 55 | 🔥 Phượng Hoàng Tái Sinh | Bị động | — | Bị động: mỗi ván hồi sinh 1 lần với 40% máu và tăng tốc. |
| 60 | 👑 Bão Tên Hoàng Gia | Chiêu cuối | 40s | Chiêu cuối: bão tên trút xuống khắp sân đấu trong vài giây. |

### Kỹ năng 🔮 Pháp sư (12 mốc)

| Cấp | Kỹ năng | Loại | Hồi chiêu | Mô tả |
|---|---|---|---|---|
| 5 | ☄ Thiên Thạch | Chủ động | 11s | Thiên thạch rơi xuống cụm quái đông nhất, nổ diện rộng. |
| 10 | 📖 Trí Tuệ Ma Thuật | Bị động | — | Bị động: +12% sức mạnh phép thuật. |
| 15 | 🧊 Băng Phong | Chủ động | 13s | Nổ băng quanh người, đóng băng làm chậm mọi quái gần. |
| 20 | 🔷 Khiên Phép | Bị động | — | Bị động: +8 giáp và khiên phép hấp thụ sát thương đầu ván. |
| 25 | ✨ Dịch Chuyển | Chủ động | 8s | Dịch chuyển theo hướng di chuyển, để lại vụ nổ phép tại điểm đến. |
| 30 | 🌈 Bậc Thầy Nguyên Tố | Bị động | — | Bị động: +20% bán kính nổ lan, +8% phép thuật. |
| 35 | 🕳 Hố Đen | Chủ động | 18s | Hố đen hút quái về một điểm và gây sát thương liên tục. |
| 40 | ⏳ Dòng Chảy Ma Lực | Bị động | — | Bị động: giảm 15% hồi chiêu kỹ năng lớp. |
| 45 | 🌪 Bão Ma Thuật | Chủ động | 16s | Bão phép thuật quanh người gây sát thương theo thời gian. |
| 50 | 🧙 Đại Pháp Sư | Bị động | — | Bị động: +15% phép thuật, +10% máu tối đa. |
| 55 | ⌛ Ngưng Đọng Thời Gian | Chủ động | 24s | Đóng băng toàn bộ quái trên sân trong vài giây. |
| 60 | 🌌 Tận Thế Ma Thuật | Chiêu cuối | 45s | Chiêu cuối: mưa thiên thạch khắp sân kèm vụ nổ phép cực lớn quanh người. |

## Ba gói mở rộng: Pet/Cưỡi/Cánh · PvP/Bang hội · Boss thế giới/Sự kiện/Tháp

### Gói 1 — Pet + Thú cưỡi + Cánh (tab "Pet · Cưỡi · Cánh")
- **8 pet** đủ 4 phẩm chất (Sói con, Slime xanh, Tiên hoa, Golem đá, Dơi quỷ,
  Phượng hoàng nhỏ, Kỳ lân con, Rồng con hoàng kim). Pet đi theo trong cả thủ
  thành/săn boss/tháp/PvP/boss chung, tự đánh phụ bằng kỹ năng riêng (rồng phun
  lửa AoE + thiêu đốt, sói cắn chí mạng, tiên hồi máu theo thời gian, golem
  đấm đất + tăng giáp, dơi hút máu, phượng hoàng hồi sinh phụ 1 lần/ván, kỳ lân
  đánh lan + tăng vàng, slime làm chậm) và tự chạy nhặt vàng/XP/đồ rơi gần nó.
- **Nuôi pet cấp 1–30**: XP pet do server cộng khi nộp kết quả ván/tháp/PvP/boss;
  **tiến hóa ở cấp 10/20/30** (to hơn, đổi hào quang, chỉ số tăng rõ).
- **Ấp trứng**: trứng rơi từ boss săn boss + mua 80 kim cương trong tab pet/shop;
  server quay phẩm chất (xanh lá 55% / xanh lam 28% / tím 13% / vàng 4%),
  pet trùng chuyển thành mảnh + XP.
- **4 thú cưỡi** (Ngựa chiến, Sói tuyết, Kỳ lân ánh sáng, Rồng bay hoàng kim):
  tăng tốc độ + chỉ số phụ, mua bằng vàng/kim cương, **tự xuất hiện khi di
  chuyển** (không cần phím Shift).
- **4 cánh** đủ phẩm chất (lông vũ/băng pha lê/hư không/rồng hoàng kim): cộng
  dame/giáp/máu/tốc độ/phép, mua hoặc rơi khi thắng săn boss, **đập +15 bằng đá**
  dùng chung luật đập đồ (mỗi đá quay 1–10%, từ +5 khó hơn, xịt tụt 1 cấp),
  vẽ vỗ cánh sau lưng nhân vật.
- Chỉ số pet/thú cưỡi/cánh cộng thật vào `final_stats` server tính.

### Gói 2 — Đấu trường PvP + Bang hội (tab "Đấu trường", "Bang hội")
- **PvP 1v1** với bản sao AI dùng lớp/chỉ số/đồ/skill/pet/cưỡi/cánh thật của
  người chơi khác (gồm demo players nên luôn có đối thủ). Đối thủ gợi ý theo
  điểm đấu trường gần nhất; AI tự di chuyển giữ tầm/lướt né, tấn công theo loại
  vũ khí, dùng kỹ năng lớp và hồi máu khi yếu. Người chơi WASD + skill 1–4 + Q
  bình máu. Thắng/thua cộng/trừ **điểm ELO** (cả hai phía), thưởng
  vàng/kim cương/đá do server tính, **tối đa 10 trận/ngày**, bảng xếp hạng đấu
  trường riêng, idempotency + trần sát thương chống nộp số ảo.
- **Bang hội**: tạo bang 5.000 vàng (tên/tag/mô tả, bang mở vào thẳng hoặc bang
  kín xin vào chờ bang chủ/phó bang duyệt), rời bang, bang chủ đuổi thành
  viên/bổ nhiệm phó bang/giải tán. **Chat bang** lưu DB, frontend polling 5 giây,
  giới hạn 300 ký tự + rate limit. **Cống hiến** vàng (100 = 1 điểm) / kim cương
  (1 = 2 điểm) tăng cấp bang (tối đa 10); **buff bang** +1% dame/máu và +0,5%
  tốc mỗi cấp bang, cộng thật vào final stats của mọi thành viên.
- **Boss bang mỗi ngày** (theo ngày giờ VN): máu dùng chung trong DB theo cấp
  bang + số thành viên, mỗi thành viên 3 lượt vào trận đánh nộp sát thương cộng
  dồn, hạ boss nhận thưởng theo tỉ lệ đóng góp, bảng đóng góp trong tab bang.
- Bảng xếp hạng bang theo cấp/điểm cống hiến.

### Gói 3 — Boss thế giới + Sự kiện + Tháp vô tận (tab "Sự kiện", chế độ "Tháp vô tận")
- **Boss thế giới theo lịch giờ VN: 9h, 13h, 19h, 21h**, mỗi đợt 30 phút
  (hiển thị đếm ngược đợt kế + kết quả đợt trước). Máu dùng chung toàn server
  trong DB theo đợt; vào trận đánh boss khổng lồ (vòng đạn/gọi quái/lao tới),
  nộp sát thương cộng dồn, bảng sát thương polling 8 giây. Hạ boss (hoặc hết giờ)
  nhận thưởng **theo hạng sát thương**: vàng/kim cương/đá/trứng pet, hạng cao
  nhận cánh (hạng 1 cánh rồng hoàng kim); mỗi đợt nhận 1 lần/người.
  **Admin mở đợt thủ công** qua `POST /api/admin/world-boss/start` (nút trong tab
  Sự kiện khi đăng nhập admin) để demo ngoài lịch giờ.
- **Sự kiện tuần "Tuần lễ Săn Boss"**: săn boss x2 đá + x2 kim cương từ đồ rơi
  (áp dụng thật ở server khi nộp run), banner sự kiện ở tab Sự kiện.
- **Điểm danh 7 ngày**: quà tăng dần vàng/kim cương/đá, ngày 7 thêm trứng pet;
  mỗi ngày nhận 1 lần (theo ngày giờ VN).
- **Tháp vô tận**: chế độ leo tầng dùng lại engine trận, quái mạnh dần theo
  tầng, **mỗi 5 tầng có boss**, chết hoặc bấm "Rút lui" nộp kết quả; thưởng
  vàng/XP/kim cương/đá theo tầng (tầng 15+ thêm trứng), kỷ lục tầng lưu profile,
  bảng xếp hạng tháp riêng, idempotency + validate tầng/thời gian/kills.


## Chợ thế giới — rao bán đồ giữa người chơi (tab "Chợ thế giới")

- **Đồ KHÓA / KHÔNG KHÓA**: chỉ đồ **không khóa** mới rao bán/giao dịch được.
  - Đồ **KHÓA** (🔒, không bán được): mua trong shop bằng vàng/kim cương
    (trang bị, bình máu, gói đá, trứng pet, cánh), quà điểm danh/sự kiện,
    đồ seed của tài khoản full.
  - Đồ **KHÔNG KHÓA** (bán được): rơi từ săn boss/tháp vô tận/PvP/boss
    bang/boss thế giới, và đồ mua từ chợ (mua xong vẫn không khóa, bán
    lại được).
  - Túi đồ tách rõ số lượng khóa/không khóa từng món (badge 🔒 Khóa /
    Không khóa); nút **Rao bán** chỉ dùng phần không khóa. Dữ liệu cũ
    (trước bản chợ) coi như **không khóa hết** để người chơi bán được đồ
    đang có. Tiêu hao (dùng bình máu, đập đồ bằng đá, ấp trứng) **trừ đồ
    khóa trước** để giữ đồ bán được; mặc trang bị/đeo cánh coi như dùng
    bản khóa trước nên vẫn bán được phần không khóa còn lại.
- **Rao bán**: trong Cửa hàng → Túi đồ (hoặc tab Pet · Cưỡi · Cánh với
  trứng/cánh) bấm **Rao bán**, chọn số lượng, tiền tệ **vàng hoặc kim
  cương**, đặt **đơn giá mỗi món** (tổng = đơn giá × số lượng). Bán được
  trang bị (vũ khí/giáp/bùa), bình máu, trứng pet, cánh, đá cường hóa;
  không bán pet/thú cưỡi/skin/hiệu ứng. Đăng bán server **ký gửi**: trừ đồ
  không khóa khỏi túi ngay. Không bán được món đang mặc/đeo nếu đó là bản
  không khóa duy nhất (tháo trước). Tối đa **20 tin đang rao/người**, đơn
  giá vàng 1–10.000.000, kim cương 1–100.000, rate limit đăng bán/mua.
- **Cấp đập +N đi theo tin**: tin ghi +N của món đồ, người mua nhận đồ
  không khóa kèm +N; nếu người mua đã có cấp đập cao hơn cho món đó thì
  giữ cấp cao hơn (hệ đập theo loại đồ, không nhân đôi món đồ).
- **Mua**: khách chưa đăng nhập xem chợ được, mua phải đăng nhập. Tìm theo
  tên, lọc loại (vũ khí/giáp/bùa/tiêu hao/trứng/cánh/đá), phẩm chất màu
  (xanh lá/xanh lam/tím/vàng), tiền tệ; sắp xếp mới nhất/đơn giá tăng/giảm;
  phân trang 24 tin/trang. Mua đứt hoặc **mua một phần** số lượng của lô;
  xác nhận hiện tổng giá + số dư sau mua. Giao dịch nguyên tử trong một
  transaction DB (khóa dòng tin + profile hai bên trên PostgreSQL): trừ
  tiền người mua, người bán nhận tiền **trừ phí chợ 5%**, chuyển đồ không
  khóa cho người mua. Chặn mua tin của chính mình, không đủ tiền (400),
  tin đã bán/hủy/hết hạn (409).
- **Quản lý tin của tôi**: xem tin đang rao, hủy rao đồ trả về túi; tin
  **hết hạn sau 7 ngày** tự trả đồ không khóa về túi người bán (xử lý lười
  khi truy cập chợ); lịch sử mua/bán (đồ, giá, phí, đối tác, thời gian).
- **Tin mẫu demo**: seed sẵn ~11 tin rao từ demo players (đủ loại đồ/phẩm
  chất, cả vàng lẫn kim cương, đồ không khóa) để chợ không trống; seed
  idempotent theo `seed_key`, tin mẫu còn active được gia hạn khi server
  khởi động lại, mua tin demo tiền về demo player.
- **Admin**: tab Admin có mục Chợ thế giới xem toàn bộ tin đang rao +
  giao dịch gần đây, gỡ tin vi phạm (đồ trả người bán, ghi audit
  `market.listing.remove`).
- Bảng mới `market_listings` + `market_transactions` (`create_all` tự tạo,
  không migration). Số lượng khóa lưu trong `save_data` JSONB:
  `bound_inventory`, `bound_pet_eggs`, `bound_enhancement_stones`,
  `bound_wings`/`unbound_wings` (`inventory`/`pet_eggs`/
  `enhancement_stones`/`owned_wings` vẫn là tổng để tương thích ngược).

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
| `guilds` | id, name (unique), tag (unique), description, leader_id, is_open, level, points, created_at |
| `guild_members` | id, guild_id (FK), user_id (FK unique — 1 bang/người), role (`leader`/`deputy`/`member`), contribution, joined_at |
| `guild_join_requests` | id, guild_id + user_id (unique), created_at |
| `guild_chat` | id, guild_id (FK), user_id, username, display_name, message (≤300), created_at |
| `guild_boss_states` | id, guild_id + boss_date (unique, ngày VN), boss_name, max_hp, damage_total, defeated, `contributions` **JSONB** |
| `world_boss_events` | id, slot_key (unique, vd `2026-12-23T19` hoặc `manual-<ts>`), boss_name, max_hp, damage_total, defeated, manual, starts_at, ends_at |
| `world_boss_damage` | id, event_id + user_id (unique), username, display_name, damage, attempts, claimed |
| `arena_matches` | id, user_id + idempotency_key (unique), opponent_id, won, rating_before/after, `result` **JSONB** |
| `market_listings` | id, seller_id (FK), item_id, category (weapon/armor/charm/consumable/egg/wing/stone), quantity, enhancement_level (+N), currency (gold/gems), unit_price (đơn giá), status (active/sold/cancelled/expired/removed), seed_key (unique, tin mẫu demo), buyer_id, created_at, expires_at (+7 ngày), sold_at |
| `market_transactions` | id, listing_id (FK SET NULL), seller_id/buyer_id (FK SET NULL) + snapshot username/display_name, item_id, quantity, enhancement_level, currency, unit_price, total_price, fee (5%), seller_received, created_at |

Bảng mới được `create_all` tự tạo khi khởi động (không Alembic), nằm trong
schema `kingdom` khi dùng chung PostgreSQL như các bảng cũ.

`save_data` chứa: `upgrades` (vitality/power/fortune/swiftness),
`owned_skins`, `selected_skin`, `achievements`, trạng thái daily/quest
(ngày UTC, streak, tiến độ + đã nhận thưởng hay chưa) và các khóa mở rộng
`gems`, `wallet_transactions` (tối đa 50), `owned_effects`,
`selected_effect`, `inventory` (item_id → số lượng), `equipment`
(weapon/armor/charm), `map_progress`, `character_class`
(fighter/archer/mage/null), `stat_allocation`, `skill_loadout` (tối đa 4
kỹ năng chủ động), `enhancement_stones`, `enhancements` (item_id → cấp
đập +0..15) và khóa 3 gói mở rộng: `pets` (pet_id → level/xp/shards),
`selected_pet`, `pet_eggs`, `owned_mounts`, `selected_mount`, `owned_wings`,
`selected_wing`, `wing_enhancements`, `arena` (rating/wins/losses/lượt ngày),
`guild_buff` (snapshot buff bang đồng bộ khi thao tác bang), khóa chợ thế giới `bound_inventory`/`bound_pet_eggs`/`bound_enhancement_stones`/`bound_wings`/`unbound_wings` (phần đồ KHÓA trong tổng; thiếu khóa = không khóa hết), `tower`
(best_floor/total_runs/khóa idempotency), `checkin` (ngày điểm danh).
Mọi khóa mới đều nằm trong JSONB nên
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
| POST | `/api/runs` | nộp kết quả trận → `{run,mode,map_id,difficulty,rewards:{bank_gold,xp,gems,stones,loot,level,levels_gained,stat_points_gained,...},profile,duplicate}`. Body mở rộng `mode` (`defense`/`hunt`), `map_id`, `difficulty`, `zones_cleared` — client cũ không gửi vẫn chạy mặc định thủ thành/map đầu/thường. Server kiểm tra map đã mở khóa, validate theo mode, quay loot và cộng vào túi đồ |
| GET | `/api/maps` | `{maps:[{id,name,theme,monsters,boss_name,zones,recommended_level,unlock_*,unlocked,progress}], difficulties:[...]}` (khách xem được, `unlocked` theo tài khoản nếu có token) |
| GET | `/api/shop` | `{bank_gold,gems,enhancement_stones,enhancements,character,rarities,upgrades,owned_skins,selected_skin,owned_effects,selected_effect,inventory,equipment,equipment_stats,weapon_type,catalog}` — catalog gồm nâng cấp/skin/hiệu ứng/trang bị (có `weapon_type`/`slot`/`rarity`+`rarity_label`/`rarity_color`/`stats`)/tiêu hao/gói đá, mỗi món có `currency` gold/gems |
| POST | `/api/shop/purchase` | `{item_id}` → `{shop,profile}`. Skin/hiệu ứng đã có = chọn (hiệu ứng chọn lại = tắt); trang bị/tiêu hao vào túi đồ, trang bị mua lần đầu tự mặc nếu hợp lớp; gói đá cộng `enhancement_stones` |
| GET | `/api/wallet` | `{gems,bank_gold,simulated:true,note,packages,transactions}` |
| POST | `/api/wallet/topup` | `{package_id,idempotency_key}` nạp kim cương **giả lập** → `{wallet,profile,transaction,duplicate}`; gửi trùng key không cộng lần hai |
| GET | `/api/inventory` | `{inventory,items (kèm `enhancement_level`/`display_name`/stats sau đập/`next_stats`),equipment,equipment_stats,weapon_type,character,enhancement_stones,enhancements,max_enhancement,rarities,gems,bank_gold}` |
| POST | `/api/inventory/equip` | `{item_id}` trang bị (validate sở hữu + slot + vũ khí đúng loại của lớp) |
| POST | `/api/inventory/enhance` | `{item_id,stones:1..10}` đập đồ +N → `{enhancement:{rolls,chance,success_roll,success,previous_level,new_level,display_name,stones_remaining,chance_range},inventory,profile}` |
| GET | `/api/character` | `{character:{class,classes,level,max_level:60,xp*,stat_points_*,allocation,base_stats,final_stats,skills[12],skill_loadout,passive_stats,enhancement_stones,...},profile}` |
| POST | `/api/character/class` | `{character_class}` chọn lớp lần đầu miễn phí, đổi lớp 50 kim cương, tháo vũ khí không hợp lớp |
| POST | `/api/character/allocate` | `{stat,points}` cộng điểm chỉ số (dame/giáp/tầm/phép/máu/tốc độ) |
| POST | `/api/character/reset-stats` | tẩy toàn bộ điểm, tốn 500 vàng |
| POST | `/api/character/skill-loadout` | `{skill_ids}` tối đa 4 kỹ năng chủ động/chiêu cuối đã mở khóa của lớp |
| POST | `/api/inventory/unequip` | `{slot}` tháo trang bị |
| POST | `/api/inventory/consume` | `{item_id}` dùng vật phẩm tiêu hao (bình máu), trừ túi đồ |
| GET | `/api/daily` | `{can_claim,streak,quests:[...]}` |
| POST | `/api/daily/claim` | nhận thưởng đăng nhập ngày |
| POST | `/api/quests/{quest_id}/claim` | nhận thưởng nhiệm vụ (`daily_kills` 100, `daily_wave` 5, `daily_towers` 3) |
| GET | `/api/config` | `{config:{difficulty,monster_hp,monster_damage,gold_reward,xp_reward,tower_cost,boss_every}}` |
| GET | `/api/announcements` | thông báo đang active |
| GET | `/api/companions` | `{companions:{pets,selected_pet,pet_eggs,egg_price_gems,mounts,wings,companion_stats,...},profile}` |
| POST | `/api/companions/pet/select` | `{item_id\|null}` chọn pet ra trận / cho nghỉ |
| POST | `/api/companions/egg/hatch` | `{count:1..10}` ấp trứng, server quay phẩm chất; trùng → mảnh + XP |
| POST | `/api/companions/mount/select` | `{item_id\|null}` chọn thú cưỡi (mua qua `/api/shop/purchase`) |
| POST | `/api/companions/wing/select` | `{item_id\|null}` đeo/tháo cánh (đập cánh qua `/api/inventory/enhance` với item_id cánh) |
| GET | `/api/arena` | `{arena:{rating,wins,losses,matches_left},opponents:[bản sao AI],leaderboard}` |
| POST | `/api/arena/submit` | `{idempotency_key,opponent_id,won,duration_seconds,hp_remaining_pct,damage_dealt}` → ELO + thưởng, tối đa 10 trận/ngày |
| GET | `/api/guilds` | `{guilds,my_guild,join_requests,pending_guild_ids,create_cost_gold}` |
| POST | `/api/guilds` | tạo bang `{name,tag,description,is_open}` tốn 5.000 vàng |
| POST | `/api/guilds/{id}/join` | vào thẳng (bang mở) hoặc gửi đơn (bang kín) |
| POST | `/api/guilds/requests/approve` · `/reject` | bang chủ/phó bang duyệt đơn `{user_id}` |
| POST | `/api/guilds/leave` · `/kick` · `/role` | rời bang / bang chủ đuổi / bổ nhiệm phó bang |
| DELETE | `/api/guilds/mine` | bang chủ giải tán bang |
| GET/POST | `/api/guilds/chat` | đọc 50 tin gần nhất / gửi tin (≤300 ký tự, rate limit) |
| POST | `/api/guilds/contribute` | `{currency:gold\|gems,amount}` cống hiến tăng cấp/buff bang |
| GET | `/api/guilds/boss` | boss bang hôm nay + bảng đóng góp + lượt còn |
| POST | `/api/guilds/boss/damage` | `{idempotency_key,damage,duration_seconds}` nộp sát thương (3 lượt/ngày) |
| POST | `/api/guilds/boss/claim` | nhận thưởng boss bang theo đóng góp (1 lần/ngày) |
| GET | `/api/world-boss` | `{active,previous,schedule:{hours_vn,next_*},event}` — khách xem được |
| POST | `/api/world-boss/damage` | nộp sát thương boss thế giới đợt đang diễn ra |
| POST | `/api/world-boss/claim` | nhận thưởng theo hạng sát thương (1 lần/đợt) |
| GET | `/api/events` | `{event:Tuần lễ Săn Boss,checkin:{day,next_day,can_claim,rewards[7]}}` |
| POST | `/api/events/checkin` | điểm danh nhận quà ngày (1 lần/ngày VN) |
| GET | `/api/tower` | `{tower:{best_floor,total_runs},leaderboard}` |
| POST | `/api/tower/submit` | `{idempotency_key,floor,kills,duration_seconds,score}` nộp kết quả tháp |
| GET | `/api/market?q=&category=&rarity=&currency=&sort=newest\|price_asc\|price_desc&page=&page_size=24` | tin rao active + phân trang + meta (phí 5%, hạn 7 ngày, tối đa 20 tin) — khách xem được |
| POST | `/api/market/listings` | `{item_id,quantity,currency:gold\|gems,unit_price}` đăng rao bán đồ KHÔNG KHÓA, ký gửi trừ đồ ngay → `{listing,profile,inventory,companions,balances}` |
| GET | `/api/market/mine` | `{listings:[tin đang rao của tôi],history:[lịch sử mua/bán],balances,meta}` |
| POST | `/api/market/listings/{id}/buy` | `{quantity?}` mua đứt/một phần, phí chợ 5% trừ tiền người bán, đồ nhận không khóa kèm +N → `{listing,transaction,profile,...}`; đã bán/hết hạn 409 |
| DELETE | `/api/market/listings/{id}` | hủy tin rao của mình, đồ ký gửi trả về túi |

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
| GET | `/api/admin/market` | toàn bộ tin rao active + giao dịch gần đây |
| DELETE | `/api/admin/market/listings/{id}` | gỡ tin vi phạm, đồ trả người bán, ghi audit |
| POST | `/api/admin/world-boss/start` | `{boss_name,max_hp,duration_minutes}` mở đợt boss thế giới thủ công (demo ngoài lịch 9/13/19/21h VN), ghi audit |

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
