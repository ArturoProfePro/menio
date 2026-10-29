"use client";

import { useState, type FormEvent } from "react";

import { IconPlug } from "../components/AdminIcons";
import { Alert } from "../components/Feedback";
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
        <div className="card success-panel">
          <span className="success-mark">✓</span>
          <h2>Готово</h2>
          <p>{result.message}</p>
          <p>
            Импортировано: категорий {result.categories}, позиций {result.items}.
          </p>
        </div>
      </section>
    );
  }

  return (
    <section data-onboarding-step={step}>
      <div className="onboarding-grid">
        <aside className="card">
          <div className="card-body">
            <p className="eyebrow">Интеграция</p>
            <h2 className="step-title">Как это работает</h2>
            <div className="step-list">
              <div className="step-item">
                <span className="step-num">01</span>
                <div>
                  <strong>Проверяем ключ</strong>
                  <p>Backend делает безопасный запрос к POS и не показывает секрет в ответе.</p>
                </div>
              </div>
              <div className="step-item">
                <span className="step-num">02</span>
                <div>
                  <strong>Импортируем меню</strong>
                  <p>Категории, позиции и цены подтягиваются в вашу точку.</p>
                </div>
              </div>
              <div className="step-item">
                <span className="step-num">03</span>
                <div>
                  <strong>Заказы идут в POS</strong>
                  <p>После подключения заказ с QR-стола уходит на кухню автоматически.</p>
                </div>
              </div>
            </div>
            <div className="security-note">
              <IconPlug />
              <span>
                Ключ POS хранится зашифрованным и не возвращается в API. В демо
                используйте только тестовый ключ.
              </span>
            </div>
          </div>
        </aside>

        <div className="card">
          <div className="card-head">
            <div>
              <h2>Подключение POS</h2>
              <p>Poster или iiko — выберите провайдера точки</p>
            </div>
            <span className="badge badge-neutral">шаг 1 из 1</span>
          </div>
          <div className="card-body">
            <form className="form-stack" onSubmit={onSubmit} autoComplete="off">
              <div className="form-grid">
                <label className="field">
                  <span>POS</span>
                  <select
                    value={provider}
                    onChange={(event) => setProvider(event.target.value as Provider)}
                  >
                    <option value="poster">Poster</option>
                    <option value="iiko">iiko</option>
                  </select>
                </label>

                <label className="field">
                  <span>Логин (если нужен)</span>
                  <input
                    type="text"
                    name="pos_login"
                    value={login}
                    onChange={(event) => setLogin(event.target.value)}
                    autoComplete="off"
                  />
                </label>
              </div>

              <label className="field">
                <span>Адрес POS</span>
                <input
                  type="url"
                  name="pos_base_url"
                  inputMode="url"
                  value={baseUrl}
                  onChange={(event) => setBaseUrl(event.target.value)}
                  placeholder="https://api.poster.ru"
                  autoComplete="off"
                  required
                />
              </label>

              <label className="field">
                <span>API-ключ</span>
                <input
                  type="password"
                  name="pos_api_key"
                  value={apiKey}
                  onChange={(event) => setApiKey(event.target.value)}
                  autoComplete="new-password"
                  spellCheck={false}
                  required
                />
              </label>

              {apiKey ? <p className="secret-hint">Ключ: {redactApiKey(apiKey)}</p> : null}

              <div className="form-actions">
                <button className="btn btn-primary" type="submit" disabled={step === "submitting"}>
                  {step === "submitting" ? "Проверяем ключ…" : "Проверить и импортировать"}
                </button>
                <span className="hint">Ключ не попадёт в логи и ответы API.</span>
              </div>
            </form>

            {errors.length > 0 ? (
              <Alert className="alert-inline">
                <p>Не получилось подключить POS:</p>
                <ul>
                  {errors.map((error) => (
                    <li key={error}>{error}</li>
                  ))}
                </ul>
              </Alert>
            ) : null}
          </div>
        </div>
      </div>
    </section>
  );
}
