export type Provider = "poster" | "iiko";

export type OnboardingInput = {
  provider: Provider;
  baseUrl: string;
  apiKey: string;
  login?: string;
};

export type OnboardingResult = {
  provider: string;
  status: string;
  categories: number;
  items: number;
  message: string;
};

export interface OnboardingApi {
  connect(input: OnboardingInput): Promise<OnboardingResult>;
}

export class OnboardingValidationError extends Error {
  readonly errors: string[];

  constructor(errors: string[]) {
    super(errors.join("; "));
    this.name = "OnboardingValidationError";
    this.errors = errors;
  }
}

export function validateOnboarding(input: OnboardingInput): string[] {
  const errors: string[] = [];

  if (input.provider !== "poster" && input.provider !== "iiko") {
    errors.push("Выберите POS: Poster или iiko.");
  }

  try {
    const url = new URL(input.baseUrl);
    if (url.protocol !== "https:" && url.protocol !== "http:") {
      errors.push("Адрес POS должен начинаться с https:// или http://.");
    }
  } catch {
    errors.push("Введите корректный адрес POS.");
  }

  if (input.apiKey.trim().length < 8) {
    errors.push("Ключ POS слишком короткий — проверьте, что скопировали его целиком.");
  }

  return errors;
}

export function redactApiKey(apiKey: string): string {
  const trimmed = apiKey.trim();
  if (!trimmed) return "";
  return `••••${trimmed.slice(-4)}`;
}

export async function submitOnboarding(
  api: OnboardingApi,
  input: OnboardingInput,
): Promise<OnboardingResult> {
  const errors = validateOnboarding(input);
  if (errors.length > 0) throw new OnboardingValidationError(errors);

  return api.connect({
    ...input,
    baseUrl: input.baseUrl.trim(),
    apiKey: input.apiKey.trim(),
    login: input.login?.trim() || undefined,
  });
}
