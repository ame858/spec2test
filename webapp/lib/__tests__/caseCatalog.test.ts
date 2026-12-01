import { describe, expect, it } from "vitest";
import { closestCaseId, normalizeCaseId, resolveCaseId } from "../caseCatalog";

describe("caseCatalog", () => {
  it("修正常见 ML 用例号笔误", () => {
    expect(normalizeCaseId("m1.1", "ml")).toBe("ml.1");
    expect(normalizeCaseId(" ML.1 ", "ml")).toBe("ml.1");
  });

  it("不擅自改写 RRC 范围外编号", () => {
    expect(normalizeCaseId("6.7.3.1", "rrc")).toBe("6.7.3.1");
  });

  it("为转置编号推荐最接近的已支持用例", () => {
    expect(closestCaseId("6.7.3.1", ["6.7.1.1", "6.7.1.3", "6.7.1.12"])).toBe("6.7.1.3");
  });

  it("从两域目录自动解析并规范化用例", () => {
    const catalog = [
      { case: "6.7.1.3", title: "RRC case", domain: "rrc" as const },
      { case: "ml.1", title: "ML case", domain: "ml" as const },
    ];
    expect(resolveCaseId("6.7.1.3", catalog)).toMatchObject({ status: "resolved", domain: "rrc", case: "6.7.1.3" });
    expect(resolveCaseId("m1.1", catalog)).toMatchObject({ status: "resolved", domain: "ml", case: "ml.1" });
  });

  it("重复编号时返回候选而不擅自选域", () => {
    const catalog = [
      { case: "shared.1", domain: "rrc" as const },
      { case: "shared.1", domain: "ml" as const },
    ];
    expect(resolveCaseId("shared.1", catalog)).toMatchObject({ status: "ambiguous", candidates: catalog });
  });
});
