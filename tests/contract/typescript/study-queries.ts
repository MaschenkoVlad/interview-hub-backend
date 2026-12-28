// Compile-only B-08 consumer; generate schema.ts in a temporary directory.
import type { components, operations } from "./schema";

type Due = operations["listDueReviews"];
type Queue = Due["responses"][200]["content"]["application/json"];
type Overview = operations["getStatisticsOverview"]["responses"][200]["content"]["application/json"];

export const query: Due["parameters"]["query"] = { offset: 0, limit: 20 };

export function consume(queue: Queue, stats: Overview): [string[], number, number | null] {
  const ids = queue.items.map((item) => {
    const question: components["schemas"]["QuestionSummary"] = item.question;
    const dueAt: string = item.dueAt;
    return `${question.id}:${dueAt}`;
  });
  const ratings = stats.ratingDistribution;
  const attempts: number = ratings.again + ratings.hard + ratings.good + ratings.easy;
  const coverage: number | null = stats.coverage.ratio;
  const counts: number[] = [stats.totalAttempts, stats.dueCount, queue.total,
    stats.coverage.reviewedQuestions, stats.coverage.publishedQuestions];
  return [ids, attempts + counts.length, coverage];
}

// @ts-expect-error A queue contains summaries, not answer bodies.
export type NoAnswer = Queue["items"][number]["question"]["answer"];
// @ts-expect-error Recall ratings do not measure quiz accuracy.
export type NoAccuracy = Overview["accuracy"];
// @ts-expect-error HTTP properties are camelCase.
export type WrongCase = Overview["total_attempts"];
