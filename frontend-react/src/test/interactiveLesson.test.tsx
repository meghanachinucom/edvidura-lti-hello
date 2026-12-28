import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { InteractiveLesson } from "@/components/learner/InteractiveLesson";
import { CYCLONES, interactiveChapterFor } from "@/data/interactiveLesson";

afterEach(() => {
  cleanup();
});

it("attaches the generated cyclone chapter only to Cyclones", () => {
  expect(interactiveChapterFor("Linear equations")).toBeNull();
  expect(interactiveChapterFor("Motion")).toBeNull();
  expect(interactiveChapterFor("Cyclones")).toBe(CYCLONES);
  expect(CYCLONES.playerUrl).toBe("/cyclones/ch01/index.html");
});

it("plays the generated chapter and saves when the student finishes", async () => {
  const onComplete = vi.fn(async () => undefined);
  render(<InteractiveLesson chapter={CYCLONES} onComplete={onComplete} />);

  const frame = screen.getByTitle("Cyclones, a Papermorph science chapter");
  expect(frame).toHaveAttribute("src", CYCLONES.playerUrl);

  fireEvent.click(screen.getByRole("button", { name: "Finish chapter" }));
  expect(onComplete).toHaveBeenCalledOnce();
  expect(await screen.findByText("Chapter complete. Your progress is saved.")).toBeTruthy();
});
