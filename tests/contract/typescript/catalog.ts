// Compile-only contract consumer. Generate schema.ts beside a temporary copy of
// this file; see docs/openapi-policy.md. This is not frontend application source.
import type { components, operations, paths } from "./schema";

type Question = components["schemas"]["QuestionResponse"];
type Page = operations["listQuestions"]["responses"][200]["content"]["application/json"];
type Filters = NonNullable<operations["listQuestions"]["parameters"]["query"]>;

export const filters: Filters = {
  offset: 0,
  limit: 20,
  topic: "javascript-promises",
  difficulty: "middle",
  priority: "core",
};

export function consume(question: Question, page: Page): string | null {
  const revision: number = question.contentRevision;
  const id: string = question.topicId;
  const source: string | undefined = question.sourceLinks[0]?.url;
  const verified: string | null = question.lastVerifiedAt;
  const quick: string = question.answer.quick;
  const extra: string | null = question.answer.deepDive;
  const summary: string | undefined = page.items[0]?.title;
  const total: number = page.total;
  return [revision, id, source, verified, quick, summary, total].length ? extra : null;
}

export type Topic = paths["/api/v1/topics/{slug}"]["get"]["responses"][200]["content"]["application/json"];
export type Track = components["schemas"]["TrackResponse"];
export type NotFound = operations["getQuestion"]["responses"][404]["content"]["application/json"];
export type Invalid = operations["listQuestions"]["responses"][422]["content"]["application/json"];

export function errors(notFound: NotFound, invalid: Invalid): string[] {
  return [notFound.error.code, notFound.requestId, invalid.error.message, invalid.requestId];
}

// @ts-expect-error Difficulty is a closed catalog vocabulary.
export const wrongDifficulty: Filters = { difficulty: "expert" };
// @ts-expect-error HTTP properties are camelCase.
export type WrongCase = Question["topic_id"];
// @ts-expect-error List summaries intentionally contain no answer body.
export type NoAnswerInSummary = Page["items"][number]["answer"];
