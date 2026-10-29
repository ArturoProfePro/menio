import http from "k6/http";
import { check, sleep } from "k6";
import { randomUUID } from "k6/crypto";

// 200 одновременных гостей + 20 заказов/мин.
// BASE_URL и VENUE_ID задаются через -e.
export const options = {
  scenarios: {
    guests: {
      executor: "constant-vus",
      vus: 200,
      duration: "5m",
      exec: "guest",
    },
    orders: {
      executor: "constant-arrival-rate",
      rate: 20,
      timeUnit: "1m",
      duration: "5m",
      preAllocatedVUs: 20,
      maxVUs: 40,
      exec: "order",
    },
  },
  thresholds: {
    http_req_duration: ["p(95)<500"],
    http_req_failed: ["rate<0.001"],
    checks: ["rate>0.99"],
  },
};

const BASE = __ENV.BASE_URL || "http://localhost:8000";
const VENUE = __ENV.VENUE_ID || "demo-venue";

export function guest() {
  const res = http.get(`${BASE}/api/v1/menu?venue_id=${VENUE}`);
  check(res, { "menu 200": (r) => r.status === 200 });
  sleep(1);
}

export function order() {
  const clientOrderId = randomUUID();
  const payload = JSON.stringify({
    client_order_id: clientOrderId,
    venue_id: VENUE,
    table_label: String((__VU % 20) + 1),
    cart: { lines: [{ pos_id: "p-1", quantity: 1 }] },
  });

  const created = http.post(`${BASE}/api/v1/orders`, payload, {
    headers: { "Content-Type": "application/json" },
  });
  check(created, { "order 201": (r) => r.status === 201 || r.status === 200 });

  if (created.status < 300) {
    const body = created.json();
    const status = http.get(`${BASE}/api/v1/orders/${body.id}`);
    check(status, { "status 200": (r) => r.status === 200 });
  }
}
