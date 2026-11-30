import {
  getAI,
  getGenerativeModel,
  GoogleAIBackend,
  InferenceMode,
  InferenceSource,
  Schema,
  type GenerativeModel,
} from "firebase/ai";
import { ensureAppCheckInitialized, firebaseApp } from "./firebase";
import {
  extractJsonObject,
  selectHybridInferenceRoute,
  validateCloudInvestigationJson,
  validateIntakeJson,
  type CloudInvestigationPayload,
  type IncidentIntakeClassification,
  type RoutingComplexity,
  type RoutingPolicy,
  type SelectedAIProvider,
} from "./hybrid-ai-parser";

export type {
  CloudInvestigationPayload,
  IncidentIntakeClassification,
  RoutingComplexity,
  RoutingPolicy,
  SelectedAIProvider,
};
export { extractJsonObject, selectHybridInferenceRoute, validateIntakeJson };

export type DisplayedInferenceBadge = "ON-DEVICE" | "CLOUD" | "UNAVAILABLE";

export interface HybridIntakeResponse {
  badge: DisplayedInferenceBadge;
  sdkInferenceSource: string;
  requestedMode: InferenceMode;
  modelName: string;
  durationMs?: number;
  data: IncidentIntakeClassification | null;
  error?: string;
}

export interface CloudInvestigationBrief {
  badge: DisplayedInferenceBadge;
  sdkInferenceSource: string;
  modelName: string;
  durationMs?: number;
  executiveSummary: string;
  dependencyInterpretation: string;
  rootCauseAnalysis: string[];
  tradeOffExplanation: string;
  recommendedPlanSummary: string;
  error?: string;
}

export interface ChromeReadinessReport {
  isChromeDesktop: boolean;
  chromeVersion: number | null;
  supportedChromeVersion: boolean;
  promptApiDetected: boolean;
  localModelAvailability: string;
  storageQuotaGb: number | null;
  storageAvailableGb: number | null;
  firebaseConfigured: boolean;
  appCheckDetail: string;
}

export interface DiagnosticCheckResult {
  name: string;
  passed: boolean;
  badge: DisplayedInferenceBadge;
  detail: string;
}

const CLOUD_MODEL = process.env.NEXT_PUBLIC_GEMINI_MODEL || "gemini-2.5-flash";
const AI_INFERENCE_TIMEOUT_MS = 25000;

async function withTimeout<T>(promise: Promise<T>, timeoutMs: number, label: string): Promise<T> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  try {
    return await Promise.race([
      promise,
      new Promise<T>((_, reject) => {
        timer = setTimeout(() => {
          reject(new Error(`${label} timed out after ${Math.round(timeoutMs / 1000)}s.`));
        }, timeoutMs);
      }),
    ]);
  } finally {
    if (timer !== undefined) clearTimeout(timer);
  }
}

function getFirebaseAiClient() {
  if (!firebaseApp) {
    throw new Error("Firebase App is not initialized. Check NEXT_PUBLIC_FIREBASE_* env vars.");
  }
  const appCheck = ensureAppCheckInitialized();
  return getAI(firebaseApp, {
    backend: new GoogleAIBackend(),
    useLimitedUseAppCheckTokens: appCheck.initialized,
  });
}

function buildHybridModel(
  mode: InferenceMode,
  responseSchema?: ReturnType<typeof Schema.object>,
  onDeviceResponseConstraint?: object
): GenerativeModel {
  const ai = getFirebaseAiClient();
  return getGenerativeModel(ai, {
    mode,
    model: CLOUD_MODEL,
    ...(onDeviceResponseConstraint
      ? {
          onDeviceParams: {
            promptOptions: {
              responseConstraint: onDeviceResponseConstraint,
            },
          },
        }
      : {}),
    ...(responseSchema
      ? {
          generationConfig: {
            responseMimeType: "application/json",
            responseSchema,
          },
        }
      : {}),
  });
}

