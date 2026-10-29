# KL: выборка заведений — меню, QR-заказ, платформа

> Часть трека `malaysia/`. Метод и ограничения — в шапке файла, экономика — в `01-kl-market.md`.

Дата проверки: 2026-10-29. Города: Bangsar, Bukit Bintang, Mont Kiara, KLCC.
Метод: прямой fetch сайта (curl) + разбор ссылок/iframe/скриптов, для JS-страниц — headless Chromium. Страницы за Cloudflare и Instagram-био читались через `r.jina.ai`.
Проверялись только публично доступные каналы; QR-код со стола физически не сканировался.

## Таблица

| Заведение | Район | Тип | Сайт | QR/онлайн-меню | Платформа | Заказ+оплата? | Источник (URL) | Статус |
|---|---|---|---|---|---|---|---|---|
| Antipodean Bangsar | Bangsar | cafe | antipodeancoffee.com | Интерактивное меню + заказ/оплата (me&u); на самом сайте — фото-меню и доставка foodpanda/Grab | me&u (meandu.app) | Да | https://www.meandu.app/antipodeanbs/menu ; https://antipodeancoffee.com/index.php/cafes/antipodean-malaysia | проверено |
| Lisette's Café & Bakery | Bangsar | cafe (vegetarian) | lisettes.com.my | Меню + корзина, delivery/pickup | Tsunago (white-label eats.thesocialgroup.com.my) + Stripe/FPX [1] | Да | https://eats.thesocialgroup.com.my/#/3/home ; https://lisettes.com.my/ | проверено |
| VCR Bangsar | Bangsar | cafe | vcr.my | HTML-меню по каждому outlet, без заказа | — (сайт) | Нет | https://vcr.my/menu/askthebarista/vcr-bangsar/ | проверено |
| Yellow Brick Road (Bukit Damansara) | Bangsar / Bukit Damansara | cafe | yellowbrickroad.my | HTML-меню на 3 outlet'а, без заказа | — (Wix) | Нет | https://www.yellowbrickroad.my/outletmenus | проверено |
| Nasi Kandar Pelita (Bangsar) | Bangsar | mamak | pelita.com.my | Меню на сайте; скрытая ссылка «Order now» ведёт в приложение | DodoPOS (dodopos.info) | Заказ в приложении; оплата не подтверждена | https://www.pelita.com.my/ ; https://dodopos.info/app1/ | проверено частично |
| Bijan Bar & Restaurant | Bukit Bintang | fine dining | bijanrestaurant.com.my | HTML-меню; бронь через inline, заказа нет | inline.app (бронь) | Нет | https://www.bijanrestaurant.com.my/menu | проверено |
| Feeka Coffee Roasters | Bukit Bintang | cafe | нет сайта | не найдено (IG/FB — логин-стена) | — | Не проверено | — | не проверено |
| Lot 10 Hutong | Bukit Bintang | food court | lot10hutong.com | Каталог-меню на Shopify (коллекция All Menu — 0 товаров), заказа нет | Shopify (витрина) | Нет | https://lot10hutong.com/collections/all-menu | проверено |
| Jalan Alor (уличные точки) | Bukit Bintang | street food | нет сайта | не найдено | — | Не проверено | — | не проверено |
| Cotta | Mont Kiara | casual (rooftop) | cotta.com.my | Меню + онлайн-заказ delivery/takeaway | Beep (beepit.com) | Да (card/e-wallet) | https://cotta.beepit.com ; https://cotta.com.my/ | проверено |
| VCR Stacks Mont Kiara | Mont Kiara | cafe | vcr.my | HTML-меню, без заказа | — (сайт) | Нет | https://vcr.my/menu/askthebarista/vcr-stacks/ | проверено |
| Porto Romano (Mont Kiara) | Mont Kiara | casual (Italian) | portoromano.my | HTML-меню, без заказа | — (WordPress) | Нет | https://portoromano.my/menu/ | проверено |
| Kopenhagen Coffee (Mont Kiara) | Mont Kiara | cafe | kopenhagencoffee.com | Файлы/PDF меню; бронь через WhatsApp | Shopify (сайт) | Нет | https://www.kopenhagencoffee.com/pages/coffee-bars-menu | проверено |
| Dewakan | KLCC | fine dining | dewakan.my | HTML-меню дегустации; только бронь | inline.app (бронь) | Нет | https://dewakan.my/ | проверено |
| Nadodi | KLCC | fine dining | nadodikl.com | HTML-меню lunch/dinner; только бронь | SevenRooms (бронь) | Нет | https://nadodikl.com/ | проверено |
| Marini's on 57 | KLCC | fine dining | marinis57.com | Онлайн-меню не найдено; только бронь | собственная система брони | Нет | https://www.marinis57.com/ | проверено |
| Madam Kwan's (Suria KLCC) | KLCC | casual chain | madamkwans.com.my | Меню + онлайн-заказ delivery/pickup | собственная | Заказ да; оплата не подтверждена | https://www.madamkwans.com.my/order | проверено частично |
| K Fry Urban Korean (Suria KLCC) | KLCC | casual chain | kfry.my | Меню + заказ: dine-in/BYOD, takeaway, delivery | Aigens (orderonline.kfry.my) | Да (Card/FPX) | https://orderonline.kfry.my/home/brand/5726411046256640 | проверено |
| Din Tai Fung (Suria KLCC) | KLCC | casual chain | dintaifung.com.my | HTML-меню; бронь/локации, заказа нет | — (сайт) | Нет | https://www.dintaifung.com.my/menu/ | проверено |

