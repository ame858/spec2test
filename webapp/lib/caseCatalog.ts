import type { DomainId } from "./domain";

export type CatalogCase = {
  case: string;
  title?: string;
  domain: DomainId;
};

export type CaseResolution =
  | { status: "resolved"; domain: DomainId; case: string; candidates: CatalogCase[] }
  | { status: "ambiguous"; candidates: CatalogCase[] }
  | { status: "unknown"; candidates: CatalogCase[]; suggestion: CatalogCase | null };

export function normalizeCaseId(input: string, domain: DomainId) {
  const compact = input.trim().replace(/\s+/g, "");
  if (domain === "ml") {
    const ml = compact.match(/^m(?:l|1)\.(\d+)$/i);
    if (ml) return `ml.${ml[1]}`;
  }
  return compact;
}

/**
 * 在统一入口中按两域完整目录解析编号。这里只做确定性编号匹配；自然语言场景
 * 由模型结合暴露给它的完整目录选择，再回到这里校验，避免前端猜测业务语义。
 */
export function resolveCaseId(input: string, catalog: CatalogCase[]): CaseResolution {
  const matches = catalog.filter((item) => normalizeCaseId(input, item.domain) === item.case);
  if (matches.length === 1) {
    return { status: "resolved", domain: matches[0].domain, case: matches[0].case, candidates: matches };
  }
  if (matches.length > 1) return { status: "ambiguous", candidates: matches };

  const normalized = input.trim().replace(/\s+/g, "");
  const suggestions = (["rrc", "ml"] as DomainId[])
    .map((domain) => {
      const items = catalog.filter((item) => item.domain === domain);
      const id = closestCaseId(normalizeCaseId(normalized, domain), items.map((item) => item.case));
      return id ? items.find((item) => item.case === id) ?? null : null;
    })
    .filter((item): item is CatalogCase => item !== null);
  return { status: "unknown", candidates: [], suggestion: suggestions[0] ?? null };
}

function editDistance(left: string, right: string) {
  const previous = Array.from({ length: right.length + 1 }, (_, index) => index);
  for (let i = 1; i <= left.length; i += 1) {
    let diagonal = previous[0];
    previous[0] = i;
    for (let j = 1; j <= right.length; j += 1) {
      const above = previous[j];
      previous[j] = Math.min(
        previous[j] + 1,
        previous[j - 1] + 1,
        diagonal + (left[i - 1] === right[j - 1] ? 0 : 1)
      );
      diagonal = above;
    }
  }
  return previous[right.length];
}

export function closestCaseId(input: string, supported: string[]) {
  if (!input || !supported.length) return null;
  const segments = input.split(".");
  if (segments.length >= 2) {
    const swapped = [...segments.slice(0, -2), segments.at(-1)!, segments.at(-2)!].join(".");
    if (supported.includes(swapped)) return swapped;
  }
  const ranked = supported
    .map((candidate) => ({ candidate, distance: editDistance(input.toLowerCase(), candidate.toLowerCase()) }))
    .sort((a, b) => a.distance - b.distance || a.candidate.localeCompare(b.candidate));
  const best = ranked[0];
  const limit = Math.max(1, Math.floor(Math.max(input.length, best.candidate.length) * 0.3));
  return best.distance <= limit ? best.candidate : null;
}