const incidentIntakeSchema = Schema.object({
  properties: {
    incidentCategory: Schema.string(),
    severity: Schema.string(),
    detectedConditions: Schema.array({ items: Schema.string() }),
    potentiallyAffectedDepartments: Schema.array({ items: Schema.string() }),
    securitySensitivity: Schema.string(),
    classificationExplanation: Schema.string(),
  },
});

const cloudInvestigationSchema = Schema.object({
  properties: {
    executiveSummary: Schema.string(),
    dependencyInterpretation: Schema.string(),
    rootCauseAnalysis: Schema.array({ items: Schema.string() }),
    tradeOffExplanation: Schema.string(),
    recommendedPlanSummary: Schema.string(),
  },
});

/**
 * Inspect Chrome desktop version, local storage, Prompt API availability, and Firebase AI Logic readiness.
 */
export async function checkChromeAndHybridReadiness(): Promise<ChromeReadinessReport> {
  if (typeof window === "undefined") {
    return {
      isChromeDesktop: false,
      chromeVersion: null,
      supportedChromeVersion: false,
      promptApiDetected: false,
      localModelAvailability: "ssr",
      storageQuotaGb: null,
      storageAvailableGb: null,
      firebaseConfigured: Boolean(firebaseApp),
      appCheckDetail: "SSR",
    };
  }

  const ua = navigator.userAgent;
  const chromeMatch = ua.match(/Chrome\/(\d+)/);
  const chromeVersion = chromeMatch ? Number(chromeMatch[1]) : null;
  const isChromeDesktop = Boolean(chromeMatch) && !/Mobile|Android/i.test(ua);
  const supportedChromeVersion = chromeVersion !== null && chromeVersion >= 138;

  let promptApiDetected = false;
  let localModelAvailability = "unavailable";

  const win = window as unknown as {
    LanguageModel?: { availability?: () => Promise<string> };
    ai?: { languageModel?: { capabilities?: () => Promise<{ available: string }> } };
  };

  try {
    if (win.LanguageModel?.availability) {
      localModelAvailability = await win.LanguageModel.availability();
      promptApiDetected = localModelAvailability !== "unavailable";
    } else if (win.ai?.languageModel?.capabilities) {
      const cap = await win.ai.languageModel.capabilities();
      localModelAvailability = cap.available;
      promptApiDetected = cap.available !== "no";
    }
  } catch {
    localModelAvailability = "error-checking";
  }

  let storageQuotaGb: number | null = null;
  let storageAvailableGb: number | null = null;
  if (navigator.storage?.estimate) {
    try {
      const est = await navigator.storage.estimate();
      if (est.quota !== undefined && est.usage !== undefined) {
        storageQuotaGb = Number((est.quota / 1e9).toFixed(1));
        storageAvailableGb = Number(((est.quota - est.usage) / 1e9).toFixed(1));
      }
    } catch {
      // ignore
    }
  }

  const appCheck = ensureAppCheckInitialized();

  return {
    isChromeDesktop,
    chromeVersion,
    supportedChromeVersion,
    promptApiDetected,
    localModelAvailability,
    storageQuotaGb,
    storageAvailableGb,
    firebaseConfigured: Boolean(firebaseApp),
    appCheckDetail: appCheck.detail,
  };
}

/**
 * Must be called from a user interaction (button click) before requesting local inference.
 * Tracks model download progress (0..1) via Firebase AI Logic `initializeDeviceModel`.
 */
export async function initializeHybridDeviceModel(
  onProgress: (pct: number) => void
): Promise<{ ok: boolean; detail: string }> {
  try {
    const model = buildHybridModel(InferenceMode.PREFER_ON_DEVICE, incidentIntakeSchema);
    await model.initializeDeviceModel((progressValue: number) => {
      onProgress(Math.round(progressValue * 100));
    });
    onProgress(100);
    return {
      ok: true,
      detail: "On-device model initialized via Firebase AI Logic initializeDeviceModel().",
    };
  } catch (err) {
    return {
      ok: false,
      detail:
        err instanceof Error
          ? err.message
          : "On-device model initialization unavailable in this browser.",
    };
  }
}

function mapSdkSourceToBadge(source: InferenceSource | undefined): DisplayedInferenceBadge {
  if (source === InferenceSource.ON_DEVICE) return "ON-DEVICE";
  if (source === InferenceSource.IN_CLOUD) return "CLOUD";
  return "CLOUD";
}

