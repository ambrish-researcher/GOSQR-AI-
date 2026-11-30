import assert from "node:assert/strict";
import test from "node:test";
import {
  extractJsonObject,
  selectHybridInferenceRoute,
  validateCloudInvestigationJson,
  validateIntakeJson,
} from "../src/lib/hybrid-ai-parser.ts";

test("extractJsonObject & validateIntakeJson parse valid raw JSON", () => {
  const raw = JSON.stringify({
    incidentCategory: "combined_infrastructure_security_crisis",
    severity: "high",
    detectedConditions: ["power_disruption", "gpu_supply_delay", "security_exposure"],
    potentiallyAffectedDepartments: ["infrastructure", "procurement", "finance", "customer_operations"],
    securitySensitivity: "critical",
    classificationExplanation: "DC-1 power drop, H100 PO delay, and independent IAM over-permission.",
  });

  const parsed = validateIntakeJson(extractJsonObject(raw));
  assert.equal(parsed.incidentCategory, "combined_infrastructure_security_crisis");
  assert.equal(parsed.detectedConditions.length, 3);
  assert.equal(parsed.securitySensitivity, "critical");
});

test("extractJsonObject parses markdown-fenced JSON from on-device model", () => {
  const fenced = `Here is the classification:
\`\`\`json
{
  "incidentCategory": "power_disruption",
  "severity": "high",
  "detectedConditions": ["power_disruption"],
  "potentiallyAffectedDepartments": ["infrastructure"],
  "securitySensitivity": "low",
  "classificationExplanation": "DC-1 power dropped 50%."
}
\`\`\``;

  const parsed = validateIntakeJson(extractJsonObject(fenced));
  assert.equal(parsed.incidentCategory, "power_disruption");
  assert.equal(parsed.severity, "high");
});

test("extractJsonObject throws on non-JSON prose", () => {
  assert.throws(
    () => extractJsonObject("On-device model could not format response"),
    /SyntaxError|Unexpected token|JSON/i
  );
});

test("validateIntakeJson rejects missing required schema fields", () => {
  assert.throws(
    () =>
      validateIntakeJson({
        incidentCategory: "power_disruption",
        severity: "high",
      }),
    /failed schema validation/i
  );
});

test("validateCloudInvestigationJson parses valid & markdown-fenced cloud JSON", () => {
  const fenced = `**GOSQR AI Executive Briefing**
\`\`\`json
{
  "executiveSummary": "DC-1 lost 50% power while PO-2026-884 is delayed 14 days; an independent IAM policy is over-permissive.",
  "dependencyInterpretation": "DC-1 power loss throttles H100 pools impacting Meridian SLA.",
  "rootCauseAnalysis": [
    "DC-1 substation power capacity dropped from 12 MW to 6 MW.",
    "Apex Silicon PO-2026-884 delayed 14 days.",
    "Independent svc-workload-migrator IAM over-permission."
  ],
  "tradeOffExplanation": "Strategy A incurs $22,000 failover cost to prevent $148,000+ SLA penalties.",
  "recommendedPlanSummary": "Execute Strategy A: DC-2 failover, priority preemption, and immediate IAM lockdown."
}
\`\`\``;

  const parsed = validateCloudInvestigationJson(extractJsonObject(fenced));
  assert.equal(parsed.rootCauseAnalysis.length, 3);
  assert.match(parsed.recommendedPlanSummary, /Strategy A/);
});

test("validateCloudInvestigationJson rejects markdown-only or incomplete responses", () => {
  assert.throws(
    () => extractJsonObject("**GOSQR AI**\nNo JSON payload here."),
    /SyntaxError|Unexpected token|JSON/i
  );
  assert.throws(
    () =>
      validateCloudInvestigationJson({
        executiveSummary: "Partial",
        rootCauseAnalysis: [],
      }),
    /failed schema validation/i
  );
});

test("selectHybridInferenceRoute defaults to cloud-first for complex investigation and falls back cleanly", () => {
  const cloudRoute = selectHybridInferenceRoute({
    complexity: "complex_investigation",
    policy: "cloud_first",
    deviceModelAvailable: true,
    firebaseConfigured: true,
  });
  assert.equal(cloudRoute.primaryMode, "ONLY_IN_CLOUD");

  const deviceFallback = selectHybridInferenceRoute({
    complexity: "lightweight_intake",
    policy: "device_first",
    deviceModelAvailable: false,
    firebaseConfigured: true,
  });
  assert.equal(deviceFallback.primaryMode, "ONLY_IN_CLOUD");

  const privacyLocal = selectHybridInferenceRoute({
    complexity: "lightweight_intake",
    policy: "privacy_local_only",
    deviceModelAvailable: false,
    firebaseConfigured: true,
  });
  assert.equal(privacyLocal.primaryMode, "ONLY_ON_DEVICE");
  assert.equal(privacyLocal.allowCloudFallback, false);
});
