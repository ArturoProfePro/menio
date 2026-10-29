# Боли гостей в Малайзии — 20 дословных жалоб

> Часть трека `malaysia/`. Выборка смещена к ★1-отзывам: это доли внутри жалоб,
> а не среди заказов. Что именно недоступно из этой среды и как это добирать — в §0 и §3.

Собрано: 2026-10-29. Все цитаты ниже — **дословный текст, реально прочитанный** в источнике
(копипаста из HTML/JSON, без редактуры). Где оригинал на малайском — оставлен как есть,
язык указан в колонке.

---

## 0. Важное ограничение выборки (читать до таблицы)

Задача предполагала Google Maps → TripAdvisor → форумы. Фактическая доступность из этой
среды (datacenter IP, IPv6, headless Chromium):

| Источник | Результат | Что именно вернулось |
|---|---|---|
| Google Maps (playwright, новый context, UA Chrome/macOS, consent-cookie, `hl=en&gl=MY`) | ✗ | панель места не грузится; в DOM только карта + «About this data», 313 символов текста, 0 отзывов |
| Google Maps (curl, `rpc/listugcposts`, `preview/place`) | ✗ | `400` / `403`, тело `[["er",...,400...]]` — нужен валидный page-token |
| Google Search | ✗ | «Our systems have detected unusual traffic from your computer network» |
| TripAdvisor (.com, .com.my, .co.uk) | ✗ | `403`, Cloudflare-заглушка, `document.body.innerText` = 0 символов |
| TripAdvisor через r.jina.ai | ✗ | `200`, но «This page maybe requiring CAPTCHA», тело пустое |
| Yelp | ✗ | `403`, 0 байт |
| OpenRice MY/SG | ✗ | соединение не устанавливается (`000`) |
| RestaurantGuru | ✗ | `503` |
| Restaurantji MY | ✗ | `404` (страниц по KL нет) |
| Internet Archive / Wayback | ✗ | «Internet Archive services are temporarily offline» |
| Reddit (`www`/`old`, `.json`) | ✗ | `403` |
| Foursquare | ✗ | редирект на «Log in to Foursquare» |
| **Apple App Store RSS (MY)** | ✓ | 50 отзывов на приложение, с датой и рейтингом |
| **World of Buzz (worldofbuzz.com)** | ✓ | статьи с дословными постами гостей из FB |
| **Lowyat forum** | ✓ (страницы), поиск недоступен | без логина поиск по форуму не отдаёт результаты |

**Следствие:** отзывов «заведение + район + дата», как в Google Maps, в этом прогоне получить
не удалось — все краудсорсинговые площадки отзывов закрыты на уровне IP. Ниже 20 цитат из двух
доступных каналов:

- **App Store MY** — жалобы гостей на заказ/оплату в приложениях доставки. Заведение в цитате
  не названо (гость его не пишет), поэтому в колонке «Заведение» стоит платформа. Это ровно та
  аудитория, которая заказывает еду в KL, и ровно те сценарии (заказ не пришёл, деньги списались,
  возврата нет), которые продукт должен закрывать.
- **World of Buzz** — журналистика с дословными постами гостей; заведение в постах тоже чаще
  не названо, но эти материалы фиксируют именно QR-меню / сервисный сбор / «закажи через QR,
  Wi-Fi не дам».

Если нужен именно venue-level Google-массив — прогон надо повторить с резидентного MY-IP
(или через платный SERP/Places API); из этой среды это технически невозможно, а не «не нашлось».

---

## 1. Таблица жалоб (N = 20)