/**
 * Stage B: Single-turn incident intake via Firebase AI Logic `PREFER_ON_DEVICE`
 * (or `ONLY_ON_DEVICE` for diagnostics). Never mislabels a cloud response as ON-DEVICE.
 */
export async function runIncidentIntakeWithFirebaseAI(
  incidentReportText: string,
  mode: InferenceMode = InferenceMode.PREFER_ON_DEVICE
): Promise<HybridIntakeResponse> {
  const startedAt = typeof performance !== "undefined" ? performance.now() : Date.now();
  try {
    const model = buildHybridModel(mode, incidentIntakeSchema);
    const conciseInput = incidentReportText.replace(/\s+/g, " ").trim().slice(0, 220);
    const prompt = [
      "Classify the incident below as a JSON data object with real values (NOT a JSON schema).",
      'Example: {"incidentCategory":"infrastructure_security","severity":"high","detectedConditions":["power_drop"],"potentiallyAffectedDepartments":["infrastructure"],"securitySensitivity":"high","classificationExplanation":"Power dropped at DC-1."}',
      `Incident: ${conciseInput}`,
    ].join("\n");

    const result = await withTimeout(
      model.generateContent(prompt),
      AI_INFERENCE_TIMEOUT_MS,
      "Firebase AI Logic intake"
    );
    const durationMs = Math.round(
      (typeof performance !== "undefined" ? performance.now() : Date.now()) - startedAt
    );
    const source = result.response.inferenceSource;
    const rawText = result.response.text();

    let parsedJson: unknown;
    try {
      parsedJson = extractJsonObject(rawText);
    } catch (parseErr) {
      const snippet = rawText.replace(/\s+/g, " ").slice(0, 140);
      const parseMsg = parseErr instanceof Error ? parseErr.message : "Invalid JSON";
      throw new Error(
        `Model returned non-JSON output (${parseMsg}). Raw snippet: "${snippet}"`
      );
    }

    const parsed = validateIntakeJson(parsedJson);

    return {
      badge: mapSdkSourceToBadge(source),
      sdkInferenceSource: source || "unknown",
      requestedMode: mode,
      modelName: CLOUD_MODEL,
      durationMs,
      data: parsed,
    };
  } catch (err) {
    const durationMs = Math.round(
      (typeof performance !== "undefined" ? performance.now() : Date.now()) - startedAt
    );
    return {
      badge: "UNAVAILABLE",
      sdkInferenceSource: "none",
      requestedMode: mode,
      modelName: CLOUD_MODEL,
      durationMs,
      data: null,
      error: err instanceof Error ? err.message : "Firebase AI Logic intake failed.",
    };
  }
}

/**
 * Stage C & E: Cloud enterprise investigation & recovery reasoning via Firebase AI Logic `ONLY_IN_CLOUD`.
 * Receives strictly authorized, data-minimized company context.
 */
