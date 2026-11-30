export interface IncidentIntakeClassification {
  incidentCategory: string;
  severity: string;
  detectedConditions: string[];
  potentiallyAffectedDepartments: string[];
  securitySensitivity: string;
  classificationExplanation: string;
}

export const incidentIntakeJsonSchema = {
  type: "object",
  properties: {
    incidentCategory: { type: "string" },
    severity: { type: "string" },
    detectedConditions: { type: "array", items: { type: "string" } },
    potentiallyAffectedDepartments: { type: "array", items: { type: "string" } },
    securitySensitivity: { type: "string" },
    classificationExplanation: { type: "string" },
  },
  required: [
    "incidentCategory",
    "severity",
    "detectedConditions",
    "potentiallyAffectedDepartments",
    "securitySensitivity",
    "classificationExplanation",
  ],
} as const;

export function validateIntakeJson(raw: unknown): IncidentIntakeClassification {
  const obj = raw as Record<string, unknown>;
  const missing: string[] = [];
  if (typeof obj?.incidentCategory !== "string") missing.push("incidentCategory");
  if (typeof obj?.severity !== "string") missing.push("severity");
  if (!Array.isArray(obj?.detectedConditions)) missing.push("detectedConditions");
  if (!Array.isArray(obj?.potentiallyAffectedDepartments)) missing.push("potentiallyAffectedDepartments");
  if (typeof obj?.securitySensitivity !== "string") missing.push("securitySensitivity");
  if (typeof obj?.classificationExplanation !== "string") missing.push("classificationExplanation");

  if (missing.length > 0) {
    const preview = JSON.stringify(obj ?? {}).slice(0, 180);
    throw new Error(
      `On-device/hybrid intake JSON failed schema validation (missing/invalid: ${missing.join(", ")}). Received: ${preview}`
    );
  }
  return {
    incidentCategory: obj.incidentCategory as string,
    severity: obj.severity as string,
    detectedConditions: (obj.detectedConditions as unknown[]).map(String),
    potentiallyAffectedDepartments: (obj.potentiallyAffectedDepartments as unknown[]).map(String),
    securitySensitivity: obj.securitySensitivity as string,
    classificationExplanation: obj.classificationExplanation as string,
  };
}

export interface CloudInvestigationPayload {
  executiveSummary: string;
  dependencyInterpretation: string;
  rootCauseAnalysis: string[];
  tradeOffExplanation: string;
  recommendedPlanSummary: string;
}

export function validateCloudInvestigationJson(raw: unknown): CloudInvestigationPayload {
  const obj = raw as Record<string, unknown>;
  const missing: string[] = [];
  if (typeof obj?.executiveSummary !== "string" || !obj.executiveSummary.trim()) {
    missing.push("executiveSummary");
  }
  if (typeof obj?.dependencyInterpretation !== "string" || !obj.dependencyInterpretation.trim()) {
    missing.push("dependencyInterpretation");
  }
  if (!Array.isArray(obj?.rootCauseAnalysis) || obj.rootCauseAnalysis.length === 0) {
    missing.push("rootCauseAnalysis");
  }
  if (typeof obj?.tradeOffExplanation !== "string" || !obj.tradeOffExplanation.trim()) {
    missing.push("tradeOffExplanation");
  }
  if (typeof obj?.recommendedPlanSummary !== "string" || !obj.recommendedPlanSummary.trim()) {
    missing.push("recommendedPlanSummary");
  }

  if (missing.length > 0) {
    const preview = JSON.stringify(obj ?? {}).slice(0, 180);
    throw new Error(
      `Cloud investigation JSON failed schema validation (missing/invalid: ${missing.join(", ")}). Received: ${preview}`
    );
  }

  return {
    executiveSummary: (obj.executiveSummary as string).trim(),
    dependencyInterpretation: (obj.dependencyInterpretation as string).trim(),
    rootCauseAnalysis: (obj.rootCauseAnalysis as unknown[]).map(String),
    tradeOffExplanation: (obj.tradeOffExplanation as string).trim(),
    recommendedPlanSummary: (obj.recommendedPlanSummary as string).trim(),
  };
}

export function extractJsonObject(rawText: string): unknown {
  const trimmed = rawText.trim();
  const fenced = trimmed.match(/```(?:json)?\s*([\s\S]*?)```/i);
  const candidate = fenced ? fenced[1].trim() : trimmed;
  const firstBrace = candidate.indexOf("{");
  const lastBrace = candidate.lastIndexOf("}");
  if (firstBrace >= 0 && lastBrace > firstBrace) {
    return JSON.parse(candidate.slice(firstBrace, lastBrace + 1));
  }
  return JSON.parse(candidate);
}

export type RoutingComplexity = "lightweight_intake" | "complex_investigation";
export type RoutingPolicy = "cloud_first" | "device_first" | "privacy_local_only";
export type SelectedAIProvider =
  | "cloud_gemini"
  | "on_device_nano"
  | "deterministic_fallback"
  | "unavailable";

export interface HybridRoutePlan {
  primaryMode: "ONLY_IN_CLOUD" | "PREFER_IN_CLOUD" | "PREFER_ON_DEVICE" | "ONLY_ON_DEVICE";
  allowCloudFallback: boolean;
  reason: string;
}

/**
 * Pure policy router: defaults to cloud-first for complex investigation and fallback reliability,
 * while permitting on-device inference only for lightweight/privacy-sensitive tasks when available.
 */
export function selectHybridInferenceRoute(params: {
  complexity: RoutingComplexity;
  policy?: RoutingPolicy;
  deviceModelAvailable: boolean;
  firebaseConfigured: boolean;
}): HybridRoutePlan {
  const policy = params.policy ?? "cloud_first";

  if (policy === "privacy_local_only") {
    return {
      primaryMode: "ONLY_ON_DEVICE",
      allowCloudFallback: false,
      reason: params.deviceModelAvailable
        ? "Privacy-local policy selected with verified on-device model."
        : "Privacy-local policy selected; cloud fallback disabled even if device model unavailable.",
    };
  }

  if (params.complexity === "complex_investigation" || policy === "cloud_first") {
    if (params.firebaseConfigured) {
      return {
        primaryMode: "ONLY_IN_CLOUD",
        allowCloudFallback: false,
        reason: "Cloud-first primary policy routed to Firebase AI Logic Gemini.",
      };
    }
    if (params.deviceModelAvailable) {
      return {
        primaryMode: "PREFER_ON_DEVICE",
        allowCloudFallback: false,
        reason: "Firebase cloud unconfigured; falling back to available on-device Gemini Nano.",
      };
    }
    return {
      primaryMode: "ONLY_IN_CLOUD",
      allowCloudFallback: false,
      reason: "Cloud-first selected, but neither Firebase cloud nor on-device model is configured.",
    };
  }

  // device_first for lightweight intake
  if (params.deviceModelAvailable) {
    return {
      primaryMode: "PREFER_ON_DEVICE",
      allowCloudFallback: params.firebaseConfigured,
      reason: "Device-first lightweight intake routed to on-device Gemini Nano (cloud fallback enabled).",
    };
  }

  return {
    primaryMode: "ONLY_IN_CLOUD",
    allowCloudFallback: false,
    reason: "On-device model unavailable on this device; routed to Cloud Gemini.",
  };
}
