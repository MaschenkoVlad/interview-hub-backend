// Compile-only B-07 consumer; generate schema.ts in a temporary directory.
import type { components, operations } from "./schema";

type Grade = operations["gradeReview"];
type Request = Grade["requestBody"]["content"]["application/json"];
type Response = Grade["responses"][200]["content"]["application/json"];
type Conflict = Grade["responses"][409]["content"]["application/json"];

export const request: Request = {
  questionId: "js-promises-001",
  rating: "good",
  requestId: "f0a1d3c5-3d2c-421d-8af0-4b318d793de6",
};

export function consume(response: Response, conflict: Conflict): string[] {
  const rating: components["schemas"]["Rating"] = response.rating;
  return [response.questionId, rating, response.reviewedAt, response.nextDueAt,
    response.reviewEventId, conflict.error.code, conflict.requestId];
}

// @ts-expect-error Self-rating vocabulary excludes quiz correctness.
export const wrongRating: Request = { ...request, rating: "correct" };
// @ts-expect-error The client must supply an idempotency UUID.
export const missingRequestId: Request = { questionId: "q-one", rating: "good" };
// @ts-expect-error HTTP properties are camelCase.
export type WrongCase = Response["next_due_at"];