## Резюме

**Выборка:** 19 заведений — Bangsar 5, Bukit Bintang 4, Mont Kiara 4, KLCC 6.
17 из 19 имеют живой сайт/страницу, 2 проверить не удалось (Feeka, Jalan Alor — нет сайта, только соцсети с логин-стеной).

**Заказ + оплата онлайн — 4 из 19 (21%):**
- Antipodean Bangsar — me&u, «order & pay online» (канал входа — QR или ссылка — не подтверждён);
- Lisette's — white-label Tsunago + Stripe/FPX (delivery/pickup, не со стола);
- Cotta — Beep, card/e-wallet (delivery/takeaway, не со стола);
- K Fry Suria KLCC — Aigens, Card/FPX, в конфиге включён режим `byod` (заказ со своего устройства).

**Именно «со стола» (QR/BYOD) подтверждён у 1 из 19 — K Fry.** У Antipodean me&u — веб-заказ, способ входа не подтверждён; Lisette's и Cotta — доставка/самовывоз.

Ещё 2 заведения принимают заказ онлайн, но оплату подтвердить не удалось: Madam Kwan's (delivery/pickup, собственное приложение) и Pelita (приложение DodoPOS, вход по номеру телефона).
Остальные 13 — без онлайн-заказа: меню/бронь, а у двух (Feeka, Jalan Alor) данных нет.

**Платформы:** единого доминанта нет.
- Заказ: me&u — 1, Beep — 1, Aigens — 1, Tsunago — 1, DodoPOS — 1, самописная — 1.
- Брони: inline.app — 2 (Bijan, Dewakan), SevenRooms — 1 (Nadodi), собственная — 1 (Marini's).
- StoreHub, Qashier, Eats365, FoodZaps, Slurp — **ни одного подтверждённого случая** в выборке. Это не значит, что их нет за стойкой: QR-точки часто не индексируются и не линкуются с сайта.

**Пробелы:**
1. **Стрит-фуд и фудкорты** (Jalan Alor, Lot 10 Hutong) — цифрового заказа нет; у Lot 10 только каталог-витрина.
2. **Популярные кафе без сайта** (Feeka) — единственный канал Instagram/Facebook, оба отдают логин-стену. Проверить QR невозможно.
3. **Fine dining** (Dewakan, Nadodi, Marini's, Bijan) — только бронирование, онлайн-заказа нет ни у одного.
4. **Сетевые приложения** (Pelita, Madam Kwan's) — заказ спрятан за логином/номером телефона, оплата не видна снаружи.
5. **Merchant's Lane** — закрыт навсегда (в био Instagram: «CLOSED PERMANENTLY»), поэтому исключён из таблицы.
6. **Village Park (Damansara Uptown)** — домен `villageparkofficial.com` из поискового индекса не резолвится (NXDOMAIN), сайта нет; к тому же это вне 4 районов. Не включён.
7. **The Qing** (Bamboo Hills), **Bumbu Bali** (Puchong), **Murni Discovery** (Subang) — вне 4 районов; **Enak KL** — сайт мёртв.

**Ограничение метода:** «QR со стола» достоверно определяется только физическим сканированием. Здесь зафиксированы веб-каналы, которые заведение само публикует; реальная доля QR-заказа в залах может быть выше, особенно у сети StoreHub/Qashier, не оставляющих следов на сайте.

[1] Имя вендора видно по S3-бакету `social-eats-production.tsunago.asia`; публичный сайт `tsunago.asia` с текущего IP не открывается, поэтому название платформы — по инфраструктурному признаку, а не по логотипу на странице.

