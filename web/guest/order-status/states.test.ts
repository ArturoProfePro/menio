import { describe, expect, it } from "vitest";

import { screenForStatus } from "./states";

describe("screenForStatus", () => {
  it("успешные статусы ведут на экран успеха", () => {
    for (const status of ["created", "accepted", "cooking", "ready", "completed"]) {
      expect(screenForStatus(status).kind).toBe("success");
    }
  });

  it("стоп-лист и POS-недоступность — отдельные экраны", () => {
    expect(screenForStatus("stop_list").kind).toBe("stop_list");
    expect(screenForStatus("pos_unavailable").kind).toBe("pos_unavailable");
  });

  it("ошибка и неизвестный статус ведут на экран ошибки", () => {
    expect(screenForStatus("pos_error").kind).toBe("error");
    expect(screenForStatus("something-new").kind).toBe("error");
  });

  it("у каждого экрана есть хотя бы одно действие", () => {
    for (const status of ["accepted", "pos_error", "stop_list", "pos_unavailable"]) {
      expect(screenForStatus(status).actions.length).toBeGreaterThan(0);
    }
  });
});
