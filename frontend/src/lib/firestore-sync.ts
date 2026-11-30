import { doc, serverTimestamp, setDoc } from "firebase/firestore";
import { firebaseAuth, firestoreDb } from "./firebase";

/**
 * Persist company workspace, membership, and core Nexus Technologies records to Cloud Firestore
 * when the user is signed in via Firebase Authentication.
 */
export async function syncCompanyToFirestore(params: {
  companyId: string;
  companyName: string;
  industry: string;
  isSample: boolean;
  departments: Array<{ department_id: string; name: string; domain: string; lead_name: string }>;
}): Promise<{ synced: boolean; reason: string }> {
  const user = firebaseAuth?.currentUser;
  if (!firestoreDb || !user) {
    return {
      synced: false,
      reason: "Sign in with Firebase Auth to persist records directly to Cloud Firestore.",
    };
  }

  try {
    await setDoc(
      doc(firestoreDb, "users", user.uid),
      {
        uid: user.uid,
        email: user.email || "demo@nexus-synthetic.example",
        displayName: user.displayName || "GOSQR Operator",
        defaultCompanyId: params.companyId,
        createdAt: serverTimestamp(),
        updatedAt: serverTimestamp(),
      },
      { merge: true }
    );

    await setDoc(
      doc(firestoreDb, "companies", params.companyId, "memberships", user.uid),
      {
        uid: user.uid,
        companyId: params.companyId,
        role: params.isSample ? "operations_director" : "company_admin",
        status: "active",
        assignedDomains: ["infrastructure", "finance", "procurement", "research_development", "customer_operations"],
        createdAt: serverTimestamp(),
        updatedAt: serverTimestamp(),
      },
      { merge: true }
    );

    await setDoc(
      doc(firestoreDb, "companies", params.companyId),
      {
        companyId: params.companyId,
        name: params.companyName,
        industry: params.industry,
        size: "enterprise",
        onboardingStatus: "completed",
        createdAt: serverTimestamp(),
        updatedAt: serverTimestamp(),
      },
      { merge: true }
    );

    for (const d of params.departments.slice(0, 5)) {
      await setDoc(
        doc(firestoreDb, "companies", params.companyId, "departments", d.department_id),
        {
          companyId: params.companyId,
          departmentId: d.department_id,
          domain: d.domain,
          name: d.name,
          healthScore: 95,
          status: "healthy",
          createdAt: serverTimestamp(),
          updatedAt: serverTimestamp(),
        },
        { merge: true }
      );
    }

    return {
      synced: true,
      reason: `Synced company '${params.companyId}' and 5 core departments to Cloud Firestore.`,
    };
  } catch (err) {
    return {
      synced: false,
      reason: err instanceof Error ? err.message : "Firestore sync failed.",
    };
  }
}
