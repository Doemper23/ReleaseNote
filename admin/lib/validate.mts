const EMAIL = /^[^\s@,;<>"]+@[^\s@,;<>"]+\.[^\s@,;<>"]{2,}$/;

export function cleanRecipients(input: unknown): string[] {
  if (!Array.isArray(input)) throw new Error("A címzettek listája hiányzik.");
  const out = [...new Set(input.map((x) => String(x).trim().toLowerCase()).filter(Boolean))];
  if (out.length === 0) throw new Error("Legalább egy címzett kell.");
  if (out.length > 50) throw new Error("Legfeljebb 50 címzett adható meg.");
  const bad = out.filter((e) => !EMAIL.test(e));
  if (bad.length) throw new Error(`Érvénytelen e-mail cím: ${bad.join(", ")}`);
  return out;
}
