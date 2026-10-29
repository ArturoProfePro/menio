"use client";

import { useState, type FormEvent } from "react";

import {
  OnboardingValidationError,
  redactApiKey,
  submitOnboarding,
  type OnboardingApi,
  type OnboardingInput,
  type OnboardingResult,
  type Provider,
} from "./onboarding";

type Step = "form" | "submitting" | "done" | "error";

export function OnboardingWizard({
  api,
  onDone,
}: {
  api: OnboardingApi;
  onDone?: (result: OnboardingResult) => void;
}) {
  const [provider, setProvider] = useState<Provider>("poster");
  const [baseUrl, setBaseUrl] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [login, setLogin] = useState("");
  const [step, setStep] = useState<Step>("form");
  const [errors, setErrors] = useState<string[]>([]);
  const [result, setResult] = useState<OnboardingResult | null>(null);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setErrors([]);
    setStep("submitting");

    const input: OnboardingInput = { provider, baseUrl, apiKey, login: login || undefined };
    try {
      const connected = await submitOnboarding(api, input);
      setResult(connected);
      setStep("done");
      onDone?.(connected);
    } catch (caught) {
      if (caught instanceof OnboardingValidationError) {
        setErrors(caught.errors);
      } else {
        setErrors(["Не удалось подключиться к POS. Проверьте ключ и адрес."]);
      }
      setStep("error");
    }
  }

  if (step === "done" && result) {
    return (
      <section data-onboarding-step="done">
        <h2>Готово</h2>
        <p>{result.message}</p>
        <p>
          Импортировано: категорий {result.categories}, позиций {result.items}.
        </p>
      </section>
    );
  }

  return (
    <section data-onboarding-step={step}>
      <h2>Подключение POS</h2>
      <form onSubmit={onSubmit} autoComplete="off">
        <label>
          POS
          <select
            value={provider}
            onChange={(event) => setProvider(event.target.value as Provider)}
          >
            <option value="poster">Poster</option>
            <option value="iiko">iiko</option>
          </select>
        </label>

        <label>
          Адрес POS
          <input
            type="url"
            inputMode="url"
            value={baseUrl}
            onChange={(event) => setBaseUrl(event.target.value)}
            placeholder="https://api.poster.ru"
            required
          />
        </label>

        <label>
          API-ключ
          <input
            type="password"
            value={apiKey}
            onChange={(event) => setApiKey(event.target.value)}
            autoComplete="off"
            spellCheck={false}
            required
          />
        </label>

        <label>
          Логин (если нужен)
          <input
            type="text"
            value={login}
            onChange={(event) => setLogin(event.target.value)}
            autoComplete="off"
          />
        </label>

        <button type="submit" disabled={step === "submitting"}>
          {step === "submitting" ? "Проверяем ключ…" : "Проверить и импортировать"}
        </button>
      </form>

      {apiKey ? <p>Ключ: {redactApiKey(apiKey)}</p> : null}

      {errors.length > 0 ? (
        <div role="alert">
          <p>Не получилось подключить POS:</p>
          <ul>
            {errors.map((error) => (
              <li key={error}>{error}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  );
}