export async function runCloudInvestigationWithFirebaseAI(params: {
  companyName: string;
  incidentSummary: string;
  affectedDepartments: string[];
  dependencyPaths: string[];
  calculatedConstraints: string[];
  strategySummaries: string[];
}): Promise<CloudInvestigationBrief> {
  const startedAt = typeof performance !== "undefined" ? performance.now() : Date.now();
  try {
    const ai = getFirebaseAiClient();
    const model = getGenerativeModel(ai, {
      mode: InferenceMode.ONLY_IN_CLOUD,
      model: CLOUD_MODEL,
      systemInstruction:
        "You are a structured JSON API. Output ONLY a single valid JSON object matching the responseSchema. Do not output Markdown formatting, asterisks, or prose outside JSON.",
      generationConfig: {
        responseMimeType: "application/json",
        responseSchema: cloudInvestigationSchema,
      },
    });

    const prompt = [
      "Analyze the authorized, data-minimized enterprise context below and return ONLY valid JSON with keys: executiveSummary, dependencyInterpretation, rootCauseAnalysis (array of strings), tradeOffExplanation, recommendedPlanSummary.",
      "CRITICAL: Power disruption did NOT cause the security misconfiguration; treat them as independent conditions.",
      "Never fabricate numbers outside the calculated constraints.",
      `Company: ${params.companyName}`,
      `Incident Summary: ${params.incidentSummary}`,
      `Affected Departments: ${params.affectedDepartments.join(", ")}`,
      `Stored Dependency Paths:\n- ${params.dependencyPaths.join("\n- ")}`,
      `Deterministic Python Constraints:\n- ${params.calculatedConstraints.join("\n- ")}`,
      `Candidate Recovery Strategies:\n- ${params.strategySummaries.join("\n- ")}`,
    ].join("\n\n");

    const result = await withTimeout(
      model.generateContent(prompt),
      AI_INFERENCE_TIMEOUT_MS,
      "Firebase AI Logic intake"
    );
    const durationMs = Math.round(
      (typeof performance !== "undefined" ? performance.now() : Date.now()) - startedAt
    );
    const source = result.response.inferenceSource;
    const rawText = result.response.text();

    let parsedJson: unknown;
    try {
      parsedJson = extractJsonObject(rawText);
    } catch (parseErr) {
      const snippet = rawText.replace(/\s+/g, " ").slice(0, 140);
      const parseMsg = parseErr instanceof Error ? parseErr.message : "Invalid JSON";
      throw new Error(
        `Cloud model returned non-JSON output (${parseMsg}). Raw snippet: "${snippet}"`
      );
    }

    const parsed = validateCloudInvestigationJson(parsedJson);

    return {
      badge: mapSdkSourceToBadge(source),
      sdkInferenceSource: source || InferenceSource.IN_CLOUD,
      modelName: CLOUD_MODEL,
      durationMs,
      ...parsed,
    };
  } catch (err) {
    const durationMs = Math.round(
      (typeof performance !== "undefined" ? performance.now() : Date.now()) - startedAt
    );
    return {
      badge: "UNAVAILABLE",
      sdkInferenceSource: "none",
      modelName: CLOUD_MODEL,
      durationMs,
      executiveSummary: "",
      dependencyInterpretation: "",
      rootCauseAnalysis: [],
      tradeOffExplanation: "",
      recommendedPlanSummary: "",
      error: err instanceof Error ? err.message : "Firebase AI Logic cloud inference failed.",
    };
  }
}

/**
 * 6-point Hybrid AI Diagnostics test suite using official Firebase AI Logic modes.
 */