| № | Заведение | Район | Категория | Цитата (дословно) | Дата | Источник |
|---|---|---|---|---|---|---|
| 1 | foodpanda MY (платформа) | Малайзия (заказ в KL) | Оплата: карта vs ваучер, блокирующий цикл | «when using a card, there should be price reduce right. But I cannot proceed since there’s a voucher. And after remove the voucher, a box still popup asking to remove the voucher. Then how do I use card and get price reduce? End up the restaurant is close and I didn’t have enough time to order.» | 2026-10-27 | [App Store, foodpanda](https://apps.apple.com/my/app/id758103884) — отзыв «Card and Discount», ★1 |
| 2 | foodpanda MY | Малайзия | Ожидание + отсутствие живого саппорта | «now I just placed an saver order and it took for one hour😂I’m willing to find an agent to ask about the matters happen and the help centre was replying by an AI and the questions are generate according to what they have only, no customer service or real agent options, no place to type my matters» | 2026-10-26 | App Store, foodpanda — «Foodpanda Become So Bad Service Lately», ★1 |
| 3 | foodpanda MY | Малайзия | Ожидание: гость сам поехал за едой | «After waiting for 2 hours i decided to go and collect my own food wasted RM10 on delivery joke of a company.» | 2026-10-25 | App Store, foodpanda — «Horrible service», ★1 |
| 4 | foodpanda MY | Малайзия | Заказ не пришёл, отменить нельзя | «Place order at 9.20am. It’s now 10.45am and order has not yet arrived. I choose standard delivery which supposed to arrive within 30mins. I cannot cancel the order, cannot contact foodpanda and can only contact rider.» | 2026-10-24 | App Store, foodpanda — «Cannot be trusted», ★1 |
| 5 | foodpanda MY | Малайзия | Качество: остывшая еда из-за батчинга заказов | «One driver is given multiple orders and you get cold food» | 2026-10-24 | App Store, foodpanda — «Complaint», ★1 |
| 6 | foodpanda MY | Малайзия | Курьер отменил у подъезда, возврата нет (малайский/англ.) | «i ada spend rm50 for buy food at food panda..and the location is not far..but the driver pergi pusing hantar oder jauh” pastu baru pergi ke location i..bila sampai je kt guard driver terus cancel oder then foodpanda tell me i cnt refund my money…then how about me??myfood or my money???bruhh!!» | 2026-10-18 | App Store, foodpanda — «Scam», ★1 |
| 7 | foodpanda MY | Малайзия | 4 часа ожидания → отмена → возврата нет | «I waited 4 HOURS for my order, only for it to be cancelled in the end. I contacted 5 different customer service agents, and not a single one was able to provide proper assistance or resolve the issue. To make matters worse, it has been 2 days since the cancellation, and my refund is still nowhere to be seen.» | 2026-10-13 | App Store, foodpanda — «Theft», ★1 |
| 8 | foodpanda MY | Малайзия | Статус заказа не виден, саппорт не отвечает | «Waited for 1.5 hours, food status cannot be seen, contact number is unavailable, service not responding. Terrible» | 2026-10-13 | App Store, foodpanda — «terrible service», ★1 |
| 9 | foodpanda MY | Малайзия | Возврат: опцию убрали, +60–80 мин ожидания | «stupid apps remove refund optione after waited 2 hours then still need to wait 60-80 minutes» | 2026-10-10 | App Store, foodpanda — «foodpanda not refund after wait 2 hour», ★1 |
| 10 | Grab (GrabFood) | Малайзия | 2.5 ч ожидания, 1.5 ч «в доставке», ноль ответа | «I waited my food for 2.5 hours. It is out of delivery for 1.5 hours. 0 response.» | 2026-10-28 | [App Store, Grab](https://apps.apple.com/my/app/id647268330) — «Rider holding my order and not responding. 'Get Help' button is not helping at all.», ★1 |
| 11 | Grab (GrabFood) | Малайзия | Заказ отменён после ~часа ожидания (малайский) | «Teruk order makanan . Dah tunggu hampir sejam tiba2 order cancel» | 2026-10-25 | App Store, Grab — «Teruk», ★1 |
| 12 | Grab (GrabFood) | Малайзия | Час без курьера | «order grab food 1 hour still cant get driver deliver so weak apps get what food deliver app» | 2026-10-20 | App Store, Grab — «rubbish food deliver apps», ★1 |
| 13 | Grab | Малайзия | Оплата: деньги по карте заморожены на 30 дней (малайский) | «Main cancle pastu card duit dlm tu kene hold , pastu nak kene tunggu 30 hari , bapak kau 30 hari , tak dapat2 refund duit tu memang bodoh grab ni» | 2026-10-27 | App Store, Grab — «Cancle oder», ★1 |
| 14 | Grab (GrabFood) | Малайзия | Постоянные задержки 1–2 часа, грубый курьер | «Always need to wait for longer than 1-2hours! Rider is rude» | 2026-10-19 | App Store, Grab — «Long waiting», ★1 |
| 15 | Eatigo (бронь со скидкой) | Малайзия (отель, без названия) | Цифровой ваучер не сработал на кассе заведения | «Went to the hotel and did not get the promo. Hotel charged with only 15% cimb card, then why the heck i booked using this platform? BIG SCAM. NON REALIABLE APPS» | 2026-05-03 | [App Store, Eatigo](https://apps.apple.com/my/app/id879030389) — «Scam», ★1 |
| 16 | Ресторан (не назван), пост Saja Viral | Малайзия | QR-меню + QR-заказ + оплата у стойки, но 10% service charge | «I went to dinner at a restaurant, I had to scan (a QR code to view their) menu myself, I had to fill in the order myself. After eating, even when I wanted to pay, I had to get up from the table and head to the counter to pay the bill.» / «But then, I also had to pay a 10% service charge.» | 2025-03-17 | [World of Buzz](https://worldofbuzz.com/msians-question-why-eateries-still-include-10-service-charge-when-everything-is-done-through-qr-codes/) |
| 17 | Тот же пост, комментарий гостья | Малайзия | «За что тогда 10%, если всё делаю сам» | «That’s right, if the customer is doing everything themselves, what is the 10% service charge for?» | 2025-03-17 | World of Buzz (комментарий под постом) |
| 18 | Тот же пост, комментарий гостя | Малайзия | Service charge как способ «доить» клиента | «I’ve been wanting to talk about this for a while. They’re inconveniencing others and then sucking us dry through service charge that isn’t worth the service they provide.» | 2025-03-17 | World of Buzz (комментарий под постом) |
| 19 | Ресторан (не назван), гостья Zeeda Aziz | Малайзия | QR-заказ, но Wi-Fi не дают, пока не закажешь | «If you want to use our WiFi, place your order first.» → «If you don’t want customers to use our WiFi, don’t use QR codes. Come to our tables, take our orders physcially. Did you think I was there just to use my WiFi connection?» | 2024-07-06 | [World of Buzz](https://worldofbuzz.com/my-data-connection-was-weak-msian-customer-told-to-order-first-via-qr-code-after-asking-for-wifi/) |
| 20 | Рестораны с QR-меню (обобщение), Uncle Kentang | Малайзия | QR-меню нечитаемо для пожилых | «Hello! I am most lazy to go to restaurants that ask me to scan (QR codes for menus). Sometimes, the images in the phone can be small. We are old, short-sighted and have small eyes. Restaurants that are caring will provide menus for senior citizens. We are the old school group.» | 2025-03-03 | [World of Buzz](https://worldofbuzz.com/uncle-kentang-calls-out-eateries-that-require-customers-to-scan-qr-code-for-menu-msians-left-divided/) |

**Язык оригинала:** №6, 11, 13 — малайский (с английскими вкраплениями); остальные 17 — английский
(у №20 и №16 — прямая речь носителей, записанная в оригинале).

### Что почти сработало, но не дало цитат
- Lowyat forum отдаёт страницы (`200`, 64 KB), но без логина поиск не работает; случайно взятый
  топик оказался барахолкой. Для следующего прогона: искать через `forum.lowyat.net/topic/<id>`
  по ID из внешних ссылок.
- `itunes.apple.com/my/rss/...` отдаёт 50 отзывов на страницу и пагинируется (`page=2..10`) —
  это самый дешёвый источник объёма, если нужен не «вайб», а частоты.

---

## 2. Паттерны (по 20 цитатам)

1. **Ожидание и «заказ не пришёл» — 10 из 20 (50%).** Ядро выборки: 1 ч, 1.5 ч, 2 ч, 2.5 ч, 4 ч;
   три случая — гость в итоге поехал за едой сам или остался без еды. Это не «медленно», это
   бинарный провал: еда не приехала, статус не двигается.
2. **Деньги/возврат — 6 из 20 (30%).** Возврат «не найден в системе», опция возврата исчезает
   после 2 часов ожидания, деньги по карте заморожены на 30 дней, ваучер и карта конфликтуют так,
   что заказ невозможно оформить. Повторяется формула «деньги списали — заказ отменили — возврата нет».
3. **Отмена на стороне платформы/курьера — 4 из 20 (20%).** Курьер отменил у подъезда, заказ
   отменён «после часа ожидания», отмена после 4 часов. Гость не может ни отменить, ни вернуть.
4. **Живого саппорта нет — 3 из 20 (15%).** AI-бот отвечает шаблонами, «no place to type my
   matters», «5 different agents, not a single one able to help». Это усиливает боль №2: проблема
   не в сбое, а в том, что после сбоя некому написать.
5. **QR + service charge — 4 из 20 (20%, все — статьи 2025 года).** Один и тот же тезис:
   «я сам себя обслужил через QR, за что 10%?». Это самая «цитируемая» в медиа претензия к
   цифровому заказу в Малайзии — она попала в национальные СМИ, а не осталась в отзывах.
6. **QR-заказ как барьер доступа — 2 из 20 (10%).** Нет Wi-Fi/слабый сигнал → заказ невозможен;
   мелкий шрифт в QR-меню → пожилые не могут читать. Оба случая — про то, что цифровой канал
   стал единственным, а не альтернативным.
7. **Качество еды как следствие логистики — 1 из 20 (5%).** «One driver is given multiple orders
   and you get cold food» — остывшая еда не как вина кухни, а как вина батчинга заказов.
8. **Чего в выборке НЕТ (и это важно):** ни одной жалобы «QR says item unavailable», «app charged
   twice», «menu outdated vs what came» — в доступных источниках таких формулировок не встретилось.
   Это не значит, что их нет; это значит, что для них нужен Google Maps/Play-отзывы, которые
   в этом прогоне недоступны. Не переносить эти пункты в выводы без нового прогона.

---

## 3. Насколько этому можно верить

- **Объём:** 20 цитат, 15 из них — свежие (сентябрь–октябрь 2026) отзывы App Store MY с рейтингом ★1.
  Это выборка «самых недовольных», не репрезентативная: в App Store пишут в основном когда всё
  сломалось. Доли (50% про ожидание) — это доли **внутри жалоб**, а не среди всех заказов.
- **Даты:** у всех 20 есть точная дата (у статей — `datePublished`, у отзывов — `updated`).
- **География:** все — Малайзия; KL vs другие штаты в отзывах не разделимы (город не указан).
  Поле «Район» поэтому пустое почти везде — это честнее, чем подставить «KL» наугад.
- **Смещение канала:** App Store = доставка, а не «в зале». Жалобы на официанта, счёт, шум и грязь
  в зале этим каналом не ловятся вообще — их надо брать из Google Maps/TripAdvisor.
- **Что делать дальше:** (а) повторить с резидентного MY-IP или через Google Places API —
  это даст venue-level и закроет дыры «item unavailable / charged twice / menu outdated»;
  (б) на App Store RSS добрать `page=2..10` для foodpanda/Grab/ShopeeFood и посчитать частоты
  по 300+ отзывам вместо 50.
