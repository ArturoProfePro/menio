import { describe, expect, it, vi } from "vitest";

import {
  OnboardingValidationError,
  redactApiKey,
  submitOnboarding,
  validateOnboarding,
  type OnboardingApi,
  type OnboardingInput,
} from "./onboarding";

const input: OnboardingInput = {
  provider: "poster",
  baseUrl: "https://api.poster.test",
  apiKey: "super-secret-key",
};

describe("validateOnboarding", () => {
  it("принимает корректный ввод", () => {
    expect(validateOnboarding(input)).toEqual([]);
  });

  it("объясняет ошибку ключа и адреса человеческим текстом", () => {
    const errors = validateOnboarding({
      ...input,
      baseUrl: "not-a-url",
      apiKey: "short",
    });

    expect(errors.join(" ")).toContain("корректный адрес");
    expect(errors.join(" ")).toContain("слишком короткий");
  });
});

describe("redactApiKey", () => {
  it("не показывает ключ целиком", () => {
    const masked = redactApiKey("super-secret-key");
    expect(masked).toBe("••••-key");
    expect(masked).not.toContain("super");
    expect(redactApiKey("")).toBe("");
  });
});

describe("submitOnboarding", () => {
  it("валидирует до вызова API и тримит ключ", async () => {
    const api: OnboardingApi = {
      connect: vi.fn(async () => ({
        provider: "poster",
        status: "connected",
        categories: 1,
        items: 1,
        message: "ok",
      })),
    };

    await submitOnboarding(api, { ...input, apiKey: `  ${input.apiKey}  ` });
    expect(api.connect).toHaveBeenCalledWith({
      ...input,
      apiKey: input.apiKey,
      login: undefined,
    });
  });

  it("не вызывает API при ошибке валидации", async () => {
    const api: OnboardingApi = { connect: vi.fn() };

    await expect(submitOnboarding(api, { ...input, apiKey: "" })).rejects.toBeInstanceOf(
      OnboardingValidationError,
    );
    expect(api.connect).not.toHaveBeenCalled();
  });
});
