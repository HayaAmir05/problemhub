import { describe, expect, it } from "vitest";

import { problemSchema } from "@/lib/validation/problem";
import { profileSchema } from "@/lib/validation/profile";
import { projectSchema } from "@/lib/validation/project";

const problem = {
  title: "Clinic queue management",
  description: "Patients wait for hours at small clinics without any queue system.",
  category: "healthcare-wellbeing",
  wants_to_buy: true,
  estimated_budget: " 150.50 ",
  budget_currency: "PKR",
};

describe("problemSchema", () => {
  it("accepts a valid problem and trims the budget", () => {
    expect(problemSchema.parse(problem).estimated_budget).toBe("150.50");
  });

  it("drops the budget when the submitter does not want to buy", () => {
    expect(problemSchema.parse({ ...problem, wants_to_buy: false }).estimated_budget).toBeNull();
  });

  it("is idempotent (server action re-validates the client's output)", () => {
    const once = problemSchema.parse(problem);
    expect(problemSchema.parse(once)).toEqual(once);
  });

  it.each([
    [{ title: "short" }, "title"],
    [{ description: "too short" }, "description"],
    [{ estimated_budget: "12abc" }, "estimated_budget"],
    [{ budget_currency: "BTC" }, "budget_currency"],
  ])("rejects %o", (patch, field) => {
    const result = problemSchema.safeParse({ ...problem, ...patch });
    expect(result.success).toBe(false);
    expect(result.error?.issues[0]?.path[0]).toBe(field);
  });
});

const profile = {
  name: "Sara Ahmed",
  username: "Sara_A",
  bio: "",
  university: "NUST",
  degree: "BSCS",
  skills: ["Next.js"],
  github_url: "https://github.com/sara",
  portfolio_url: "",
};

describe("profileSchema", () => {
  it("lowercases the username", () => {
    expect(profileSchema.parse(profile).username).toBe("sara_a");
  });

  it.each([
    ["portfolio_url", "javascript:alert(1)"],
    ["portfolio_url", "data:text/html,<script>alert(1)</script>"],
    ["github_url", "https://evil.example.com/github.com"],
    ["username", "a b"],
  ])("rejects unsafe %s = %s", (field, value) => {
    expect(profileSchema.safeParse({ ...profile, [field]: value }).success).toBe(false);
  });
});

const project = {
  title: "QueueEasy",
  description: "A web app that issues tokens and sends SMS when a patient's turn is near.",
  technologies: ["Next.js"],
  github_url: "",
  demo_url: "https://queueeasy.example.com",
  other_links: [{ label: "Slides", url: "https://slides.example.com" }],
  media_text: "https://images.example.com/shot.png",
};

describe("projectSchema", () => {
  it("accepts a valid project", () => {
    expect(projectSchema.safeParse(project).success).toBe(true);
  });

  it.each([
    { demo_url: "javascript:alert(1)" },
    { other_links: [{ label: "x", url: "ftp://files.example.com" }] },
    { media_text: "http://insecure.example.com/shot.png" },
  ])("rejects unsafe links %o", (patch) => {
    expect(projectSchema.safeParse({ ...project, ...patch }).success).toBe(false);
  });
});