export async function runHybridDiagnosticsSuite(
  onProgress: (pct: number) => void
): Promise<DiagnosticCheckResult[]> {
  const results: DiagnosticCheckResult[] = [];
  const sampleReport =
    "Austin DC-1 power capacity dropped 50% (12 MW to 6 MW). Apex Silicon PO-2026-884 delayed 14 days. Independent svc-workload-migrator IAM misconfiguration detected.";

  // 1. Local model availability
  const readiness = await checkChromeAndHybridReadiness();
  results.push({
    name: "1. Local Model & Chrome Readiness",
    passed: readiness.promptApiDetected,
    badge: readiness.promptApiDetected ? "ON-DEVICE" : "UNAVAILABLE",
    detail: `Chrome ${readiness.chromeVersion ?? "unknown"} • Prompt API: ${readiness.localModelAvailability} • Storage free: ${readiness.storageAvailableGb ?? "?"} GB`,
  });

  // 2. Local model initialization
  const initRes = await initializeHybridDeviceModel(onProgress);
  results.push({
    name: "2. Local Model Initialization (initializeDeviceModel)",
    passed: initRes.ok,
    badge: initRes.ok ? "ON-DEVICE" : "UNAVAILABLE",
    detail: initRes.detail,
  });

  // 3. Explicit Local Inference (ONLY_ON_DEVICE)
  const localTest = await runIncidentIntakeWithFirebaseAI(
    sampleReport,
    InferenceMode.ONLY_ON_DEVICE
  );
  results.push({
    name: "3. Local Inference Test (InferenceMode.ONLY_ON_DEVICE)",
    passed: localTest.badge === "ON-DEVICE" && Boolean(localTest.data),
    badge: localTest.badge,
    detail: localTest.data
      ? `SDK inferenceSource=${localTest.sdkInferenceSource} • Category=${localTest.data.incidentCategory}`
      : localTest.error || "On-device inference unavailable",
  });

  // 4. Explicit Cloud Inference (ONLY_IN_CLOUD)
  const cloudTest = await runIncidentIntakeWithFirebaseAI(
    sampleReport,
    InferenceMode.ONLY_IN_CLOUD
  );
  results.push({
    name: "4. Cloud Inference Test (InferenceMode.ONLY_IN_CLOUD)",
    passed: cloudTest.badge === "CLOUD" && Boolean(cloudTest.data),
    badge: cloudTest.badge,
    detail: cloudTest.data
      ? `SDK inferenceSource=${cloudTest.sdkInferenceSource} • Model=${cloudTest.modelName}`
      : cloudTest.error || "Cloud inference unavailable",
  });

  // 5. Hybrid Fallback (PREFER_ON_DEVICE)
  const hybridTest = await runIncidentIntakeWithFirebaseAI(
    sampleReport,
    InferenceMode.PREFER_ON_DEVICE
  );
  results.push({
    name: "5. Hybrid Routing & Fallback (InferenceMode.PREFER_ON_DEVICE)",
    passed: Boolean(hybridTest.data),
    badge: hybridTest.badge,
    detail: hybridTest.data
      ? `Resolved via ${hybridTest.badge} (SDK inferenceSource=${hybridTest.sdkInferenceSource})`
      : hybridTest.error || "Hybrid call failed",
  });

  // 6. Firebase AI Logic + App Check connectivity
  const appCheck = ensureAppCheckInitialized();
  results.push({
    name: "6. Firebase AI Logic & App Check Connectivity",
    passed: readiness.firebaseConfigured && (cloudTest.badge === "CLOUD" || appCheck.initialized),
    badge: cloudTest.badge === "CLOUD" ? "CLOUD" : "UNAVAILABLE",
    detail: `Firebase=${readiness.firebaseConfigured ? "connected" : "missing"} • AppCheck=${appCheck.mode} (${appCheck.detail})`,
  });

  return results;
}

export interface RoutedHybridIntakeResult extends HybridIntakeResponse {
  selectedProvider: SelectedAIProvider;
  requestedPolicy: RoutingPolicy;
  routeReason: string;
}

/**
 * Intelligent Cloud-First Hybrid AI Router for incident intake:
 * checks actual browser Prompt API availability & Firebase config, routes per policy,
 * falls back safely if a provider is unavailable, and exposes exact provider provenance.
 */
export async function routeHybridIncidentIntake(
  incidentReportText: string,
  policy: RoutingPolicy = "cloud_first"
): Promise<RoutedHybridIntakeResult> {
  const readiness = await checkChromeAndHybridReadiness();
  const deviceAvailable =
    readiness.promptApiDetected &&
    (readiness.localModelAvailability === "available" ||
      readiness.localModelAvailability === "readily");
  const plan = selectHybridInferenceRoute({
    complexity: "lightweight_intake",
    policy,
    deviceModelAvailable: deviceAvailable,
    firebaseConfigured: readiness.firebaseConfigured,
  });

  const sdkMode =
    plan.primaryMode === "ONLY_ON_DEVICE"
      ? InferenceMode.ONLY_ON_DEVICE
      : plan.primaryMode === "PREFER_ON_DEVICE"
      ? InferenceMode.PREFER_ON_DEVICE
      : InferenceMode.ONLY_IN_CLOUD;

  const res = await runIncidentIntakeWithFirebaseAI(incidentReportText, sdkMode);
  const selectedProvider: SelectedAIProvider =
    res.badge === "ON-DEVICE"
      ? "on_device_nano"
      : res.badge === "CLOUD"
      ? "cloud_gemini"
      : "unavailable";

  return {
    ...res,
    selectedProvider,
    requestedPolicy: policy,
    routeReason: plan.reason,
  };
}
