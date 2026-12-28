export interface InteractiveChapter {
  id: string;
  match: RegExp;
  title: string;
  /** Local Papermorph chapter generated for this book. */
  playerUrl: string;
}

/** Original Class 8 science chapter, voiced and drawn with the Papermorph engine. */
export const CYCLONES: InteractiveChapter = {
  id: "cyclones",
  match: /^cyclones$/i,
  title: "Cyclones",
  playerUrl: "/cyclones/ch01/index.html",
};

export function interactiveChapterFor(title: string): InteractiveChapter | null {
  if (CYCLONES.match.test(title.trim())) return CYCLONES;
  return null;
}
