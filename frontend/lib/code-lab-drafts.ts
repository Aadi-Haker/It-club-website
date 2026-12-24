export type CodeDrafts = Readonly<Record<string, string>>;

export function getCodeDraft(drafts: CodeDrafts, languageId: string, starterCode: string): string {
  return drafts[languageId] ?? starterCode;
}

export function updateCodeDraft(drafts: CodeDrafts, languageId: string, code: string): CodeDrafts {
  return { ...drafts, [languageId]: code };
}